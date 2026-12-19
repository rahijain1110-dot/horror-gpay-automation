"""Create a cinematic scene plan with Cloudflare Workers AI."""
import json, os, pathlib, requests
ROOT=pathlib.Path(__file__).resolve().parents[1]
MODEL="@cf/meta/llama-3.1-8b-instruct"
def main():
    config=json.loads((ROOT/"config.json").read_text(encoding="utf-8")); out=ROOT/config.get("output_dir","output")
    story=json.loads((out/"story.json").read_text(encoding="utf-8"))
    narration="\n\n".join(s.get("narration","") for s in story.get("sections",[])); count=int(config.get("visual_scene_count",36))
    prompt=f"""Act as a cinematic Indian supernatural horror storyboard director.
Create exactly {count} chronological, self-contained image prompts for: {story.get('title','Hindi Horror Episode')}.
FULL STORY:
{narration[:24000]}
Maintain strict continuity of recurring characters, faces, clothing, props, locations and time of day. Every prompt should be a distinct cinematic film still with photorealistic Indian settings, atmospheric practical lighting, deep shadows, realistic lens language and widescreen composition. No text, captions, logos, watermarks, collage, split screen or graphic gore.
Return valid JSON only: {{"visual_style":"...","character_bible":["..."],"shots":[{{"id":"scene_001","narration_beat":"...","prompt":"complete standalone prompt"}}]}}
"""
    account=os.environ["CLOUDFLARE_ACCOUNT_ID"]; token=os.environ["CLOUDFLARE_API_TOKEN"]
    url=f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{MODEL}"
    r=requests.post(url,headers={"Authorization":f"Bearer {token}"},json={"messages":[{"role":"system","content":"You are a storyboard artist. Return valid JSON only."},{"role":"user","content":prompt}],"max_tokens":8192,"temperature":0.65},timeout=900)
    r.raise_for_status(); data=r.json()
    if not data.get("success",True): raise RuntimeError(str(data.get("errors")))
    raw=(data.get("result") or {}).get("response","").strip()
    if raw.startswith("```"): raw=raw.split("\n",1)[1].rsplit("```",1)[0].strip()
    plan=json.loads(raw); shots=plan.get("shots",[])
    if len(shots)<count: raise RuntimeError(f"Storyboard returned {len(shots)} scenes; expected {count}.")
    plan["shots"]=shots[:count]
    (out/"visual_plan.json").write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding="utf-8")
    print(f"Prepared {len(plan['shots'])} cinematic scenes.")
if __name__=="__main__": main()
