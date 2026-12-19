"""Push-to-talk speech input with local Whisper. Optional: pip install "freedive[voice]".

Audio never leaves the computer. Whisper is nudged toward Roman-script
Hinglish with a short example prompt, and any Devanagari it still produces is
turned into Roman letters by normalize().
"""

from __future__ import annotations

import queue
import threading

SAMPLE_RATE = 16_000

# Biases Whisper toward the words and spelling Freedive expects.
HINT = (
    "chrome kholo, volume badhao, awaaz kam karo, youtube pe gaana chalao, "
    "open my downloads, take a screenshot, lock karo, google pe search karo"
)


class VoiceUnavailable(Exception):
    pass


class Listener:
    def __init__(self, model_size: str = "small"):
        try:
            import numpy  # noqa: F401, PLC0415
            import sounddevice  # noqa: F401, PLC0415
            from faster_whisper import WhisperModel  # noqa: PLC0415
        except ImportError as exc:
            raise VoiceUnavailable('Voice needs extras: pip install "freedive[voice]"') from exc
        # int8 on CPU keeps it usable on ordinary laptops.
        self.model = WhisperModel(model_size, device="cpu", compute_type="int8")

    def record_until(self, stop: threading.Event):
        import numpy as np  # noqa: PLC0415
        import sounddevice as sd  # noqa: PLC0415

        chunks: queue.Queue = queue.Queue()

        def on_audio(indata, frames, time, status):  # noqa: ARG001
            chunks.put(indata.copy())

        with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32", callback=on_audio):
            stop.wait()
        parts = []
        while not chunks.empty():
            parts.append(chunks.get())
        if not parts:
            return np.zeros(0, dtype="float32")
        return np.concatenate(parts)[:, 0]

    def transcribe(self, audio) -> str:
        if len(audio) < SAMPLE_RATE * 0.3:
            return ""
        segments, _info = self.model.transcribe(
            audio,
            language=None,  # auto: handles English and Hindi
            initial_prompt=HINT,
            vad_filter=True,
            beam_size=1,
        )
        return " ".join(s.text.strip() for s in segments).strip()

    def listen_once(self, wait_for_stop) -> str:
        """Record until wait_for_stop() returns, then transcribe."""
        stop = threading.Event()
        result: dict = {}

        def worker():
            result["audio"] = self.record_until(stop)

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()
        wait_for_stop()
        stop.set()
        thread.join()
        return self.transcribe(result.get("audio", []))
