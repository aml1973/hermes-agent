"""Disposable non-blocking SP611E state side-channel."""

import os
import queue
import socket
import threading


HOST = os.environ.get("HERMES_SP611E_HOST", "nova.shodan.one")
PORT = int(os.environ.get("HERMES_SP611E_PORT", "3722"))

_queue = queue.Queue(maxsize=32)
_thread = None
_thread_lock = threading.Lock()


def _worker():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    while True:
        command = _queue.get()

        try:
            sock.sendto(
                command.encode("ascii"),
                (HOST, PORT),
            )
        except OSError:
            # LEDs are disposable. Never interfere with Hermes.
            pass


def _ensure_worker():
    global _thread

    if _thread is not None and _thread.is_alive():
        return

    with _thread_lock:
        if _thread is not None and _thread.is_alive():
            return

        _thread = threading.Thread(
            target=_worker,
            name="sp611e-state",
            daemon=True,
        )
        _thread.start()


def send_state(command):
    """Queue an SP611E state change without waiting for network I/O."""
    _ensure_worker()

    try:
        _queue.put_nowait(str(command))
        return
    except queue.Full:
        pass

    # Under pathological pressure, discard stale LED state and retain
    # the newest request. Hermes itself must never wait for the LEDs.
    try:
        _queue.get_nowait()
    except queue.Empty:
        pass

    try:
        _queue.put_nowait(str(command))
    except queue.Full:
        pass
