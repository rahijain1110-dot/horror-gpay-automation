# Generation workflow and handoff

## Exact current blocker
This automation run can commit text assets through GitHub, but native image-generation output is not exposed as a binary file in this run for transfer to GitHub's repository upload API. Therefore no image file is claimed as generated. The blocker is binary handoff from native image generation to GitHub storage, not missing visual prompts.

## Next pass
1. Generate and approve six character turnarounds using the character reference bible.
2. Generate eight location references.
3. Generate three key frames per episode and one thumbnail per episode, reusing approved references.
4. Save scene PNGs under each episode folder and JPEG thumbnails as thumbnails/ep-NN.jpg; update manifest counts.
5. Existing repository already has a Cloudflare FLUX.1 Schnell episode image pipeline. Adapt these prompts to its visual_plan.json schema when quota and credentials are available. Never expose or commit credentials.
6. Do not change Actions workflows, upload scripts, secrets or schedules.

Reference order: character sheets → location sheets → episode scenes → thumbnails. Use approved references to prevent face and architecture drift.