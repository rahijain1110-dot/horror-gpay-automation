# Automated FLUX.1 Schnell image generation

Horror GPay uses Cloudflare Workers AI's FLUX.1 Schnell endpoint to create
one image per storyboard shot. No ComfyUI or interactive ChatGPT image step
is required.

## One-time credentials

1. In Cloudflare Dashboard, open AI > Workers AI > Use REST API.
2. Create a dedicated Workers AI API token. The official template grants the
   required Workers AI permissions. For a custom token, follow Cloudflare's
   current Workers AI REST API permission requirements.
3. Copy the Account ID shown on the REST API page.
4. On the production computer, copy `.env.example` to `.env` and set:
   - `CLOUDFLARE_ACCOUNT_ID`
   - `CLOUDFLARE_API_TOKEN`

Never commit `.env`, put the token in `config.json`, or print it in logs.
The repository's `.gitignore` should keep `.env` out of Git.

## Run

After Ollama is running and the Python environment is installed:

```bat
run_daily.bat
```

The pipeline generates the story, narration, storyboard, then images in
`output/visuals/scene_001.png`, etc. The script skips completed image files,
retries temporary failures, and writes `generation_manifest.json` so an
interrupted batch can be resumed.

## Model and limits

Model: `@cf/black-forest-labs/flux-1-schnell`

The script uses the model's default image dimensions and four inference steps.
It does not assume that unsupported width/height/seed parameters are accepted.
The prompts request landscape film composition; downstream video assembly
should crop/resize consistently to the target aspect ratio.

Cloudflare free allocations, model availability, rate limits and pricing can
change. Check the Cloudflare dashboard before relying on a daily 36-image run.
The script handles rate limits and transient errors but cannot guarantee that
the free allocation will cover every episode.

## Current scope

This automates storyboard image generation on the machine running the local
Ollama pipeline. The local PC must be on and connected to the internet.
The final MP4 assembly and approval/publishing steps are separate pipeline
stages; image generation completing does not itself mean a video is finished.
