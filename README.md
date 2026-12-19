# Horror GPay Automation

Local-first Hindi horror episode production starter.

## Pipeline
1. Generate an original Hindi story with a local Ollama model.
2. Convert the narration to Hindi speech using Edge TTS.
3. Join narration sections into one MP3.
4. Review the script and audio before creating/publishing the video.

This starter does not upload videos to YouTube. Publishing remains a manual, approval-gated step.

## Requirements
- Windows 10/11
- Python 3.10+
- Ollama installed and running locally
- FFmpeg installed and available on PATH

## Setup
1. Run `setup.bat`.
2. Copy `config.example.json` to `config.json` and adjust the model if needed.
3. Pull your chosen model in Ollama (default: `llama3.1:8b`).
4. Run `run_daily.bat`.

Generated files are written under `output/`. Keep `config.json` and generated media out of Git.

## Voice
Default voice: `hi-IN-MadhurNeural`. Other options include `hi-IN-KunalNeural` and `hi-IN-RehaanNeural`. Edge TTS uses Microsoft's online speech service through a community Python package; it is not offline and availability/terms may change.

## Scheduling
Use Windows Task Scheduler locally for daily generation. GitHub-hosted runners cannot reach Ollama at `localhost` on your PC. Do not publish automatically; review each episode first.

## Full video integration
This repository currently covers story and narration audio. To integrate cinematic image/video generation, add the existing Horror GPay Python/ComfyUI project and its workflow export.