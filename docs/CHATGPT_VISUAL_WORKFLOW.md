# ChatGPT-assisted cinematic visuals

ComfyUI is not part of this project. The local pipeline prepares the storyboard;
image creation is done interactively in ChatGPT.

## Daily workflow
1. Run `run_daily.bat` to generate the story, Hindi narration and visual plan.
2. Open `output/chatgpt_image_prompts.md` in ChatGPT.
3. Generate one image per scene, using the global style and character continuity
   bible. Keep images widescreen (16:9) and avoid collages.
4. Save images in `output/visuals/` using the matching names:
   `scene_001.png`, `scene_002.png`, etc.
5. Review the story, audio and all images before proceeding to video assembly.

## Important limitation
ChatGPT image generation in this conversation is not an API endpoint that this
Python script or GitHub Actions can invoke using a ChatGPT subscription. This
workflow deliberately does not pretend to automate that step. Fully unattended
image generation would require a separately configured image-generation API,
credentials and potentially separate usage charges.

The repository stores code and prompts, not generated media. Keep large images
and finished videos out of Git unless you deliberately choose otherwise.
