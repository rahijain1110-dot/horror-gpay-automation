@echo off
cd /d "%~dp0"
call .venv\Scripts\activate
python scripts\story_generator.py
if errorlevel 1 exit /b 1
python scripts\voice_generator.py
if errorlevel 1 exit /b 1
echo Draft story and narration generated in output\. Review before publishing.
pause
