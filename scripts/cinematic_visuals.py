"""Create a cinematic shot list with Ollama and render stills through ComfyUI's local API.

Requires a ComfyUI API workflow exported in API format. See docs/COMFYUI_SETUP.md.
"""
import json
import pathlib
import re
import time
import uuid
import requests

ROOT = pathlib.Path(__file__).resolve().parents[1]

def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))

def make_shotlist(config, story, out_dir):
    title = story.get("title", "Hindi Horror Story")
    sections = story.get("sections", [])
    narration = "\n\n".join(s.get("narration", "") for s in sections)
    prompt = f"""
You are a cinematic horror film director and storyboard artist.
Create a visual shot list for this original Hindi horror episode: {title}
Narration:
{narration[:24000]}

Create exactly {config.get('visual_scene_count', 36)} shots in chronological order.
Maintain continuity of characters, wardrobe, props, architecture and locations.
Setting should feel authentically Indian, with grounded Indian faces and environments.
Look: photorealistic cinematic Indian supernatural horror, atmospheric practical lighting,
deep shadows, restrained color, realistic lens language, film still, 16:9 composition.
No text, subtitles, logos, watermarks, collage, split screen or graphic gore.
Vary wide establishing shots, medium shots, close-ups, inserts and atmospheric cutaways.
Avoid repeating the same composition. Keep every prompt self-contained and visually specific.

Return JSON only:
{{"visual_style":"one concise global style description",
"character_bible":["consistent description for each recurring character"],
"shots":[{{"id":"scene_001","narration_beat":"short beat",
"duration_seconds":12,"camera":"shot size and camera movement",
"prompt":"complete image generation prompt",
"negative_prompt":"things to avoid"}}]}}
"""
    r = requests.post(config["ollama_url"], json={
        "model": config["model"], "prompt": prompt, "stream": False, "format": "json"
    }, timeout=1800)
    r.raise_for_status()
    data = json.loads(r.json()["response"])
    if not data.get("shots"):
        raise ValueError("Ollama returned no shots.")
    (out_dir / "shotlist.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data

def set_node_input(workflow, node_id, input_name, value):
    node_id = str(node_id)
    if node_id not in workflow:
        raise KeyError(f"Workflow node {node_id} not found. Check workflow_node_ids in config.json.")
    inputs = workflow[node_id].get("inputs", {})
    if input_name not in inputs:
        raise KeyError(f"Input '{input_name}' not found on workflow node {node_id}.")
    inputs[input_name] = value

def comfy_generate(config, shot, out_dir, index):
    api = config["comfyui"]
    workflow = load_json(ROOT / api["workflow_file"])
    mapping = api["workflow_node_ids"]
    seed = int(time.time()) + index
    set_node_input(workflow, mapping["positive_prompt_node"], mapping.get("positive_prompt_input", "text"), shot["prompt"])
    if mapping.get("negative_prompt_node"):
        set_node_input(workflow, mapping["negative_prompt_node"], mapping.get("negative_prompt_input", "text"), shot.get("negative_prompt", ""))
    if mapping.get("seed_node"):
        set_node_input(workflow, mapping["seed_node"], mapping.get("seed_input", "seed"), seed)

    base = api.get("url", "http://127.0.0.1:8188").rstrip("/")
    client_id = str(uuid.uuid4())
    response = requests.post(base + "/prompt", json={"prompt": workflow, "client_id": client_id}, timeout=60)
    response.raise_for_status()
    prompt_id = response.json()["prompt_id"]
    deadline = time.time() + int(api.get("timeout_seconds", 900))
    while time.time() < deadline:
        history_response = requests.get(f"{base}/history/{prompt_id}", timeout=30)
        history_response.raise_for_status()
        history = history_response.json().get(prompt_id, {})
        outputs = history.get("outputs", {})
        images = []
        for node in outputs.values():
            images.extend(node.get("images", []))
        if images:
            item = images[0]
            img = requests.get(base + "/view", params={
                "filename": item["filename"],
                "subfolder": item.get("subfolder", ""),
                "type": item.get("type", "output")
            }, timeout=120)
            img.raise_for_status()
            path = out_dir / f"{shot.get('id', f'scene_{index:03d}')}.png"
            path.write_bytes(img.content)
            return path
        time.sleep(3)
    raise TimeoutError(f"ComfyUI timed out for {shot.get('id')}")

def main():
    config = load_json(ROOT / "config.json")
    out = ROOT / config.get("output_dir", "output")
    out.mkdir(parents=True, exist_ok=True)
    story_path = out / "story.json"
    if not story_path.exists():
        raise SystemExit("Run scripts/story_generator.py first.")
    if not config.get("comfyui", {}).get("workflow_file"):
        raise SystemExit("Configure ComfyUI workflow_file in config.json. See docs/COMFYUI_SETUP.md.")
    story = load_json(story_path)
    shotlist = make_shotlist(config, story, out)
    image_dir = out / "visuals"
    image_dir.mkdir(exist_ok=True)
    manifest = []
    for i, shot in enumerate(shotlist["shots"], 1):
        target = image_dir / f"{shot.get('id', f'scene_{i:03d}')}.png"
        if target.exists() and not config.get("regenerate_visuals", False):
            print(f"Keeping existing {target.name}")
        else:
            target = comfy_generate(config, shot, image_dir, i)
            print(f"Generated {target.name}")
        manifest.append({
            "id": shot.get("id"), "image": target.relative_to(ROOT).as_posix(),
            "narration_beat": shot.get("narration_beat"),
            "duration_seconds": shot.get("duration_seconds", 12),
            "camera": shot.get("camera")
        })
    (out / "visual_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Visuals ready: {len(manifest)} images in {image_dir}")

if __name__ == "__main__":
    main()
