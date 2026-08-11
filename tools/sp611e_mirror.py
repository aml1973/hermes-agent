"""Non-blocking SP611E mirror for Hermes TTS PCM."""

from __future__ import annotations

import math
import os
import queue
import socket
import threading
import time
from array import array
from collections import deque

HOST = os.getenv("HERMES_SP611E_HOST", "nova.shodan.one")
PORT = int(os.getenv("HERMES_SP611E_PORT", "3722"))

DEFAULT_SAMPLE_RATE = 24000
FRAME_MS = 100
_QUEUE_MAX = 512


def _energy(pcm: bytes) -> float:
    samples = array("h")
    samples.frombytes(pcm)

    if not samples:
        return 0.0

    rms = math.sqrt(
        sum(sample * sample for sample in samples) / len(samples)
    )
    peak = max(abs(sample) for sample in samples)

    return (0.35 * rms) + (0.65 * peak)


class SP611EMirror:
    """Mirror PCM to the SP611E without ever blocking audio playback."""

    def __init__(self, sample_rate: int = DEFAULT_SAMPLE_RATE) -> None:
        self.sample_rate = int(sample_rate)
        self.frame_bytes = (
            self.sample_rate * FRAME_MS // 1000 * 2
        )

        self._queue: queue.Queue[bytes] = queue.Queue(
            maxsize=_QUEUE_MAX
        )

        self._abort = threading.Event()
        self._finish = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread is not None:
            return

        self._thread = threading.Thread(
            target=self._worker,
            name="sp611e-mirror",
            daemon=True,
        )
        self._thread.start()

    def push(self, pcm: bytes) -> None:
        """Fire-and-forget PCM handoff."""

        if not pcm or self._abort.is_set() or self._finish.is_set():
            return

        try:
            self._queue.put_nowait(pcm)
        except queue.Full:
            # LEDs may lose data. Audio must never wait for them.
            pass

    def finish(self) -> None:
        """Drain queued PCM at playback speed, then return SP611E to idle."""

        self._finish.set()

    def abort(self) -> None:
        """Immediately abandon LED playback, e.g. on barge-in/disconnect."""

        self._abort.set()

    def stop(self) -> None:
        """Backward-compatible immediate stop."""

        self.abort()

    def _worker(self) -> None:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

        def send(message: str) -> None:
            try:
                sock.sendto(
                    message.encode("ascii"),
                    (HOST, PORT),
                )
            except OSError:
                pass

        pcm_buffer = bytearray()
        recent = deque(maxlen=20)

        previous_x = 0.0
        just_flapped = False
        speaking = False
        next_tick = 0.0

        try:
            while True:
                if self._abort.is_set():
                    break

                try:
                    chunk = self._queue.get(timeout=0.02)
                    pcm_buffer.extend(chunk)
                except queue.Empty:
                    pass

                while (
                    len(pcm_buffer) >= self.frame_bytes
                    and not self._abort.is_set()
                ):
                    if not speaking:
                        send("speaking-start")
                        speaking = True
                        next_tick = time.monotonic()

                    frame = bytes(
                        pcm_buffer[:self.frame_bytes]
                    )
                    del pcm_buffer[:self.frame_bytes]

                    value = _energy(frame)
                    recent.append(value)

                    if len(recent) >= 5:
                        ordered = sorted(recent)
                        floor = ordered[
                            int((len(ordered) - 1) * 0.15)
                        ]
                        ceiling = ordered[
                            int((len(ordered) - 1) * 0.88)
                        ]
                    else:
                        floor = 0.0
                        ceiling = max(
                            6000.0,
                            max(recent, default=6000.0),
                        )

                    x = max(
                        0.0,
                        min(
                            1.0,
                            (value - floor)
                            / max(1.0, ceiling - floor),
                        ),
                    )

                    if x < 0.10:
                        level = 2
                    elif x < 0.25:
                        level = 10
                    elif x < 0.45:
                        level = 45
                    elif x < 0.68:
                        level = 110
                    else:
                        level = 165

                    onset = (
                        x - previous_x >= 0.13
                        and x >= 0.25
                    )

                    if onset:
                        level = 255
                        just_flapped = True
                    elif just_flapped:
                        level = min(level, 65)
                        just_flapped = False

                    send(f"brightness:{level}")
                    previous_x = x

                    next_tick += FRAME_MS / 1000.0
                    delay = next_tick - time.monotonic()

                    if delay > 0:
                        if self._abort.wait(delay):
                            break

                if self._abort.is_set():
                    break

                if (
                    self._finish.is_set()
                    and self._queue.empty()
                    and len(pcm_buffer) < self.frame_bytes
                ):
                    break

        finally:
            # Always return the strip to a known end state.  This runs on both
            # the normal finish() path and the abort()/barge-in path, so the
            # daemon is never left stranded in "speaking" after a disconnect.
            # A trailing speaking-stop when the strip is already idle is a no-op.
            send("speaking-stop")

            sock.close()
