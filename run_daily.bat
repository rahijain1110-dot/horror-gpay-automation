@echo off
cd /d "%~dp0"
call .venv\Scripts\activate
python scripts\story_generator.py
if errorlevel 1 exit /b 1
python scripts\voice_generator.py
if errorlevel 1 exit /b 1
if exist workflows\comfyui_api.json (
  python scripts\cinematic_visuals.py
  if errorlevel 1 exit /b 1
) else (
  echo ComfyUI API workflow not installed yet. See docs\COMFYUI_SETUP.md
)
echo Draft assets are in output\. Review before publishing.
pause
