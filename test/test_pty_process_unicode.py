# -*- coding: utf-8 -*-
"""Tests for PtyProcessUnicodeNotFork non-blocking write handling."""

__author__ = "Tomasz Krol"
__copyright__ = "Copyright (C) 2026, Nokia"
__email__ = "tomasz.krol@nokia.com"

import errno
from unittest import mock

import pytest

from moler.exceptions import MolerException
from moler.io.raw.pty_process_unicode import PtyProcessUnicodeNotFork


def _open_pty_stub():
    pty = PtyProcessUnicodeNotFork()
    pty.fd = 42
    pty._closed = False
    return pty


def test_write_handles_partial_writes_eagain_and_eintr():
    pty = _open_pty_stub()
    payload = "a" * 10000 + "b" * 10000 + "c" * 5000
    chunks = []
    calls = {"n": 0}

    def scripted_write(_fd, data):
        calls["n"] += 1
        buf = bytes(data)
        if calls["n"] == 1:
            chunks.append(buf[:8000])
            return 8000
        if calls["n"] == 2:
            raise OSError(errno.EAGAIN, "Resource temporarily unavailable")
        if calls["n"] == 3:
            raise OSError(errno.EINTR, "Interrupted system call")
        if calls["n"] == 4:
            chunks.append(buf[:9000])
            return 9000
        chunks.append(buf)
        return len(buf)

    with mock.patch("moler.io.raw.pty_process_unicode.os.write", side_effect=scripted_write):
        with mock.patch("moler.io.raw.pty_process_unicode.select.select", return_value=([], [42], [])) as sel:
            written = pty.write(payload)

    assert written == len(payload)
    assert b"".join(chunks) == payload.encode("utf-8")
    sel.assert_called_once_with([], [42], [], 0.1)


def test_write_empty_returns_zero():
    pty = _open_pty_stub()
    with mock.patch("moler.io.raw.pty_process_unicode.os.write") as os_write:
        assert pty.write("") == 0
        assert pty.write(b"") == 0
    os_write.assert_not_called()


def test_write_raises_on_zero_bytes_written():
    pty = _open_pty_stub()
    with mock.patch("moler.io.raw.pty_process_unicode.os.write", return_value=0):
        with pytest.raises(MolerException, match="returned 0 bytes"):
            pty.write("hello")


def test_write_closes_and_reraises_on_eio():
    pty = _open_pty_stub()
    with mock.patch("moler.io.raw.pty_process_unicode.os.write", side_effect=OSError(errno.EIO, "I/O error")):
        with mock.patch.object(pty, "close") as close_mock:
            with pytest.raises(OSError) as exc_info:
                pty.write("hello")
    assert exc_info.value.errno == errno.EIO
    close_mock.assert_called_once_with(force=True)
    assert pty._closed is True


def test_write_raises_when_closed_during_eagain():
    pty = _open_pty_stub()

    def close_on_select(_r, _w, _x, _timeout):
        pty._closed = True
        pty.fd = -1
        return ([], [], [])

    with mock.patch(
        "moler.io.raw.pty_process_unicode.os.write",
        side_effect=OSError(errno.EAGAIN, "Resource temporarily unavailable"),
    ):
        with mock.patch("moler.io.raw.pty_process_unicode.select.select", side_effect=close_on_select):
            with pytest.raises(MolerException, match="Cannot write to closed pty process"):
                pty.write("hello")
