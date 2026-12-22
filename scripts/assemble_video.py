"""Assemble 16:9 episode with a restrained low horror drone under narration."""
import json, pathlib, subprocess
ROOT=pathlib.Path(__file__).resolve().parents[1]
def run(args): subprocess.run(args,check=True)
def duration(path):
    p=subprocess.run(["ffprobe","-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",str(path)],capture_output=True,text=True,check=True)
    return float(p.stdout.strip())
def main():
    cfg=json.loads((ROOT/"config.json").read_text(encoding="utf-8")); out=ROOT/cfg.get("output_dir","output"); visuals=ROOT/cfg.get("visuals_dir","output/visuals")
    audio=out/"narration_full.mp3"; srt=out/"subtitles.hi.srt"
    if not audio.exists() or not srt.exists(): raise SystemExit("Narration or Hindi subtitles missing.")
    images=sorted(visuals.glob("scene_*.png"))
    if not images: raise SystemExit("No scene images found.")
    total=duration(audio); per=total/len(images); work=out/"normalized_frames"; work.mkdir(parents=True,exist_ok=True)
    for i,img in enumerate(images):
        run(["ffmpeg","-y","-v","error","-i",str(img),"-vf","scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,setsar=1","-q:v","3",str(work/f"frame_{i:03d}.jpg")])
    listing=work/"frames.txt"; lines=[]
    for i in range(len(images)): lines += [f"file '{(work/f'frame_{i:03d}.jpg').resolve().as_posix()}'",f"duration {per:.6f}"]
    lines.append(f"file '{(work/f'frame_{len(images)-1:03d}.jpg').resolve().as_posix()}'")
    listing.write_text("\n".join(lines)+"\n",encoding="utf-8")
    silent=out/"visual_track.mp4"
    run(["ffmpeg","-y","-v","error","-f","concat","-safe","0","-i",str(listing),"-vf","fps=25,format=yuv420p","-an","-c:v","libx264","-preset","medium","-crf","20","-movflags","+faststart",str(silent)])
    final=out/"HorrorGPay_review.mp4"
    run(["ffmpeg","-y","-v","error","-i",str(silent),"-i",str(audio),"-f","lavfi","-i",f"sine=frequency=62:sample_rate=44100:duration={total:.3f}","-filter_complex","[2:a]volume=0.018[amb];[1:a][amb]amix=inputs=2:duration=first:dropout_transition=2,alimiter=limit=0.95[a]","-map","0:v:0","-map","[a]","-vf",f"subtitles={srt}:force_style='FontName=Noto Sans Devanagari,FontSize=24,Outline=2,Shadow=1,MarginV=42'","-c:v","libx264","-preset","medium","-crf","20","-c:a","aac","-b:a","192k","-shortest","-movflags","+faststart",str(final)])
    print(f"Review MP4 ready: {final} ({duration(final)/60:.1f} min)")
if __name__=="__main__": main()
