import json
import pathlib
import requests

ROOT = pathlib.Path(__file__).resolve().parents[1]

def main():
    config = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    prompt = (ROOT / "stories" / "story_prompt.txt").read_text(encoding="utf-8")
    prompt += f"\nStory target: {config.get('target_minutes', 18)} minutes, approximately {config.get('target_words', 2200)} words."
    response = requests.post(
        config["ollama_url"],
        json={"model": config["model"], "prompt": prompt, "stream": False, "format": "json"},
        timeout=1800,
    )
    response.raise_for_status()
    raw = response.json()["response"]
    story = json.loads(raw)
    out = ROOT / config.get("output_dir", "output")
    out.mkdir(parents=True, exist_ok=True)
    (out / "story.json").write_text(json.dumps(story, ensure_ascii=False, indent=2), encoding="utf-8")
    narration = "\n\n".join(s["narration"] for s in story["sections"])
    (out / "narration.txt").write_text(narration, encoding="utf-8")
    print(f"Story saved: {out / 'story.json'}")
    print(f"Title: {story.get('title', 'Untitled')}")

if __name__ == "__main__":
    main()
