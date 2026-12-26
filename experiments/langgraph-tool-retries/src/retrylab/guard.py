"""Keep runs offline: no network connections and no LangSmith tracing."""

from __future__ import annotations

import os
import socket
from contextlib import contextmanager


@contextmanager
def offline():
    saved_env = {k: os.environ.get(k) for k in ("LANGSMITH_TRACING", "LANGCHAIN_TRACING_V2")}
    saved_connect, saved_connect_ex = socket.socket.connect, socket.socket.connect_ex

    def refuse(*args, **kwargs):
        raise RuntimeError("experiments must not open network connections")

    os.environ.update(dict.fromkeys(saved_env, "false"))
    socket.socket.connect = refuse
    socket.socket.connect_ex = refuse
    try:
        yield
    finally:
        socket.socket.connect, socket.socket.connect_ex = saved_connect, saved_connect_ex
        for key, value in saved_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
