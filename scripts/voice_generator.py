"""Generate resilient Hindi narration with Edge TTS and FFmpeg."""
import asyncio
import json
import pathlib
import re
import subprocess
import edge_tts

ROOT = pathlib.Path(__file__).resolve().parents[1]
RETRIES = 4
CHUNK_LIMIT = 850
FALLBACK_VOICES = ("hi-IN-SwaraNeural",)


def split_text(text, limit=CHUNK_LIMIT):
    """Split at sentence boundaries so TTS requests stay comfortably small."""
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []
    sentences = re.split(r"(?<=[।!?])\s+", text)
    chunks, current = [], ""
    for sentence in sentences:
        while len(sentence) > limit:
            if current:
                chunks.append(current)
                current = ""
            cut = sentence.rfind(" ", 0, limit)
            if cut < limit // 2:
                cut = limit
            chunks.append(sentence[:cut].strip())
            sentence = sentence[cut:].strip()
        candidate = f"{current} {sentence}".strip()
        if len(candidate) > limit and current:
            chunks.append(current)
            current = sentence
        else:
            current = candidate
    if current:
        chunks.append(current)
    return chunks


async def synthesize(text, voice, rate, pitch, path):
    last_error = None
    for attempt in range(RETRIES):
        try:
            communicate = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
            await communicate.save(str(path))
            if not path.exists() or path.stat().st_size < 1024:
                raise RuntimeError("TTS returned an empty or undersized audio file.")
            return
        except Exception as exc:
            last_error = exc
            if path.exists():
                path.unlink()
            if attempt + 1 < RETRIES:
                delay = min(8 * (2 ** attempt), 45)
                print(
                    f"TTS attempt {attempt + 1}/{RETRIES} failed for {voice}: "
                    f"{type(exc).__name__}: {exc}; retrying in {delay}s"
                )
                await asyncio.sleep(delay)
    raise RuntimeError(
        f"Edge TTS failed after {RETRIES} attempts for voice {voice}: {last_error}"
    ) from last_error


async def synthesize_chunk_with_fallback(text, primary_voice, rate, pitch, path):
    voices = (primary_voice,) + tuple(v for v in FALLBACK_VOICES if v != primary_voice)
    errors = []
    for voice in voices:
        try:
            await synthesize(text, voice, rate, pitch, path)
            return voice
        except Exception as exc:
            errors.append(f"{voice}: {exc}")
            print(f"Voice {voice} unavailable; trying fallback if configured.")
    raise RuntimeError("All configured Hindi TTS voices failed: " + " | ".join(errors))


async def main():
    config = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    out = ROOT / config.get("output_dir", "output")
    story_path = out / "story.json"
    if not story_path.exists():
        raise SystemExit("story.json not found. Run story_generator.py first.")
    story = json.loads(story_path.read_text(encoding="utf-8"))
    primary_voice = config.get("voice", "hi-IN-MadhurNeural")
    rate = config.get("voice_rate", "-10%")
    pitch = config.get("voice_pitch", "-4Hz")
    part_files = []
    used_voices = set()

    for section_index, section in enumerate(story.get("sections", []), 1):
        narration = section.get("narration", "").strip()
        if not narration:
            continue
        for chunk_index, chunk in enumerate(split_text(narration), 1):
            target = out / f"audio_{section_index:02d}_{chunk_index:03d}.mp3"
            used = await synthesize_chunk_with_fallback(
                chunk, primary_voice, rate, pitch, target
            )
            used_voices.add(used)
            part_files.append(target)
            print(
                f"Generated {target.name} ({len(chunk)} chars) using {used}"
            )
            # A short pause reduces burst requests against the speech service.
            await asyncio.sleep(1)

    if not part_files:
        raise RuntimeError("No narration text was available for speech synthesis.")

    concat_file = out / "concat.txt"
    concat_file.write_text(
        "".join(
            f"file '{p.resolve().as_posix()}'\n" for p in part_files
        ),
        encoding="utf-8",
    )
    final_audio = out / "narration_full.mp3"
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", str(concat_file), "-c:a", "libmp3lame", "-q:a", "2",
            str(final_audio),
        ],
        check=True,
    )
    if not final_audio.exists() or final_audio.stat().st_size < 1024:
        raise RuntimeError("FFmpeg did not produce a valid narration_full.mp3.")
    print(
        f"Final narration: {final_audio}; chunks={len(part_files)}; "
        f"voices={','.join(sorted(used_voices))}"
    )


if __name__ == "__main__":
    asyncio.run(main())
