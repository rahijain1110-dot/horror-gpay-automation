@echo off
cd /d "%~dp0"
call .venv\Scripts\activate
python scripts\story_generator.py
if errorlevel 1 exit /b 1
python scripts\voice_generator.py
if errorlevel 1 exit /b 1
python scripts\prepare_visual_plan.py
if errorlevel 1 exit /b 1
python scripts\generate_images.py
if errorlevel 1 exit /b 1
echo.
echo Story, Hindi narration and cinematic scene images are ready in output\.
echo Image generation used Cloudflare Workers AI FLUX.1 Schnell.
echo Final video assembly and review are the next production stage.
pause
