# GitHub Actions workflow

The production workflow is `.github/workflows/daily-horror.yml`.
It runs on GitHub-hosted Ubuntu runners, daily at 19:00 India time, and can
also be started manually from the Actions tab. Story and storyboard generation
use Cloudflare Workers AI; image generation uses FLUX.1 Schnell. No ComfyUI
or interactive ChatGPT image step is used.

See [cloud production instructions](../docs/FLUX_IMAGE_AUTOMATION.md).
