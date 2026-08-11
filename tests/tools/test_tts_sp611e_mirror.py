"""Regression: the SP611E mirror must always emit a terminal 'speaking-stop' even
on the abort()/barge-in path, so the daemon never strands the strip in
'speaking' state.

The mirror is a disposable UDP side-channel; none of these tests may block or fail
Hermes TTS.
"""
import os
import socket
import threading
import time

import pytest

from tools.sp611e_mirror import SP611EMirror


@pytest.fixture
def udp_capture():
    """A local UDP socket that plays the role of the nova daemon."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.settimeout(0.3)
    yield sock, port
    sock.close()


def _read_all(sock, wait=0.4):
    """Drain datagrams available within `wait` seconds."""
    msgs = []
    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        try:
            data, _ = sock.recvfrom(4096)
            msgs.append(data.decode("ascii"))
        except socket.timeout:
            break
    return msgs


def _mirror_on(port, sample_rate=24000):
    os.environ["HERMES_SP611E_HOST"] = "127.0.0.1"
    os.environ["HERMES_SP611E_PORT"] = str(port)
    # Re-read the module constants cleanly for each mirror instance.
    import importlib
    import tools.sp611e_mirror as m
    m.HOST = "127.0.0.1"
    m.PORT = port
    return m


def test_abort_always_sends_terminal_speaking_stop(udp_capture):
    """abort() mid-stream (barge-in before any full frame) still emits speaking-stop."""
    sock, port = udp_capture
    m = _mirror_on(port)

    mirror = m.SP611EMirror(sample_rate=24000)
    mirror.start()
    # Push a tiny partial chunk (not enough for a full 100ms@24kHz frame).
    mirror.push(bytes(2 * 100))  # 100 samples < one frame
    # Barge-in immediately: abort before the worker ever enters 'speaking'.
    mirror.abort()

    msgs = _read_all(sock)
    assert "speaking-stop" in msgs, f"expected terminal speaking-stop, got {msgs}"


def test_finish_sends_terminal_speaking_stop(udp_capture):
    """Normal teardown also ends with speaking-stop."""
    sock, port = udp_capture
    m = _mirror_on(port)

    mirror = m.SP611EMirror(sample_rate=24000)
    mirror.start()
    mirror.finish()

    msgs = _read_all(sock)
    assert "speaking-stop" in msgs, f"expected terminal speaking-stop, got {msgs}"


def test_push_is_non_blocking(udp_capture):
    """A full queue must never block or raise in the TTS path."""
    sock, port = udp_capture
    m = _mirror_on(port)

    mirror = m.SP611EMirror(sample_rate=24000)
    mirror.start()
    # Flood far beyond the bounded queue capacity; push must drop, not block.
    payload = bytes(2 * (24000 * 100 // 1000))  # one full frame
    start = time.monotonic()
    for _ in range(10000):
        mirror.push(payload)
    assert time.monotonic() - start < 0.5, "push() must be non-blocking"
    mirror.abort()
