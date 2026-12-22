"""Upload the generated Horror GPay episode and schedule it for 9 PM India time."""
import json
import os
import pathlib
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import requests

ROOT = pathlib.Path(__file__).resolve().parents[1]
API = "https://www.googleapis.com/youtube/v3"
UPLOAD_API = "https://www.googleapis.com/upload/youtube/v3"
EXPECTED_CHANNEL_ID = "UCRAzX8ktTA6gCgEq9fgrNBw"
IST = ZoneInfo("Asia/Kolkata")


def fail(message):
    print(f"::error::{message}")
    raise SystemExit(1)


def get_access_token():
    form = {
        "client_id": os.environ["YOUTUBE_CLIENT_ID"],
        "client_secret": os.environ["YOUTUBE_CLIENT_SECRET"],
        "refresh_token": os.environ["YOUTUBE_REFRESH_TOKEN"],
        "grant_type": "refresh_token",
    }
    response = requests.post("https://oauth2.googleapis.com/token", data=form, timeout=30)
    if not response.ok:
        try:
            detail = response.json()
        except ValueError:
            detail = response.text[:500]
        fail(f"Google OAuth token refresh failed: {detail}")
    token = response.json().get("access_token")
    if not token:
        fail("Google OAuth response did not include an access token.")
    return token


def api_json(method, url, token, **kwargs):
    headers = kwargs.pop("headers", {})
    headers["Authorization"] = f"Bearer {token}"
    response = requests.request(method, url, headers=headers, timeout=60, **kwargs)
    if not response.ok:
        try:
            detail = response.json()
        except ValueError:
            detail = response.text[:1000]
        fail(f"YouTube API {method} failed ({response.status_code}): {detail}")
    return response.json() if response.content else {}


def next_publish_time():
    now = datetime.now(IST)
    target = now.replace(hour=21, minute=0, second=0, microsecond=0)
    if target <= now + timedelta(minutes=2):
        target += timedelta(days=1)
    return target


def build_description(story, title):
    excerpt = " ".join(
        str(section.get("narration", "")).strip()
        for section in story.get("sections", [])
        if isinstance(section, dict)
    )
    excerpt = " ".join(excerpt.split())[:1100]
    return (
        f"{title}\n\n"
        "एक नई हिंदी हॉरर कहानी — रहस्य, डर और एक ऐसा सच जो अंत तक चौंकाएगा।\n\n"
        f"{excerpt}\n\n"
        "ऐसी ही हिंदी हॉरर कहानियों के लिए Horror GPay चैनल को Subscribe करें। "
        "वीडियो पसंद आए तो Like और Share करें।\n\n"
        "#HindiHorrorStory #HorrorGPay #HindiHorror #HorrorKahani #HindiKahani"
    )[:4900]


def upload_video(token, video_path, metadata):
    size = video_path.stat().st_size
    if size < 1024:
        fail(f"Generated MP4 is unexpectedly small ({size} bytes).")
    init_url = f"{UPLOAD_API}/videos?uploadType=resumable&part=snippet,status&notifySubscribers=true"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json; charset=UTF-8",
        "X-Upload-Content-Length": str(size),
        "X-Upload-Content-Type": "video/mp4",
    }
    response = requests.post(init_url, headers=headers, json=metadata, timeout=60)
    if response.status_code not in (200, 201):
        try:
            detail = response.json()
        except ValueError:
            detail = response.text[:1000]
        fail(f"YouTube upload session creation failed ({response.status_code}): {detail}")
    upload_url = response.headers.get("Location")
    if not upload_url:
        fail("YouTube did not return a resumable upload URL.")
    print(f"Uploading MP4 ({size / (1024 * 1024):.1f} MiB) to YouTube...")
    with video_path.open("rb") as media:
        uploaded = requests.put(
            upload_url,
            data=media,
            headers={"Content-Type": "video/mp4", "Content-Length": str(size)},
            timeout=(60, 2400),
        )
    if uploaded.status_code not in (200, 201):
        try:
            detail = uploaded.json()
        except ValueError:
            detail = uploaded.text[:1000]
        fail(f"YouTube media upload failed ({uploaded.status_code}): {detail}")
    return uploaded.json()


def wait_for_processing(token, video_id, max_minutes=25):
    deadline = time.time() + max_minutes * 60
    while time.time() < deadline:
        result = api_json(
            "GET", f"{API}/videos", token,
            params={"part": "status,processingDetails", "id": video_id},
        )
        items = result.get("items", [])
        if not items:
            fail(f"YouTube could not find uploaded video {video_id}.")
        item = items[0]
        processing = item.get("processingDetails", {}).get("processingStatus", "unknown")
        status = item.get("status", {}).get("uploadStatus", "unknown")
        print(f"YouTube processing: {processing}; upload: {status}")
        if processing == "succeeded":
            return
        if processing == "failed" or status in ("failed", "rejected"):
            fail(f"YouTube processing failed: {item.get('status', {})}")
        time.sleep(30)
    print("YouTube is still processing after 25 minutes; continuing with thumbnail and scheduling.")


def set_thumbnail(token, video_id, thumbnail_path):
    if not thumbnail_path.exists():
        print(f"::warning::Thumbnail file not found: {thumbnail_path}; continuing without a custom thumbnail.")
        return False, "thumbnail file missing"
    size = thumbnail_path.stat().st_size
    if size < 4 or size > 2_000_000:
        print(f"::warning::JPEG thumbnail size is invalid ({size} bytes); continuing without a custom thumbnail.")
        return False, f"invalid JPEG size: {size} bytes"
    with thumbnail_path.open("rb") as image:
        response = requests.post(
            f"{UPLOAD_API}/thumbnails/set",
            params={"videoId": video_id, "uploadType": "media"},
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "image/jpeg",
                "Content-Length": str(size),
            },
            data=image,
            timeout=120,
        )
    if not response.ok:
        try:
            detail = response.json()
        except ValueError:
            detail = response.text[:1000]
        if response.status_code == 403:
            message = "Channel is not currently eligible to set custom thumbnails. Enable phone verification / required channel features in YouTube Studio, then add the thumbnail manually."
            print(f"::warning::{message} API detail: {detail}")
            return False, message
        fail(f"YouTube thumbnail upload failed ({response.status_code}): {detail}")
    print("Custom JPEG thumbnail uploaded successfully.")
    return True, ""


def main():
    for key in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"):
        if not os.getenv(key, "").strip():
            fail(f"Missing GitHub Actions secret: {key}")

    config = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    output_dir = ROOT / config.get("output_dir", "output")
    video_path = output_dir / "HorrorGPay_review.mp4"
    thumbnail_path = output_dir / config.get("thumbnail_file", "thumbnail.jpg")
    story_path = output_dir / "story.json"
    if not all(path.exists() for path in (video_path, thumbnail_path, story_path)):
        fail("Upload inputs missing: expected MP4, story.json and configured thumbnail.")

    story = json.loads(story_path.read_text(encoding="utf-8"))
    title = " ".join(str(story.get("title") or "Hindi Horror Story").split())
    title = title.replace("<", "").replace(">", "")[:100] or "Hindi Horror Story | Horror GPay"

    token = get_access_token()
    channel = api_json(
        "GET", f"{API}/channels", token,
        params={"part": "id,snippet", "mine": "true"},
    )
    if not any(item.get("id") == EXPECTED_CHANNEL_ID for item in channel.get("items", [])):
        fail("Authenticated Google account does not match the configured Horror GPay channel.")

    metadata = {
        "snippet": {
            "title": title,
            "description": build_description(story, title),
            "tags": [
                "Hindi Horror Story", "Horror GPay", "Hindi Horror",
                "Horror Kahani", "Hindi Kahani", "Indian Horror Story",
                "Scary Story Hindi", "Bhoot Ki Kahani",
            ],
            "categoryId": "24",
            "defaultLanguage": "hi",
            "defaultAudioLanguage": "hi",
        },
        "status": {
            "privacyStatus": "private",
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": True,
        },
    }

    uploaded = upload_video(token, video_path, metadata)
    video_id = uploaded.get("id")
    if not video_id:
        fail(f"YouTube upload response did not contain a video ID: {uploaded}")
    returned_channel = uploaded.get("snippet", {}).get("channelId")
    if returned_channel not in (None, EXPECTED_CHANNEL_ID):
        fail("YouTube uploaded the video to an unexpected channel.")

    print(f"::notice::Video uploaded successfully: https://www.youtube.com/watch?v={video_id}")
    wait_for_processing(token, video_id)
    thumbnail_uploaded, thumbnail_note = set_thumbnail(token, video_id, thumbnail_path)

    publish_at = next_publish_time()
    publish_iso = publish_at.isoformat(timespec="seconds")
    api_json(
        "PUT", f"{API}/videos", token,
        params={"part": "status"},
        json={
            "id": video_id,
            "status": {
                "privacyStatus": "private",
                "publishAt": publish_iso,
                "selfDeclaredMadeForKids": False,
                "containsSyntheticMedia": True,
                "embeddable": True,
                "publicStatsViewable": True,
                "license": "youtube",
            },
        },
    )

    result = {
        "video_id": video_id,
        "url": f"https://www.youtube.com/watch?v={video_id}",
        "title": title,
        "channel_id": EXPECTED_CHANNEL_ID,
        "scheduled_publish_at": publish_iso,
        "timezone": "Asia/Kolkata",
        "privacy_status": "private_until_scheduled_publish",
        "thumbnail_uploaded": thumbnail_uploaded,
        "thumbnail_format": "JPEG",
        "thumbnail_note": thumbnail_note,
        "contains_synthetic_media_disclosed": True,
    }
    (output_dir / "youtube_publish_result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("::notice::YouTube upload and scheduling completed.")
    print(f"Video URL: {result['url']}")
    print(f"Scheduled publication: {publish_iso} (Asia/Kolkata)")
    summary = os.getenv("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write("## Horror GPay — YouTube upload scheduled\n\n")
            handle.write(f"- **Title:** {title}\n")
            handle.write(f"- **Video:** {result['url']}\n")
            handle.write(f"- **Publish:** {publish_iso} (Asia/Kolkata)\n")
            handle.write(f"- **Thumbnail:** {'JPEG uploaded' if thumbnail_uploaded else 'Not uploaded — ' + thumbnail_note}\n")
            handle.write("- **Synthetic media disclosure:** Enabled\n")


if __name__ == "__main__":
    main()
