# Horror GPay Automation

Local-first Hindi horror episode production starter with ChatGPT-assisted cinematic visuals.

## Pipeline
1. Generate an original Hindi horror story with a local Ollama model.
2. Generate Hindi narration audio using Edge TTS.
3. Ask Ollama to prepare a chronological visual plan and scene-specific image prompts.
4. Generate the cinematic scene images interactively in ChatGPT and save them under `output/visuals/`.
5. Review the story, narration and visuals before video assembly and publishing.

**ComfyUI is not required or used.** ChatGPT image generation is an interactive ChatGPT capability; it is not directly callable from this Python project or a GitHub Actions runner using a ChatGPT subscription. Full unattended image generation would require a separately configured image-generation API and its own billing/credentials. This project does not configure one.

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

## ChatGPT visual workflow
After running the pipeline, open `output/chatgpt_image_prompts.md` in ChatGPT. Generate the scenes using the supplied visual style and character continuity notes, then save the resulting images as `output/visuals/scene_001.png`, `scene_002.png`, and so on. The visual plan and prompts are generated locally; the image generation itself happens interactively in ChatGPT.

## Scheduling
Use Windows Task Scheduler locally for daily generation. GitHub-hosted runners cannot reach Ollama at `localhost` on your PC. Do not publish automatically; review each episode first.
