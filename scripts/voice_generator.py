import asyncio
import json
import pathlib
import subprocess
import edge_tts

ROOT = pathlib.Path(__file__).resolve().parents[1]

async def synthesize(text, voice, rate, pitch, path):
    communicate = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
    await communicate.save(str(path))

async def main():
    config = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    out = ROOT / config.get("output_dir", "output")
    story_path = out / "story.json"
    if not story_path.exists():
        raise SystemExit("story.json not found. Run story_generator.py first.")
    story = json.loads(story_path.read_text(encoding="utf-8"))
    voice = config.get("voice", "hi-IN-MadhurNeural")
    rate = config.get("voice_rate", "-10%")
    pitch = config.get("voice_pitch", "-4Hz")
    parts = []
    for i, section in enumerate(story["sections"], 1):
        target = out / f"part_{i:02d}.mp3"
        await synthesize(section["narration"], voice, rate, pitch, target)
        parts.append(target)
        print(f"Generated {target.name}")
    concat_file = out / "concat.txt"
    concat_file.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in parts), encoding="utf-8")
    final_audio = out / "narration_full.mp3"
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file), "-c:a", "libmp3lame", "-q:a", "2", str(final_audio)], check=True)
    print(f"Final narration: {final_audio}")

if __name__ == "__main__":
    asyncio.run(main())
