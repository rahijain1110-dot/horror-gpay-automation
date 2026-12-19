# Horror GPay Automation

Local-first Hindi horror episode production with automated Cloudflare FLUX.1
Schnell cinematic image generation.

## Pipeline
1. Generate an original Hindi horror story with local Ollama.
2. Generate Hindi narration audio using Edge TTS.
3. Ask Ollama to prepare a chronological visual plan and scene-specific prompts.
4. Automatically generate scene images through Cloudflare Workers AI FLUX.1 Schnell.
5. Save images and a resumable manifest under `output/visuals/`.
6. Review production assets. Final MP4 assembly and approval-gated publishing
   remain separate steps.

**ComfyUI is not required or used.** Image generation no longer requires an
interactive ChatGPT step. It uses a separate Cloudflare Workers AI API account
and is subject to the account's current usage limits and pricing.

## Requirements
- Windows 10/11
- Python 3.10+
- Ollama installed and running locally
- FFmpeg installed and available on PATH
- Cloudflare Workers AI account and API token

## Setup
1. Run `setup.bat`.
2. Copy `config.example.json` to `config.json`.
3. Copy `.env.example` to `.env` and set your Cloudflare Account ID and
   Workers AI API token. Never commit `.env`.
4. Pull your chosen model in Ollama (default: `llama3.1:8b`).
5. Run `run_daily.bat`.

## Automated image generation
The model is `@cf/black-forest-labs/flux-1-schnell`. Images are written to
`output/visuals/scene_001.png`, etc. Existing completed images are skipped,
temporary API failures are retried, and a manifest is updated after each
successful image so an interrupted batch can resume.

See [docs/FLUX_IMAGE_AUTOMATION.md](docs/FLUX_IMAGE_AUTOMATION.md).

## Voice
Default voice: `hi-IN-MadhurNeural`. Other options include
`hi-IN-KunalNeural` and `hi-IN-RehaanNeural`. Edge TTS uses Microsoft's
online speech service through a community Python package; it is not offline.

## Important limitations
The local computer must be running for the local Ollama pipeline. Cloudflare
free allocations and rate limits can change; check the dashboard before
depending on a daily 36-image run. This repository does not yet claim that a
complete MP4 is produced: video assembly and review are separate stages.
YouTube publishing remains manual and approval-gated.
