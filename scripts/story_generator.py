"""Generate and validate an original short Hindi horror story."""
import json
import os
import pathlib
import re
import requests

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODEL = "@cf/meta/llama-3.1-8b-instruct"


def extract_text(value):
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, dict):
        for key in ("response", "content", "text", "generated_text", "output"):
            if key in value:
                found = extract_text(value[key])
                if found:
                    return found
    if isinstance(value, list):
        return "\n".join(x for x in (extract_text(v) for v in value) if x)
    return ""


def clean_json_text(raw):
    raw = raw.strip().lstrip("\ufeff")
    fence = chr(96) * 3
    if raw.startswith(fence):
        raw = re.sub(r"^" + re.escape(fence) + r"(?:json)?\\s*", "", raw, flags=re.IGNORECASE)
        raw = re.sub(r"\\s*" + re.escape(fence) + r"$", "", raw)
    return re.sub(r",\\s*([}\\]])", r"\\1", raw)


def parse_json_response(value, required_keys):
    if isinstance(value, dict) and all(k in value for k in required_keys):
        return value
    raw = clean_json_text(extract_text(value))
    if not raw:
        raise RuntimeError("Workers AI returned an empty response.")
    parsed = json.loads(raw)
    if not isinstance(parsed, dict) or not all(k in parsed for k in required_keys):
        raise RuntimeError(f"Story JSON is missing required keys: {required_keys}")
    return parsed


def run_model(prompt, max_tokens=8192, temperature=0.8):
    account = os.environ["CLOUDFLARE_ACCOUNT_ID"].strip()
    token = os.environ["CLOUDFLARE_API_TOKEN"].strip()
    url = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{MODEL}"
    response = requests.post(url, headers={"Authorization": f"Bearer {token}"},
        json={"messages": [
            {"role": "system", "content": "You are a professional Hindi horror screenwriter. Return exactly one valid JSON object, with natural spoken Hindi and no markdown."},
            {"role": "user", "content": prompt}],
            "max_tokens": max_tokens, "temperature": temperature}, timeout=900)
    response.raise_for_status()
    data = response.json()
    if not data.get("success", True):
        raise RuntimeError(f"Workers AI error: {data.get('errors')}")
    result = data.get("result") or {}
    return result.get("response", result) if isinstance(result, dict) else result


def narration_text(story):
    return "\n\n".join(s["narration"].strip() for s in story["sections"])


def word_count(text):
    return len(re.findall(r"[^\\s]+", text))


def validate_story(story, minimum, maximum):
    problems = []
    if not isinstance(story.get("title"), str) or len(story["title"].strip()) < 3:
        problems.append("title missing or too short")
    sections = story.get("sections")
    if not isinstance(sections, list) or not 4 <= len(sections) <= 6:
        problems.append("use 4–6 substantial story sections")
        sections = sections if isinstance(sections, list) else []
    usable = [s for s in sections if isinstance(s, dict)
              and isinstance(s.get("narration"), str) and s["narration"].strip()]
    if len(usable) < 4:
        problems.append("at least four non-empty narration sections are required")
    text = "\n".join(s["narration"] for s in usable)
    count = word_count(text)
    if count < minimum:
        problems.append(f"story is too short ({count} whitespace-delimited words; minimum {minimum})")
    if count > maximum:
        problems.append(f"story is too long ({count} words; maximum {maximum})")
    if len(text) < 1800:
        problems.append("story lacks enough narrative substance")
    if text.count('"') + text.count("“") < 2:
        problems.append("include believable spoken dialogue")
    return problems, usable, count


def main():
    config = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    minimum = int(config.get("min_story_words", 380))
    maximum = int(config.get("max_story_words", 850))
    target = int(config.get("target_words", 560))
    base_prompt = (ROOT / "stories" / "story_prompt.txt").read_text(encoding="utf-8")
    prompt = f"{base_prompt}\\nTarget: approximately {target} words; acceptable range {minimum}–{maximum} words."
    story = parse_json_response(run_model(prompt), ("title", "sections"))
    problems, usable, count = validate_story(story, minimum, maximum)
    if problems:
        print("Initial story failed validation: " + "; ".join(problems))
        repair = (
            "Rewrite this story to fix every listed issue. Preserve its original premise if coherent; "
            "improve natural spoken Hindi, causal clarity, escalating suspense, fair foreshadowed twist, "
            "character/location continuity and satisfying ending. Return JSON only with title, logline, "
            "and 4–6 sections each containing heading and narration. Do not summarize. "
            f"Target {target} words; allowed {minimum}–{maximum}.\nISSUES: "
            + "; ".join(problems) + "\nSTORY JSON:\n" + json.dumps(story, ensure_ascii=False)
        )
        story = parse_json_response(run_model(repair, temperature=0.35), ("title", "sections"))
        problems, usable, count = validate_story(story, minimum, maximum)
    if problems:
        raise RuntimeError("Story quality gate failed after rewrite: " + "; ".join(problems))
    story["sections"] = usable
    out = ROOT / config.get("output_dir", "output")
    out.mkdir(parents=True, exist_ok=True)
    (out / "story.json").write_text(json.dumps(story, ensure_ascii=False, indent=2), encoding="utf-8")
    narration = narration_text(story)
    (out / "narration.txt").write_text(narration, encoding="utf-8")
    report = {"title": story["title"], "word_count": count, "sections": len(usable),
              "validation": "passed", "duration_target_minutes": config.get("target_minutes", 4)}
    (out / "story_quality.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Story quality gate passed: {story['title']}; {count} words; {len(usable)} sections.")


if __name__ == "__main__":
    if not os.getenv("CLOUDFLARE_API_TOKEN") or not os.getenv("CLOUDFLARE_ACCOUNT_ID"):
        raise SystemExit("Missing Cloudflare Actions credentials.")
    main()
