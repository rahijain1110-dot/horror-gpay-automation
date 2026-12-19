# Cloud-hosted Horror GPay production

The daily GitHub Actions workflow runs entirely on GitHub-hosted Ubuntu runners.
It does not require a local PC, local Ollama or ComfyUI.

## Required repository credentials

Open Settings > Secrets and variables > Actions:
- Add `CLOUDFLARE_ACCOUNT_ID` as a repository **variable**.
- Add `CLOUDFLARE_API_TOKEN` as a repository **secret**.

Use a Cloudflare API token with Workers AI permissions. Never commit the token
or paste it into workflow files, issues or logs.

## Run the workflow

Open the repository's Actions tab, select **Horror GPay Daily Production**,
then choose **Run workflow**. It also runs every day at 19:00 India time.

## Stages

1. Generate the Hindi horror story using Cloudflare Workers AI
   (`@cf/meta/llama-3.1-8b-instruct`).
2. Generate Hindi narration using Edge TTS.
3. Generate a 36-shot cinematic storyboard using Cloudflare Workers AI.
4. Generate images with FLUX.1 Schnell
   (`@cf/black-forest-labs/flux-1-schnell`).
5. Assemble a 1080p MP4 with FFmpeg.
6. Upload the review MP4 and production assets as a GitHub Actions artifact.

## Output and approval

Download the artifact named `horror-gpay-review-<run number>` from the
completed workflow run. Review the MP4 before uploading it to YouTube.
Publishing is deliberately not automated.

## Usage caveat

Cloudflare Workers AI free allocations, model availability and rate limits can
change. A 36-image run may exceed the current free allocation. Edge TTS is an
online service and may also be subject to service limits.
