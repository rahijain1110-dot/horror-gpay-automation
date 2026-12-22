"""Update the thumbnail and schedule an already-uploaded Horror GPay video.

This script never uploads an MP4. It verifies the target channel and only updates
an existing private video supplied through YOUTUBE_VIDEO_ID.
"""
import json
import os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import requests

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
        fail(f"Google OAuth token refresh failed ({response.status_code}): {response.text[:1000]}")
    token = response.json().get("access_token")
    if not token:
        fail("Google OAuth response did not include an access token.")
    return token


def api_request(method, url, token, **kwargs):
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


def main():
    required = ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN", "YOUTUBE_VIDEO_ID")
    for key in required:
        if not os.getenv(key, "").strip():
            fail(f"Missing required environment variable: {key}")

    video_id = os.environ["YOUTUBE_VIDEO_ID"].strip()
    if len(video_id) != 11 or any(ch not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for ch in video_id):
        fail("YOUTUBE_VIDEO_ID must be the 11-character ID from the YouTube video URL.")

    token = get_access_token()
    channels = api_request("GET", f"{API}/channels", token, params={"part": "id", "mine": "true"})
    if not any(item.get("id") == EXPECTED_CHANNEL_ID for item in channels.get("items", [])):
        fail("Authenticated Google account does not match the configured Horror GPay channel.")

    result = api_request(
        "GET", f"{API}/videos", token,
        params={"part": "id,snippet,status", "id": video_id},
    )
    items = result.get("items", [])
    if not items:
        fail(f"YouTube video {video_id} was not found or is not accessible to this account.")
    video = items[0]
    snippet = video.get("snippet", {})
    current = video.get("status", {})
    if snippet.get("channelId") != EXPECTED_CHANNEL_ID:
        fail("Safety check failed: this video does not belong to the configured Horror GPay channel.")

    privacy = current.get("privacyStatus")
    if privacy != "private":
        fail(f"Safety stop: video is currently '{privacy}', not private. No changes were made.")

    # YouTube's videos.update status part needs the writable status fields.
    status = {
        "privacyStatus": "private",
        "selfDeclaredMadeForKids": bool(current.get("selfDeclaredMadeForKids", False)),
    }
    for field in ("embeddable", "publicStatsViewable", "license", "madeForKids", "containsSyntheticMedia"):
        if field in current:
            status[field] = current[field]

    # Thumbnail failure is non-fatal: scheduling the already-uploaded video can still succeed.
    thumbnail_path = "output/thumbnail.jpg"
    thumbnail_uploaded = False
    thumbnail_note = ""
    if not os.path.isfile(thumbnail_path):
        thumbnail_note = "thumbnail.jpg missing from workflow artifact"
        print(f"::warning::{thumbnail_note}")
    else:
        size = os.path.getsize(thumbnail_path)
        if size < 4 or size > 2_000_000:
            thumbnail_note = f"invalid JPEG size: {size} bytes"
            print(f"::warning::{thumbnail_note}")
        else:
            with open(thumbnail_path, "rb") as image:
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
            if response.ok:
                thumbnail_uploaded = True
                print("Custom thumbnail uploaded successfully.")
            else:
                try:
                    detail = response.json()
                except ValueError:
                    detail = response.text[:1000]
                thumbnail_note = f"thumbnail API returned {response.status_code}: {detail}"
                print(f"::warning::Thumbnail update failed; continuing to schedule: {thumbnail_note}")

    publish_at = next_publish_time()
    publish_iso = publish_at.isoformat(timespec="seconds")
    status["publishAt"] = publish_iso
    api_request(
        "PUT", f"{API}/videos", token,
        params={"part": "status"},
        json={"id": video_id, "status": status},
    )

    receipt = {
        "video_id": video_id,
        "url": f"https://www.youtube.com/watch?v={video_id}",
        "title": snippet.get("title", ""),
        "channel_id": EXPECTED_CHANNEL_ID,
        "scheduled_publish_at": publish_iso,
        "timezone": "Asia/Kolkata",
        "privacy_status": "private_until_scheduled_publish",
        "thumbnail_uploaded": thumbnail_uploaded,
        "thumbnail_note": thumbnail_note,
        "new_video_uploaded": False,
    }
    os.makedirs("output", exist_ok=True)
    with open("output/youtube_existing_video_update.json", "w", encoding="utf-8") as handle:
        json.dump(receipt, handle, ensure_ascii=False, indent=2)

    print(f"::notice::Existing video scheduled: {receipt['url']}")
    print(f"Scheduled publication: {publish_iso} (Asia/Kolkata)")
    print(f"Custom thumbnail uploaded: {thumbnail_uploaded}")
    summary = os.getenv("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write("## Horror GPay — Existing video updated\n\n")
            handle.write(f"- **Video:** {receipt['url']}\n")
            handle.write(f"- **Publish:** {publish_iso} (Asia/Kolkata)\n")
            handle.write(f"- **Thumbnail:** {'Uploaded' if thumbnail_uploaded else 'Not uploaded — ' + thumbnail_note}\n")
            handle.write("- **New upload:** No — existing video only\n")


if __name__ == "__main__":
    main()
