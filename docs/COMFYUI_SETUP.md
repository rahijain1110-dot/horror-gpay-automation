# Cinematic visuals with local ComfyUI

This stage runs on your Windows PC, alongside local Ollama. GitHub stores the code and workflow template; GitHub-hosted runners cannot access ComfyUI running on your PC. No Creative Claw or paid generation service is used.

## What it does
1. Reads the generated Hindi story.
2. Asks Ollama to create a chronological storyboard with 36 self-contained cinematic image prompts.
3. Maintains a character/visual continuity bible in `output/shotlist.json`.
4. Sends each shot prompt to the ComfyUI local API.
5. Saves generated stills in `output/visuals/` and writes `output/visual_manifest.json`.

The intended look is photorealistic cinematic Indian supernatural horror, widescreen 16:9. Image size and checkpoint are controlled by your ComfyUI workflow.

## One-time ComfyUI setup
1. Start ComfyUI on your PC and confirm its UI opens at `http://127.0.0.1:8188`.
2. Load the checkpoint/model you want to use for cinematic photorealistic images.
3. Build or load a text-to-image workflow that produces one image.
4. In ComfyUI, enable the API workflow export option (Save/API format, not the normal UI workflow JSON) and save the exported JSON as `workflows/comfyui_api.json` in this repository.
5. Identify the node ID containing the positive prompt, optional negative prompt, and optional seed. Add those IDs to `config.json` as shown below.

Example configuration:
```json
"comfyui": {
  "url": "http://127.0.0.1:8188",
  "workflow_file": "workflows/comfyui_api.json",
  "timeout_seconds": 900,
  "workflow_node_ids": {
    "positive_prompt_node": "6",
    "positive_prompt_input": "text",
    "negative_prompt_node": "7",
    "negative_prompt_input": "text",
    "seed_node": "3",
    "seed_input": "seed"
  }
}
```
The node IDs above are examples only; use the IDs from your own exported workflow. If the workflow has no negative prompt or seed node, remove those optional entries.

## Run
```bat
python scripts\cinematic_visuals.py
```
Run story generation first. The script creates the shot list and then generates images sequentially. Existing scene images are reused unless `regenerate_visuals` is true.

## Notes
- Keep the actual model checkpoint and generated images local; do not commit them to Git.
- ComfyUI must be running while generation is in progress.
- The first run may take significant time depending on GPU, model, resolution and scene count.
- This produces cinematic still frames. Motion, parallax, transitions, sound design and final MP4 assembly are a separate video-rendering stage.
