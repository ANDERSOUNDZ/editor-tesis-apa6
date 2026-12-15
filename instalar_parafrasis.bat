@echo off
cd /d "%~dp0"
echo Se descargaran fastembed y un modelo de unos 220 MB desde PyPI y Hugging Face.
pause
python -m pip install "fastembed>=0.7" && python parafrasis.py
pause
