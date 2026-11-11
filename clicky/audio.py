"""Audio: recording, STT, TTS."""
from __future__ import annotations
import threading
import logging
import numpy as np

log = logging.getLogger(__name__)

try:
    import sounddevice as sd
    _SD_OK = True
except ImportError:
    _SD_OK = False

try:
    from faster_whisper import WhisperModel
    _WHISPER_OK = True
except ImportError:
    _WHISPER_OK = False

try:
    import pyttsx3
    _PYTTSX_OK = True
except ImportError:
    _PYTTSX_OK = False


class Recorder:
    RATE = 16_000

    def __init__(self):
        self._frames: list = []
        self._stream = None

    def start(self):
        if not _SD_OK:
            return
        self._frames = []
        self._stream = sd.InputStream(samplerate=self.RATE, channels=1, dtype="float32", callback=self._cb)
        self._stream.start()

    def _cb(self, indata, frames, time_info, status):
        self._frames.append(indata.copy())

    def stop(self) -> np.ndarray:
        if self._stream:
            self._stream.stop()
            self._stream.close()
            self._stream = None
        if self._frames:
            return np.concatenate(self._frames, axis=0).squeeze()
        return np.zeros(0, dtype="float32")


class STT:
    def __init__(self, model_size: str = "small"):
        self._model = None
        self._size = model_size

    def _load(self):
        if self._model is None and _WHISPER_OK:
            log.info("Loading Whisper '%s'…", self._size)
            self._model = WhisperModel(self._size, device="cpu", compute_type="int8")

    def transcribe(self, audio: np.ndarray) -> str:
        if audio is None or len(audio) < Recorder.RATE * 0.5:
            return ""
        self._load()
        if self._model is None:
            return ""
        segments, _ = self._model.transcribe(audio, beam_size=1, vad_filter=True, language=None)
        return " ".join(s.text for s in segments).strip()


class TTS:
    def __init__(self):
        self._lock = threading.Lock()
        self._engine = None

    def _get_engine(self):
        if self._engine is None and _PYTTSX_OK:
            self._engine = pyttsx3.init()
        return self._engine

    def speak(self, text: str):
        def _run():
            with self._lock:
                engine = self._get_engine()
                if engine:
                    engine.say(text)
                    engine.runAndWait()
        threading.Thread(target=_run, daemon=True).start()
