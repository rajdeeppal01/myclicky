"""Main application: arg parsing, pipeline, hotkey loop."""
from __future__ import annotations
import argparse
import logging
import signal
import sys
import time
import threading
from pathlib import Path

import yaml
from dotenv import load_dotenv

log = logging.getLogger(__name__)


def _load_config(path: Path) -> dict:
    with open(path) as f:
        return yaml.safe_load(f)


def _build_providers(chain: list[dict]) -> list:
    from clicky.providers import PROVIDERS
    import os
    providers = []
    for entry in chain:
        ptype = entry.get("type", "")
        cls = PROVIDERS.get(ptype)
        if cls is None:
            log.warning("Unknown provider type '%s', skipping", ptype)
            continue
        name = entry["name"]
        vision = entry.get("vision", False)
        try:
            if ptype == "gemini":
                if not os.environ.get("GEMINI_API_KEY", "").strip():
                    log.warning("%s: GEMINI_API_KEY not set, skipping", name)
                    continue
                p = cls(name=name, model=entry["model"], vision=vision)
            elif ptype == "ollama":
                p = cls(name=name, model=entry["model"],
                        host=entry.get("host", "http://localhost:11434"), vision=vision)
            else:
                continue
            providers.append(p)
        except Exception as e:
            log.warning("Failed to init provider %s: %s", name, e)
    return providers


def _check_providers(providers: list) -> None:
    print("\nProvider health check:")
    for p in providers:
        status = "OK" if p.healthy() else "UNREACHABLE"
        print(f"  [{status:12s}] {p.name} ({'vision=yes' if p.vision else 'vision=no'})")
    print()


class Clicky:
    def __init__(self, cfg: dict):
        from clicky.router import Router
        from clicky.capture import grab_primary, active_window_title
        from clicky.audio import Recorder, STT, TTS
        from clicky.plugins import load, get_registry

        providers = _build_providers(cfg.get("chain", []))
        if not providers:
            raise RuntimeError("No providers available.")

        self._router = Router(
            providers,
            cooldown=float(cfg.get("cooldown_seconds", 60)),
            rate_limit_cooldown=float(cfg.get("rate_limit_cooldown_seconds", 900)),
        )
        self._grab = grab_primary
        self._window_title = active_window_title
        self._recorder = Recorder()
        self._stt = STT(model_size=cfg.get("stt_model", "small"))
        self._tts = TTS()
        self._history: list[tuple[str, str]] = []
        self._history_turns = int(cfg.get("history_turns", 6))
        load()
        self._registry = get_registry()
        self._overlay = None

    def set_overlay(self, overlay) -> None:
        self._overlay = overlay

    def _emit_caption(self, text):
        if self._overlay and hasattr(self._overlay, "caption_requested"):
            self._overlay.caption_requested.emit(text)

    def _emit_point(self, fx, fy, label, caption):
        if self._overlay and hasattr(self._overlay, "point_requested"):
            self._overlay.point_requested.emit(fx, fy, label, caption)

    def _emit_clear(self):
        if self._overlay and hasattr(self._overlay, "clear_requested"):
            self._overlay.clear_requested.emit()

    def handle(self, audio_array) -> None:
        from clicky.models import Request
        text = self._stt.transcribe(audio_array)
        if not text:
            self._emit_clear()
            return
        log.info("Heard: %s", text)
        plugin_reply = self._registry.handle_command(text)
        if plugin_reply is not None:
            self._emit_caption(plugin_reply)
            self._tts.speak(plugin_reply)
            return
        self._emit_caption("Thinking…")
        self._emit_clear()
        time.sleep(0.15)
        image = self._grab()
        window = self._window_title()
        max_hist = self._history_turns * 2
        req = Request(text=text, image_png=image, window_title=window,
                      history=self._history[-max_hist:])
        try:
            reply = self._router.ask(req)
        except RuntimeError:
            msg = "Sorry, all my models failed."
            self._emit_caption(msg)
            self._tts.speak(msg)
            return
        self._history.append(("user", text))
        self._history.append(("assistant", reply.say))
        self._history = self._history[-max_hist:]
        if reply.point:
            self._emit_point(reply.point[0], reply.point[1], reply.label, reply.say)
        else:
            self._emit_caption(reply.say)
        self._tts.speak(reply.say)


def main():
    load_dotenv()
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)-8s %(name)s — %(message)s",
                        datefmt="%H:%M:%S")
    parser = argparse.ArgumentParser(prog="clicky")
    parser.add_argument("--config", default=None)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    config_path = Path(args.config) if args.config else Path(__file__).parent.parent / "config.yaml"
    if not config_path.exists():
        print(f"Config not found: {config_path}", file=sys.stderr)
        sys.exit(1)
    cfg = _load_config(config_path)

    if args.check:
        providers = _build_providers(cfg.get("chain", []))
        _check_providers(providers)
        sys.exit(0)

    signal.signal(signal.SIGINT, signal.SIG_DFL)
    try:
        from PyQt6.QtWidgets import QApplication
        from PyQt6.QtCore import QTimer
        from clicky.overlay import Overlay
        import keyboard as kb

        app = QApplication(sys.argv)
        app.setQuitOnLastWindowClosed(False)
        clicky = Clicky(cfg)
        overlay = Overlay(overlay_seconds=float(cfg.get("overlay_seconds", 6)))
        clicky.set_overlay(overlay)

        hotkey = cfg.get("hotkey", "ctrl+alt+space")
        recorder = clicky._recorder
        _recording = threading.Event()
        _worker_lock = threading.Lock()

        def _on_press():
            if not _recording.is_set():
                _recording.set()
                recorder.start()

        def _on_release():
            if _recording.is_set():
                _recording.clear()
                audio = recorder.stop()
                if _worker_lock.acquire(blocking=False):
                    def _work():
                        try:
                            clicky.handle(audio)
                        finally:
                            _worker_lock.release()
                    threading.Thread(target=_work, daemon=True).start()

        _prev_held = False
        def _hotkey_poll():
            nonlocal _prev_held
            held = kb.is_pressed(hotkey)
            if held and not _prev_held:
                _on_press()
            elif not held and _prev_held:
                _on_release()
            _prev_held = held

        poll = QTimer()
        poll.setInterval(30)
        poll.timeout.connect(_hotkey_poll)
        poll.start()

        log.info("Clicky ready. Hold %s to talk.", hotkey)
        sys.exit(app.exec())
    except ImportError as e:
        print(f"Missing dependency: {e}\nRun: pip install -r requirements.txt", file=sys.stderr)
        sys.exit(1)
