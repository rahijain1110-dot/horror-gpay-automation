# Horror GPay Automation

Cloud-hosted daily Hindi horror episode production using GitHub Actions,
Cloudflare Workers AI and FLUX.1 Schnell.

## Automated pipeline
1. Cloudflare Workers AI generates an original Hindi horror story.
2. Edge TTS creates Hindi male narration.
3. Cloudflare Workers AI prepares a 36-scene cinematic storyboard.
4. Cloudflare Workers AI FLUX.1 Schnell generates the scene images.
5. FFmpeg assembles images and narration into a 1080p review MP4.
6. GitHub Actions uploads the MP4 and custom JPEG thumbnail to the configured
   Horror GPay YouTube channel, then schedules publication for 9:00 PM India time.
7. GitHub Actions also uploads the MP4, thumbnail, story, narration, storyboard,
   visual assets and YouTube publish receipt as a downloadable artifact for seven days.

## One-time GitHub configuration
In Settings > Secrets and variables > Actions, add:
- Repository variable `CLOUDFLARE_ACCOUNT_ID`
- Repository secret `CLOUDFLARE_API_TOKEN`
- Repository secrets `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, and `YOUTUBE_REFRESH_TOKEN`

Never commit or print the API token.

## Run
Open Actions > Horror GPay Daily Production > Run workflow.
The workflow is also scheduled daily at 19:00 India time (13:30 UTC).

## Review
Open the completed workflow run and download the artifact named
`horror-gpay-review-<run number>`. The workflow uploads each generated episode and its JPEG thumbnail to the
verified Horror GPay channel. Videos remain private until their scheduled
9:00 PM IST publication time. If production finishes after the 9:00 PM slot,
the uploader schedules the next day's slot.

## Notes and limits
- Uses Cloudflare Workers AI text model `@cf/meta/llama-3.1-8b-instruct`
  and image model `@cf/black-forest-labs/flux-1-schnell`.
- Cloudflare usage, availability and free allowances can change. A 36-image
  episode may exceed free limits depending on current account allocation.
- Edge TTS is an online service and may be subject to availability or limits.
- GitHub-hosted runners remove the need for a local PC or local Ollama.
- Video uses generated stills with narration and simple cuts; advanced motion,
  sound design and animated transitions are not included yet.
