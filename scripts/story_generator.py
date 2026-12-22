"""Generate an original Hindi horror story using Cloudflare Workers AI."""
import json
import os
import pathlib
import re
import requests

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODEL = "@cf/meta/llama-3.1-8b-instruct"


def extract_text(value):
    """Handle Workers AI responses returned as text or structured dictionaries."""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, dict):
        for key in ("response", "content", "text", "generated_text", "output"):
            if key in value:
                found = extract_text(value[key])
                if found:
                    return found
        return ""
    if isinstance(value, list):
        return "\\n".join(x for x in (extract_text(v) for v in value) if x)
    return ""


def clean_json_text(raw):
    """Remove common model formatting mistakes without changing story prose."""
    raw = raw.strip().lstrip("\\ufeff")
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\\s*", "", raw, flags=re.IGNORECASE)
        raw = re.sub(r"\\s*```$", "", raw)
    # Llama occasionally appends a transliteration in parentheses after a
    # quoted title/heading, which is invalid JSON (e.g. "title": "शीर्षक" (Title)).
    raw = re.sub(
        r'("(?:title|logline|heading)"\\s*:\\s*"(?:(?:\\\\.)|[^"\\\\])*")\\s*\\([^()\\n]*\\)(\\s*[,}])',
        r"\\1\\2",
        raw,
    )
    # Remove trailing commas before closing JSON containers.
    raw = re.sub(r",\\s*([}\\]])", r"\\1", raw)
    return raw


def parse_json_response(value, required_keys):
    if isinstance(value, dict) and all(k in value for k in required_keys):
        return value
    raw = clean_json_text(extract_text(value))
    if not raw:
        raise RuntimeError(f"Workers AI returned an unsupported response type: {type(value).__name__}")
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError(
            f"Workers AI did not return valid JSON: {exc}; response starts: {raw[:400]!r}"
        ) from exc
    if not isinstance(parsed, dict) or not all(k in parsed for k in required_keys):
        raise RuntimeError(f"Workers AI JSON is missing required keys: {required_keys}")
    return parsed


def run_model(prompt, max_tokens=8192, temperature=0.85):
    account = os.environ["CLOUDFLARE_ACCOUNT_ID"].strip()
    token = os.environ["CLOUDFLARE_API_TOKEN"].strip()
    url = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{MODEL}"
    payload = {
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a professional Hindi horror screenwriter. "
                    "Return exactly one valid JSON object. Do not add explanations, "
                    "markdown fences, transliterations outside JSON strings, or comments."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        "max_tokens": max_tokens,
        "temperature": temperature,
    }
    response = requests.post(
        url,
        headers={"Authorization": f"Bearer {token}"},
        json=payload,
        timeout=900,
    )
    response.raise_for_status()
    data = response.json()
    if not data.get("success", True):
        raise RuntimeError(f"Cloudflare Workers AI error: {data.get('errors')}")
    result = data.get("result") or {}
    if isinstance(result, dict):
        return result.get("response", result)
    return result


def generate_story(prompt):
    """Generate once; use one small repair call only if the model emits invalid JSON."""
    raw = run_model(prompt)
    try:
        return parse_json_response(raw, ("title", "sections"))
    except RuntimeError as first_error:
        malformed = extract_text(raw)
        if not malformed:
            raise
        print(f"Story JSON needs repair; retrying once: {first_error}")
        repair_prompt = (
            "Repair the following Hindi horror story into syntactically valid JSON. "
            'Preserve all story content and wording. Required top-level keys: "title", '
            '"logline", and "sections". Each section must have "heading" and "narration". '
            "Do not summarize, rewrite, or omit content. Remove any transliteration "
            "outside quoted JSON values. Return JSON only.\n\n"
            "BROKEN JSON:\\n" + malformed[:50000]
        )
        repaired = run_model(repair_prompt, max_tokens=8192, temperature=0.1)
        return parse_json_response(repaired, ("title", "sections"))


def main():
    config = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    prompt = (
        (ROOT / "stories" / "story_prompt.txt").read_text(encoding="utf-8")
        + f"\\nStory target: {config.get('target_minutes', 18)} minutes, "
        f"approximately {config.get('target_words', 2200)} Hindi words."
    )
    story = generate_story(prompt)
    if not isinstance(story.get("title"), str) or not story["title"].strip():
        raise RuntimeError("Model returned an empty or invalid story title.")
    sections = story.get("sections")
    if not isinstance(sections, list) or not sections:
        raise RuntimeError("Model returned no story sections.")
    valid_sections = [
        section for section in sections
        if isinstance(section, dict) and isinstance(section.get("narration"), str)
        and section["narration"].strip()
    ]
    if not valid_sections:
        raise RuntimeError("Model returned no sections with usable narration.")
    story["sections"] = valid_sections
    out = ROOT / config.get("output_dir", "output")
    out.mkdir(parents=True, exist_ok=True)
    (out / "story.json").write_text(
        json.dumps(story, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    narration = "\\n\\n".join(section["narration"] for section in valid_sections)
    (out / "narration.txt").write_text(narration, encoding="utf-8")
    print(
        f"Story generated: {story['title']}; sections={len(valid_sections)}; "
        f"narration_chars={len(narration)}"
    )


if __name__ == "__main__":
    if not os.getenv("CLOUDFLARE_API_TOKEN") or not os.getenv("CLOUDFLARE_ACCOUNT_ID"):
        raise SystemExit("Missing Cloudflare Actions credentials.")
    main()
