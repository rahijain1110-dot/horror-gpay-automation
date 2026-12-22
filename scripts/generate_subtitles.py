"""Create approximate time-aligned Hindi SRT captions from narration text."""
import json, pathlib, re, subprocess
ROOT=pathlib.Path(__file__).resolve().parents[1]

def media_duration(path):
    p=subprocess.run(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",str(path)],capture_output=True,text=True,check=True)
    return float(p.stdout.strip())

def stamp(seconds):
    ms=max(0,int(seconds*1000)); h,ms=divmod(ms,3600000); m,ms=divmod(ms,60000); s,ms=divmod(ms,1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

def main():
    cfg=json.loads((ROOT/"config.json").read_text(encoding="utf-8")); out=ROOT/cfg.get("output_dir","output")
    text=(out/"narration.txt").read_text(encoding="utf-8")
    audio=out/"narration_full.mp3"
    if not text.strip() or not audio.exists(): raise SystemExit("Narration text/audio missing.")
    sentences=[x.strip() for x in re.split(r"(?<=[।!?])\\s+", re.sub(r"\\s+"," ",text)) if x.strip()]
    # Keep captions readable: combine short sentences and split long ones.
    cues=[]; current=""
    for sentence in sentences:
        parts=[sentence[i:i+100].strip() for i in range(0,len(sentence),100)]
        for part in parts:
            candidate=(current+" "+part).strip()
            if len(candidate)>115 and current:
                cues.append(current); current=part
            else: current=candidate
    if current: cues.append(current)
    total=media_duration(audio)
    weights=[max(1,len(c)) for c in cues]; weight_sum=sum(weights)
    cursor=0.0; rows=[]
    for i,(cue,w) in enumerate(zip(cues,weights),1):
        end=total if i==len(cues) else cursor+total*w/weight_sum
        rows.append(f"{i}\\n{stamp(cursor)} --> {stamp(end)}\\n{cue}\\n")
        cursor=end
    (out/"subtitles.hi.srt").write_text("\\n".join(rows),encoding="utf-8")
    print(f"Created {len(rows)} Hindi subtitle cues over {total:.1f}s.")
if __name__=="__main__": main()
