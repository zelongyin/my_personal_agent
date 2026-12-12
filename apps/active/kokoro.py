"""The owl's Kokoro voice (owner, 2026-12-11; wiki/notes/owl-voices.md): Kokoro-82M, an open speech model, run on this
server in its own small process (systemd pa-voice, 127.0.0.1:8095 only, memory capped) so it never weighs on the API.

    python -m apps.active.kokoro        # the service: POST /speak {text, voice, speed} -> audio/mpeg

The API's POST /api/active/speak (routes.py) asks it for one sentence at a time and the phone plays them in turn. Each
clip is kept in data/kokoro/cache/ by a hash of voice, speed and text, so a sentence said once replays at once. No
network and no cost: the model and its voices are files in data/kokoro/ (the kokoro-onnx project's v1.0 release, the
int8 model). Measured here: about 0.9x real time on two cores, 430 MB while speaking."""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from core.config import ROOT

DIR = ROOT / "data" / "kokoro"
CACHE = DIR / "cache"
MODEL, VOICE_FILE = DIR / "kokoro-v1.0.int8.onnx", DIR / "voices-v1.0.bin"
PORT = 8095
MAX_CHARS = 600  # one sentence or two; the phone sends long text in pieces
# the voices offered, best first (Kokoro's own grades), named as Settings shows them
VOICES = {"af_heart": "Heart", "af_bella": "Bella", "af_nicole": "Nicole", "af_sky": "Sky", "af_aoede": "Aoede",
          "am_michael": "Michael", "am_fenrir": "Fenrir", "am_puck": "Puck", "bf_emma": "Emma (British)",
          "bf_isabella": "Isabella (British)", "bm_george": "George (British)", "bm_fable": "Fable (British)"}


def key(text: str, voice: str, speed: float) -> str:
    return hashlib.sha1(f"{voice}|{speed:.2f}|{text}".encode()).hexdigest()


def cached(text: str, voice: str, speed: float) -> Path:
    return CACHE / f"{key(text, voice, speed)}.mp3"


def check(body: dict) -> tuple[str, str, float]:
    """(text, voice, speed) from a request, cleaned; ValueError for anything else."""
    text = re.sub(r"\s+", " ", str(body.get("text") or "")).strip()[:MAX_CHARS]
    voice = str(body.get("voice") or "af_heart")
    try:
        speed = min(1.4, max(0.7, float(body.get("speed") or 1.0)))
    except (TypeError, ValueError):
        speed = 1.0
    if not text:
        raise ValueError("nothing to say")
    if voice not in VOICES:
        raise ValueError("not one of the house's Kokoro voices")
    return text, voice, round(speed, 2)


def mp3(samples, rate: int) -> bytes:
    """Float samples to a small MP3 (iPhones play it everywhere), through ffmpeg."""
    import numpy as np

    pcm = np.asarray(samples, dtype=np.float32).tobytes()
    done = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "f32le", "-ar", str(rate), "-ac", "1", "-i", "-",
                           "-b:a", "64k", "-f", "mp3", "-"], input=pcm, capture_output=True, timeout=60, check=True)
    return done.stdout


class Voice:
    def __init__(self):
        from kokoro_onnx import Kokoro

        self.k = Kokoro(str(MODEL), str(VOICE_FILE))
        self.lock = threading.Lock()  # one sentence at a time: two cores, and memory stays flat

    def say(self, text: str, voice: str, speed: float) -> bytes:
        path = cached(text, voice, speed)
        if path.exists():
            return path.read_bytes()
        with self.lock:
            samples, rate = self.k.create(text, voice=voice, speed=speed, lang="en-gb" if voice.startswith("b") else "en-us")
        data = mp3(samples, rate)
        CACHE.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(data)
        tmp.replace(path)
        return data


def serve(port: int = PORT) -> None:
    voice = Voice()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):  # quiet journal
            pass

        def _send(self, code: int, body: bytes, kind: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):  # health
            self._send(200, json.dumps({"ok": True, "voices": VOICES}).encode(), "application/json")

        def do_POST(self):
            if self.path != "/speak":
                return self._send(404, b"{}", "application/json")
            try:
                n = int(self.headers.get("Content-Length") or 0)
                text, v, speed = check(json.loads(self.rfile.read(min(n, 20000)) or b"{}"))
                self._send(200, voice.say(text, v, speed), "audio/mpeg")
            except ValueError as e:
                self._send(400, json.dumps({"detail": str(e)}).encode(), "application/json")
            except Exception as e:  # noqa: BLE001  (the API says the voice failed; the phone falls back to its own)
                self._send(500, json.dumps({"detail": type(e).__name__}).encode(), "application/json")

    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"kokoro voice on http://127.0.0.1:{port}/", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    serve()
