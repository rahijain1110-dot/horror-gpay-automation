"""Generate an original Hindi horror story using Cloudflare Workers AI."""
import json, os, pathlib, requests
ROOT=pathlib.Path(__file__).resolve().parents[1]
MODEL="@cf/meta/llama-3.1-8b-instruct"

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
        return "\n".join(x for x in (extract_text(v) for v in value) if x)
    return ""

def parse_json_response(value, required_keys):
    # Some Workers AI model versions return parsed JSON as an object, not a string.
    if isinstance(value, dict) and all(k in value for k in required_keys):
        return value
    raw = extract_text(value)
    if not raw:
        raise RuntimeError(f"Workers AI returned an unsupported response type: {type(value).__name__}")
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1].rsplit("```", 1)[0].strip()
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Workers AI did not return valid JSON: {exc}; response starts: {raw[:400]!r}") from exc
    if not isinstance(parsed, dict) or not all(k in parsed for k in required_keys):
        raise RuntimeError(f"Workers AI JSON is missing required keys: {required_keys}")
    return parsed

def run_model(prompt,max_tokens=8192):
    account=os.environ["CLOUDFLARE_ACCOUNT_ID"].strip(); token=os.environ["CLOUDFLARE_API_TOKEN"].strip()
    url=f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{MODEL}"
    r=requests.post(url,headers={"Authorization":f"Bearer {token}"},json={"messages":[{"role":"system","content":"You are a professional Hindi horror screenwriter. Follow requested JSON schema exactly. Output valid JSON only."},{"role":"user","content":prompt}],"max_tokens":max_tokens,"temperature":0.85},timeout=900)
    r.raise_for_status(); data=r.json()
    if not data.get("success",True): raise RuntimeError(f"Cloudflare Workers AI error: {data.get('errors')}")
    result=data.get("result") or {}
    if isinstance(result, dict):
        return result.get("response", result)
    return result

def main():
    config=json.loads((ROOT/"config.json").read_text(encoding="utf-8"))
    prompt=(ROOT/"stories"/"story_prompt.txt").read_text(encoding="utf-8")+f"\nStory target: {config.get('target_minutes',18)} minutes, approximately {config.get('target_words',2200)} Hindi words."
    story=parse_json_response(run_model(prompt), ("title", "sections"))
    if not isinstance(story.get("sections"), list) or not story["sections"]: raise RuntimeError("Model returned no story sections.")
    out=ROOT/config.get("output_dir","output"); out.mkdir(parents=True,exist_ok=True)
    (out/"story.json").write_text(json.dumps(story,ensure_ascii=False,indent=2),encoding="utf-8")
    narration="\n\n".join(s.get("narration","") for s in story["sections"] if isinstance(s,dict))
    if not narration.strip(): raise RuntimeError("Story narration is empty.")
    (out/"narration.txt").write_text(narration,encoding="utf-8")
    print(f"Story generated: {story.get('title','Untitled')}; sections={len(story['sections'])}; narration_chars={len(narration)}")

if __name__=="__main__":
    if not os.getenv("CLOUDFLARE_API_TOKEN") or not os.getenv("CLOUDFLARE_ACCOUNT_ID"): raise SystemExit("Missing Cloudflare Actions credentials.")
    main()
