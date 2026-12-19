"""Generate an original Hindi horror story using Cloudflare Workers AI."""
import json, os, pathlib, requests
ROOT=pathlib.Path(__file__).resolve().parents[1]
MODEL="@cf/meta/llama-3.1-8b-instruct"
def run_model(prompt,max_tokens=8192):
    account=os.environ["CLOUDFLARE_ACCOUNT_ID"].strip(); token=os.environ["CLOUDFLARE_API_TOKEN"].strip()
    url=f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{MODEL}"
    r=requests.post(url,headers={"Authorization":f"Bearer {token}"},json={"messages":[{"role":"system","content":"You are a professional Hindi horror screenwriter. Follow requested JSON schema exactly. Output valid JSON only."},{"role":"user","content":prompt}],"max_tokens":max_tokens,"temperature":0.85},timeout=900)
    r.raise_for_status(); data=r.json()
    if not data.get("success",True): raise RuntimeError(str(data.get("errors")))
    content=(data.get("result") or {}).get("response") or ""
    if not content: raise RuntimeError(f"Unexpected text response: {data}")
    content=content.strip()
    if content.startswith("```"): content=content.split("\n",1)[1].rsplit("```",1)[0].strip()
    return content
def main():
    config=json.loads((ROOT/"config.json").read_text(encoding="utf-8"))
    prompt=(ROOT/"stories"/"story_prompt.txt").read_text(encoding="utf-8")+f"\nStory target: {config.get('target_minutes',18)} minutes, approximately {config.get('target_words',2200)} Hindi words."
    story=json.loads(run_model(prompt))
    if not story.get("sections"): raise RuntimeError("Model returned no story sections.")
    out=ROOT/config.get("output_dir","output"); out.mkdir(parents=True,exist_ok=True)
    (out/"story.json").write_text(json.dumps(story,ensure_ascii=False,indent=2),encoding="utf-8")
    narration="\n\n".join(s.get("narration","") for s in story["sections"])
    if not narration.strip(): raise RuntimeError("Story narration is empty.")
    (out/"narration.txt").write_text(narration,encoding="utf-8")
    print(f"Story generated: {story.get('title','Untitled')}")
if __name__=="__main__":
    if not os.getenv("CLOUDFLARE_API_TOKEN") or not os.getenv("CLOUDFLARE_ACCOUNT_ID"): raise SystemExit("Missing Cloudflare Actions credentials.")
    main()
