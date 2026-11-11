# Clicky — Windows Desktop AI Buddy

Hold **Ctrl+Alt+Space**, speak, release. Clicky transcribes your speech, screenshots your screen, asks an LLM, speaks the answer, and points an animated ring at any UI element it names.

## Features
- Hold-to-talk global hotkey (configurable)
- Gemini 2.5 Flash → Flash-Lite → local Ollama failover chain
- 60s / 15-min cooldowns on errors / rate limits
- Screenshot + voice context sent to vision-capable providers
- Animated red ring pointer on a click-through overlay
- Caption bar at the bottom of the screen
- Local plugin commands skip the LLM entirely
- Hindi/Hinglish speech via faster-whisper auto-detect
- Easy to extend: new provider = one subclass; new command = one decorator

## Caveats
- `keyboard` lib may need an **admin terminal** for global hotkeys on Windows
- Ollama in Docker must publish `-p 11434:11434`
- Text-only Ollama models cannot point; set `vision: true` only for VL models
- Free Gemini tier has rate limits; screenshots are sent to Google
- Verify current model names in [AI Studio](https://aistudio.google.com) before use

## Quick start
See [SETUP.md](SETUP.md).
