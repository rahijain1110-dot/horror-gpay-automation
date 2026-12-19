@echo off
cd /d "%~dp0"
call .venv\Scripts\activate
python scripts\story_generator.py
if errorlevel 1 exit /b 1
python scripts\voice_generator.py
if errorlevel 1 exit /b 1
python scripts\prepare_visual_plan.py
if errorlevel 1 exit /b 1
echo.
echo Story, narration and ChatGPT visual prompts are ready in output\.
echo Generate the scene images interactively in ChatGPT, then save them in output\visuals\.
echo ChatGPT image generation is not callable automatically from this local Python script.
echo Review all assets before video assembly or publishing.
pause
