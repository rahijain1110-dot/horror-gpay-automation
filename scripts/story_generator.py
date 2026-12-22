"""Generate and validate an original short Hindi horror story."""
import json, os, pathlib, re, requests

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODEL = "@cf/meta/llama-3.1-8b-instruct"


def extract_text(value):
    if isinstance(value, str): return value.strip()
    if isinstance(value, dict):
        for key in ("response", "content", "text", "generated_text", "output"):
            if key in value:
                found = extract_text(value[key])
                if found: return found
    if isinstance(value, list):
        return "\n".join(x for x in (extract_text(v) for v in value) if x)
    return ""


def clean_json_text(raw):
    raw = raw.strip().lstrip("\ufeff")
    fence = chr(96) * 3
    if raw.startswith(fence):
        raw = re.sub(r"^" + re.escape(fence) + r"(?:json)?\s*", "", raw, flags=re.I)
        raw = re.sub(r"\s*" + re.escape(fence) + r"$", "", raw)
    start, end = raw.find("{"), raw.rfind("}")
    if start >= 0 and end > start: raw = raw[start:end + 1]
    return re.sub(r",\s*([}\]])", r"\1", raw)


def parse_json_response(value, required_keys):
    if isinstance(value, dict) and all(k in value for k in required_keys): return value
    raw = clean_json_text(extract_text(value))
    if not raw: raise RuntimeError("Workers AI returned an empty response.")
    parsed = json.loads(raw)
    if not isinstance(parsed, dict) or not all(k in parsed for k in required_keys):
        raise RuntimeError(f"JSON response missing required keys: {required_keys}")
    return parsed


def run_model(prompt, max_tokens=6144, temperature=0.75):
    account, token = os.environ["CLOUDFLARE_ACCOUNT_ID"].strip(), os.environ["CLOUDFLARE_API_TOKEN"].strip()
    url = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{MODEL}"
    response = requests.post(url, headers={"Authorization": f"Bearer {token}"},
        json={"messages": [
            {"role": "system", "content": "You are a professional Hindi horror screenwriter. Return one compact, valid JSON object only. No markdown."},
            {"role": "user", "content": prompt}], "max_tokens": max_tokens, "temperature": temperature}, timeout=900)
    response.raise_for_status()
    data = response.json()
    if not data.get("success", True): raise RuntimeError(f"Workers AI error: {data.get('errors')}")
    result = data.get("result") or {}
    return result.get("response", result) if isinstance(result, dict) else result


def generate_json(prompt, required_keys, temperature=0.75):
    last = None
    for attempt in range(3):
        request = prompt if attempt == 0 else (
            "Return a complete, syntactically valid compact JSON object. Do not truncate. "
            "Use short strings and no markdown. Required keys: " + ", ".join(required_keys) +
            ". Correct the previous invalid response and satisfy the original request.\n"
            + (extract_text(last)[:12000] if last is not None else prompt[:12000]))
        last = run_model(request, max_tokens=6144 if attempt == 0 else 4096,
                         temperature=temperature if attempt == 0 else 0.25)
        try: return parse_json_response(last, required_keys)
        except (json.JSONDecodeError, RuntimeError) as exc:
            print(f"JSON response attempt {attempt + 1}/3 invalid: {exc}")
    raise RuntimeError("Workers AI failed to return valid JSON after 3 attempts.")


def narration_text(story):
    return "\n\n".join(s["narration"].strip() for s in story["sections"])


def word_count(text):
    return len(re.findall(r"[^\s]+", text))


def validate_story(story, minimum, maximum):
    problems = []
    if not isinstance(story.get("title"), str) or len(story["title"].strip()) < 3:
        problems.append("title missing or too short")
    sections = story.get("sections")
    if not isinstance(sections, list) or not 4 <= len(sections) <= 6:
        problems.append("use 4–6 substantial story sections")
        sections = sections if isinstance(sections, list) else []
    usable = [s for s in sections if isinstance(s, dict) and isinstance(s.get("narration"), str) and s["narration"].strip()]
    if len(usable) < 4: problems.append("at least four non-empty narration sections are required")
    text = "\n".join(s["narration"] for s in usable)
    count = word_count(text)
    if count < minimum: problems.append(f"story is too short ({count} words; minimum {minimum})")
    if count > maximum: problems.append(f"story is too long ({count} words; maximum {maximum})")
    if len(text) < 1300: problems.append("story lacks enough narrative substance")
    if not re.search(r'[“"「].+?[”"」]', text, re.S): problems.append("include believable spoken dialogue")
    return problems, usable, count


def main():
    config = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    minimum, maximum = int(config.get("min_story_words", 300)), int(config.get("max_story_words", 850))
    target = int(config.get("target_words", 430))
    base_prompt = (ROOT / "stories" / "story_prompt.txt").read_text(encoding="utf-8")
    prompt = f"{base_prompt}\nTarget approximately {target} spoken words; acceptable range {minimum}–{maximum}. Return compact JSON."
    story = generate_json(prompt, ("title", "sections"))
    problems, usable, count = validate_story(story, minimum, maximum)
    if problems:
        print("Initial story failed validation: " + "; ".join(problems))
        repair = ("Rewrite the story to fix every issue. Keep the premise, improve natural spoken Hindi, causal clarity, "
                  "suspense, fair twist and satisfying ending. Do not summarize. Use 4–6 sections and compact JSON. "
                  f"Target {target} words, allowed {minimum}–{maximum}. Issues: {'; '.join(problems)}\n"
                  + json.dumps(story, ensure_ascii=False))
        story = generate_json(repair, ("title", "sections"), temperature=0.3)
        problems, usable, count = validate_story(story, minimum, maximum)
    if problems: raise RuntimeError("Story quality gate failed after rewrite: " + "; ".join(problems))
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
