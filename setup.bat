@echo off
python -m venv .venv
call .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
if not exist config.json copy config.example.json config.json
echo Setup complete. Install Ollama and FFmpeg separately, then edit config.json.
pause
