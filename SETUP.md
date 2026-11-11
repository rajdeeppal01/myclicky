# Clicky — Windows Setup Guide

## 1. Install Python 3.10+
Download from [python.org](https://python.org). Tick **Add Python to PATH**.

## 2. Create a virtual environment
```
python -m venv .venv
.venv\Scripts\activate
```

## 3. Install dependencies
```
pip install -r requirements.txt
```

## 4. Set your Gemini API key
```
copy .env.example .env
```
Edit `.env`:
```
GEMINI_API_KEY=your_key_here
```
Get a free key at [AI Studio](https://aistudio.google.com/app/apikey).

## 5. (Optional) Ollama via Docker
Ollama must be published on port 11434:
```
docker ps
docker exec <container> ollama list
```

## 6. Health check
```
python -m clicky --check
```

## 7. Run
> Run terminal as **Administrator** if the hotkey doesn't respond.
```
python -m clicky
```
Hold **Ctrl+Alt+Space**, speak, release.

## 8. Tests
```
pytest tests/ -v
```
