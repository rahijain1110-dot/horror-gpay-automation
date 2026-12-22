"""Create a cinematic scene plan with retryable JSON parsing."""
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
    if isinstance(value, list): return "\n".join(x for x in (extract_text(v) for v in value) if x)
    return ""


def parse_plan(value):
    if isinstance(value, dict) and "shots" in value: return value
    raw = extract_text(value).strip().lstrip("\ufeff")
    if raw.startswith(chr(96) * 3):
        raw = re.sub(r"^" + re.escape(chr(96) * 3) + r"(?:json)?\s*", "", raw, flags=re.I)
        raw = re.sub(r"\s*" + re.escape(chr(96) * 3) + r"$", "", raw)
    start, end = raw.find("{"), raw.rfind("}")
    if start >= 0 and end > start: raw = raw[start:end + 1]
    raw = re.sub(r",\s*([}\]])", r"\1", raw)
    # Repair literal escaped-newline separators emitted between JSON fields.
    raw = raw.replace("," + chr(92) + "n" + chr(34), "," + chr(10) + chr(34))
    plan = json.loads(raw)
    if not isinstance(plan, dict) or not isinstance(plan.get("shots"), list):
        raise RuntimeError("Storyboard JSON must contain a shots array.")
    return plan


def request_plan(prompt, account, token):
    url = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{MODEL}"
    payload = {"messages": [
        {"role": "system", "content": "You are a storyboard artist. Output compact valid JSON only. No markdown."},
        {"role": "user", "content": prompt}], "max_tokens": 8192, "temperature": 0.45}
    response = requests.post(url, headers={"Authorization": f"Bearer {token}"}, json=payload, timeout=900)
    response.raise_for_status()
    data = response.json()
    if not data.get("success", True): raise RuntimeError(f"Cloudflare Workers AI error: {data.get('errors')}")
    result = data.get("result") or {}
    return result.get("response", result) if isinstance(result, dict) else result


def main():
    config = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    out = ROOT / config.get("output_dir", "output")
    story = json.loads((out / "story.json").read_text(encoding="utf-8"))
    narration = "\n\n".join(s.get("narration", "") for s in story.get("sections", []))
    count = int(config.get("visual_scene_count", 24))
    account, token = os.environ["CLOUDFLARE_ACCOUNT_ID"].strip(), os.environ["CLOUDFLARE_API_TOKEN"].strip()
    prompt = f"""Create exactly {count} chronological, self-contained image prompts for this Hindi horror episode.
Title: {story.get('title', 'Hindi Horror Episode')}
Story: {narration[:14000]}
Maintain recurring character faces, clothing, props, locations and timeline. Photorealistic Indian settings,
cinematic practical lighting, deep shadows, widescreen composition. No text, logos, watermarks, collage,
split-screen or graphic gore. Keep each prompt concise (maximum 35 words).
Return one compact valid JSON object with keys visual_style, character_bible, shots.
Each shots item: id (scene_001 etc), narration_beat (short), prompt (standalone image prompt).
Exactly {count} shots. JSON only."""
    last_error = None
    for attempt in range(3):
        try:
            value = request_plan(prompt, account, token) if attempt == 0 else request_plan(
                "Repair this into valid compact JSON with exactly the requested shots. Keep prompts concise. "
                f"Original request: {prompt}\nInvalid response: {extract_text(value)[:10000]}", account, token)
            plan = parse_plan(value)
            shots = plan["shots"]
            if len(shots) < count: raise RuntimeError(f"Only {len(shots)} shots returned; expected {count}.")
            if any(not isinstance(s, dict) or not s.get("prompt") for s in shots[:count]):
                raise RuntimeError("One or more storyboard shots have no prompt.")
            plan["shots"] = shots[:count]
            (out / "visual_plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"Prepared {len(plan['shots'])} cinematic scenes.")
            return
        except (json.JSONDecodeError, RuntimeError) as exc:
            last_error = exc
            print(f"Storyboard attempt {attempt + 1}/3 failed: {exc}")
    raise RuntimeError(f"Storyboard generation failed after 3 attempts: {last_error}")


if __name__ == "__main__":
    main()
