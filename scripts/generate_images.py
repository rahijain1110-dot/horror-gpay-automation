"""Generate storyboard images through Cloudflare Workers AI FLUX.1 Schnell.

Credentials are read from environment variables or a local .env file:
  CLOUDFLARE_ACCOUNT_ID
  CLOUDFLARE_API_TOKEN

The API token is never written to disk or logged.
"""
import base64
import json
import os
import pathlib
import random
import sys
import time

import requests

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODEL = "@cf/black-forest-labs/flux-1-schnell"


def load_dotenv():
    env_file = ROOT / ".env"
    if not env_file.exists():
        return
    for raw in env_file.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def save_image(response, destination):
    content_type = response.headers.get("content-type", "").lower()
    if "image/" in content_type:
        data = response.content
    else:
        payload = response.json()
        if not payload.get("success", True):
            raise RuntimeError(f"Cloudflare API error: {payload.get('errors', payload)}")
        result = payload.get("result") or {}
        encoded = result.get("image") or result.get("image_base64")
        if not encoded:
            raise RuntimeError(f"Unexpected image response fields: {list(result.keys())}")
        data = base64.b64decode(encoded)
    if not data:
        raise RuntimeError("Cloudflare returned an empty image.")
    destination.write_bytes(data)


def generate_one(session, endpoint, prompt, destination, steps, retries):
    for attempt in range(retries + 1):
        try:
            response = session.post(
                endpoint,
                json={"prompt": prompt, "steps": steps},
                timeout=240,
            )
            if response.status_code == 429 or response.status_code >= 500:
                if attempt < retries:
                    delay = min(60, (2 ** attempt) * 5) + random.random() * 2
                    print(f"Temporary API response {response.status_code}; retrying in {delay:.1f}s")
                    time.sleep(delay)
                    continue
            response.raise_for_status()
            save_image(response, destination)
            return
        except (requests.RequestException, ValueError, RuntimeError) as exc:
            if attempt >= retries:
                raise
            delay = min(60, (2 ** attempt) * 5) + random.random() * 2
            print(f"Generation attempt {attempt + 1} failed: {exc}; retrying in {delay:.1f}s")
            time.sleep(delay)


def main():
    load_dotenv()
    account_id = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    api_token = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
    if not account_id or not api_token:
        raise SystemExit(
            "Missing CLOUDFLARE_ACCOUNT_ID or CLOUDFLARE_API_TOKEN. "
            "Copy .env.example to .env and fill them in."
        )

    config_path = ROOT / "config.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    output_dir = ROOT / config.get("output_dir", "output")
    plan_path = output_dir / "visual_plan.json"
    if not plan_path.exists():
        raise SystemExit("Missing output/visual_plan.json. Run prepare_visual_plan.py first.")
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    shots = plan.get("shots", [])
    if not shots:
        raise SystemExit("Visual plan contains no shots.")

    visuals_dir = ROOT / config.get("visuals_dir", "output/visuals")
    visuals_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = visuals_dir / "generation_manifest.json"
    manifest = {}
    if manifest_path.exists():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            manifest = {}

    steps = int(config.get("flux_steps", 4))
    retries = int(config.get("image_generation_retries", 3))
    max_images = int(config.get("max_images_per_episode", 36))
    endpoint = (
        f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{MODEL}"
    )
    session = requests.Session()
    session.headers.update({
        "Authorization": f"Bearer {api_token}",
        "Content-Type": "application/json",
    })

    generated = 0
    skipped = 0
    for index, shot in enumerate(shots[:max_images], 1):
        scene_id = shot.get("id", f"scene_{index:03d}")
        destination = visuals_dir / f"scene_{index:03d}.png"
        if destination.exists() and destination.stat().st_size > 0:
            skipped += 1
            print(f"[{index}/{min(len(shots), max_images)}] Already exists: {destination.name}")
            continue
        prompt = shot.get("prompt", "").strip()
        if not prompt:
            print(f"Skipping {scene_id}: empty prompt")
            continue
        full_prompt = (
            f"{prompt}\n\n"
            "Cinematic Indian supernatural horror film still, photorealistic, "
            "wide landscape composition, 16:9 framing, coherent realistic "
            "cinematography, atmospheric practical lighting, detailed environment. "
            "No text, captions, letters, logos, watermark, collage or split screen."
        )
        print(f"[{index}/{min(len(shots), max_images)}] Generating {scene_id}...")
        generate_one(session, endpoint, full_prompt, destination, steps, retries)
        manifest[scene_id] = {
            "file": destination.name,
            "model": MODEL,
            "steps": steps,
            "status": "generated",
        }
        manifest_path.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        generated += 1
        print(f"Saved {destination}")

    print(f"Image generation finished. New: {generated}; already present: {skipped}.")
    print(f"Images: {visuals_dir}")
    print(f"Manifest: {manifest_path}")
    if len(shots) > max_images:
        print(f"NOTE: {len(shots) - max_images} shots were not processed due to max_images_per_episode.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Stopped by user. Completed images are preserved; rerun to resume.")
        sys.exit(130)
