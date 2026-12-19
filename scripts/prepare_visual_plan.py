"""Prepare scene-by-scene prompts for interactive ChatGPT image generation.

This script does not call an image-generation API. It creates a visual plan and
a ready-to-use prompt document for use in ChatGPT.
"""
import json
import pathlib
import requests

ROOT = pathlib.Path(__file__).resolve().parents[1]

def main():
    config = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    out = ROOT / config.get("output_dir", "output")
    story_file = out / "story.json"
    if not story_file.exists():
        raise SystemExit("Run scripts/story_generator.py first.")
    story = json.loads(story_file.read_text(encoding="utf-8"))
    title = story.get("title", "Hindi Horror Episode")
    sections = story.get("sections", [])
    narration = "\n\n".join(
        section.get("narration", section.get("text", ""))
        for section in sections
    )
    count = int(config.get("visual_scene_count", 36))
    prompt = f"""Act as a cinematic Indian horror film storyboard director.
Create exactly {count} chronological image prompts for this episode: {title}

FULL STORY / NARRATION:
{narration[:26000]}

Maintain strict continuity for recurring characters, faces, clothing, props,
locations and time of day. Use photorealistic cinematic Indian supernatural
horror, widescreen 16:9, atmospheric practical lighting, deep shadows,
restrained colors, realistic lens language and film-still composition.
No text, subtitles, logos, watermarks, collage, split screen or graphic gore.
Vary establishing wides, medium shots, close-ups, inserts and atmospheric
cutaways. Every prompt must be self-contained and visually specific.

Return valid JSON only with this shape:
{{
 "visual_style":"global style description",
 "character_bible":["consistent character descriptions"],
 "shots":[
  {{"id":"scene_001","narration_beat":"short beat",
   "prompt":"complete standalone image prompt"}}
 ]
}}
"""
    response = requests.post(
        config["ollama_url"],
        json={"model": config["model"], "prompt": prompt, "stream": False, "format": "json"},
        timeout=1800,
    )
    response.raise_for_status()
    plan = json.loads(response.json()["response"])
    shots = plan.get("shots", [])
    if not shots:
        raise SystemExit("Ollama returned an empty shot list.")
    (out / "visual_plan.json").write_text(
        json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    lines = [
        f"# ChatGPT image prompts — {title}", "",
        "Generate one separate 16:9 cinematic image for each scene. Keep recurring",
        "characters visually consistent with the character bible. Do not combine",
        "scenes into a collage. Save files as scene_001.png, scene_002.png, etc.", "",
        "## Global visual style", plan.get("visual_style", ""), "",
        "## Character continuity bible",
    ]
    lines.extend(f"- {item}" for item in plan.get("character_bible", []))
    lines += ["", "## Scene prompts", ""]
    for i, shot in enumerate(shots, 1):
        scene_id = shot.get("id", f"scene_{i:03d}")
        lines += [f"### {scene_id}", shot.get("narration_beat", ""), "",
                  shot.get("prompt", ""), ""]
    (out / "chatgpt_image_prompts.md").write_text("\n".join(lines), encoding="utf-8")
    visuals = ROOT / config.get("visuals_dir", "output/visuals")
    visuals.mkdir(parents=True, exist_ok=True)
    print(f"Prepared {len(shots)} scene prompts.")
    print(f"Open: {out / 'chatgpt_image_prompts.md'}")
    print(f"Save generated images in: {visuals}")

if __name__ == "__main__":
    main()
