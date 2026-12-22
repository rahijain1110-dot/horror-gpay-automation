"""Release gate: verify story, assets, streams, runtime and subtitle package."""
import json, pathlib, re, subprocess, sys
ROOT=pathlib.Path(__file__).resolve().parents[1]

def probe(path):
    p=subprocess.run(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(path)],capture_output=True,text=True,check=True)
    return json.loads(p.stdout)

def words(text): return len(re.findall(r"[^\\s]+",text))

def main():
    cfg=json.loads((ROOT/"config.json").read_text(encoding="utf-8")); out=ROOT/cfg.get("output_dir","output")
    errors=[]; checks={}
    required=["story.json","narration.txt","narration_full.mp3","HorrorGPay_review.mp4","subtitles.hi.srt",cfg.get("thumbnail_file","thumbnail.jpg"),"visual_plan.json","story_quality.json"]
    for name in required:
        ok=(out/name).is_file() and (out/name).stat().st_size>0
        checks[f"file:{name}"]="pass" if ok else "FAIL"
        if not ok: errors.append(f"Missing or empty required asset: {name}")
    if errors:
        print(json.dumps({"status":"failed","checks":checks,"errors":errors},ensure_ascii=False,indent=2)); raise SystemExit(1)
    story=json.loads((out/"story.json").read_text(encoding="utf-8"))
    narration=(out/"narration.txt").read_text(encoding="utf-8")
    count=words(narration); lo=int(cfg.get("min_story_words",380)); hi=int(cfg.get("max_story_words",850))
    if not lo<=count<=hi: errors.append(f"Story word count {count} outside {lo}-{hi}.")
    checks["story_word_count"]={"value":count,"status":"pass" if lo<=count<=hi else "FAIL"}
    if len(story.get("sections",[]))<4: errors.append("Fewer than four story sections.")
    plan=json.loads((out/"visual_plan.json").read_text(encoding="utf-8"))
    images=sorted((ROOT/cfg.get("visuals_dir","output/visuals")).glob("scene_*.png"))
    expected=min(len(plan.get("shots",[])),int(cfg.get("max_images_per_episode",36)))
    if len(images)<expected: errors.append(f"Only {len(images)} scene images exist; expected {expected}.")
    checks["scene_images"]={"actual":len(images),"expected":expected,"status":"pass" if len(images)>=expected else "FAIL"}
    video=out/"HorrorGPay_review.mp4"; info=probe(video); streams=info.get("streams",[])
    v=next((s for s in streams if s.get("codec_type")=="video"),None)
    a=next((s for s in streams if s.get("codec_type")=="audio"),None)
    duration=float(info.get("format",{}).get("duration",0))
    if not v: errors.append("Video stream missing.")
    elif (v.get("width"),v.get("height"))!=(1920,1080): errors.append("Video is not 1920x1080.")
    if not a: errors.append("Audio stream missing.")
    if duration<120 or duration>420: errors.append(f"Rendered duration {duration:.1f}s is outside safety bounds (120–420s); check narration pacing.")
    checks["video"]={"duration_seconds":round(duration,2),"resolution":f"{v.get('width')}x{v.get('height')}" if v else None,"audio_stream":bool(a),"status":"pass" if v and a and 120<=duration<=420 and (v.get("width"),v.get("height"))==(1920,1080) else "FAIL"}
    srt=(out/"subtitles.hi.srt").read_text(encoding="utf-8")
    if "-->" not in srt or len(re.findall(r"\\d{2}:\\d{2}:\\d{2},\\d{3} -->",srt))<5: errors.append("Hindi subtitle file is empty or has too few cues.")
    thumb=out/cfg.get("thumbnail_file","thumbnail.jpg")
    try:
        from PIL import Image
        im=Image.open(thumb); im.verify()
        im=Image.open(thumb)
        if im.size!=(1280,720): errors.append(f"Thumbnail dimensions are {im.size}, expected 1280x720.")
    except Exception as exc: errors.append(f"Thumbnail validation failed: {exc}")
    checks["subtitles"]="pass" if not errors else "see errors"
    checks["thumbnail"]="pass" if not any("Thumbnail" in e or "thumbnail" in e for e in errors) else "FAIL"
    report={"status":"passed" if not errors else "failed","checks":checks,"errors":errors,"title":story.get("title"),"story_words":count,"duration_seconds":round(duration,2)}
    (out/"quality_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2))
    if errors: raise SystemExit(1)
if __name__=="__main__": main()
