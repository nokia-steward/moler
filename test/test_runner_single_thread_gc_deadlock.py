# -*- coding: utf-8 -*-
"""
Regression tests for deadlock of RunnerSingleThread caused by garbage collector.

The garbage collector may run __del__ of a device in any thread at any moment, also in the thread that holds the lock
of the runner (any allocation made under the lock in RunnerSingleThread may trigger the garbage collector).
Then __del__ must neither block on the lock nor wait for the runner.
"""

__author__ = 'Marcin Usielski'
__copyright__ = 'Copyright (C) 2026, Nokia'
__email__ = 'marcin.usielski@nokia.com'

import gc
import threading

from moler.device.unixlocal import UnixLocal
from moler.runner_single_thread import RunnerSingleThread

_TIMEOUT = 10  # seconds, the code under test must finish immediately


def _run_in_thread(target):
    """Run target in a daemon thread, so a deadlock fails the test instead of hanging the whole test session."""
    errors = []

    def wrapper():
        try:
            target()
        except Exception as ex:  # pylint: disable=broad-except
            errors.append(ex)

    thread = threading.Thread(target=wrapper, daemon=True)
    thread.start()
    thread.join(timeout=_TIMEOUT)
    assert not thread.is_alive(), "Deadlock: the thread is still blocked."
    assert not errors, f"Unexpected exceptions: {errors}"


class _FakePromptsEvent:
    """Event that behaves like Wait4prompts: asks the runner if it is running (takes the runner lock)."""

    def __init__(self, runner):
        self.runner = runner
        self.calls = []

    def cancel(self):
        self.calls.append("cancel")
        return True

    def is_in_runner(self):
        return self.runner.is_connection_observer_running(self)

    def remove_event_occurred_callback(self):
        self.calls.append("remove_event_occurred_callback")


def test_runner_lock_can_be_taken_again_by_the_same_thread():
    runner = RunnerSingleThread()
    try:
        def check():
            with runner._connection_observer_lock:
                assert runner.is_connection_observer_running(object()) is False

        _run_in_thread(check)
    finally:
        runner.shutdown()


def test_device_del_does_not_block_when_runner_lock_is_held_by_the_same_thread():
    runner = RunnerSingleThread()
    try:
        device = UnixLocal.__new__(UnixLocal)  # no __init__ needed, only attributes used by __del__
        event = _FakePromptsEvent(runner=runner)
        device._prompts_event = event

        def check():
            with runner._connection_observer_lock:  # like GC triggered while the runner holds its lock
                device.__del__()

        _run_in_thread(check)
        # Callback must be detached before cancel, so it is never called on the device being finalized.
        assert event.calls == ["remove_event_occurred_callback", "cancel"]
        assert device._prompts_event is None
    finally:
        runner.shutdown()


def test_device_del_does_not_raise_for_not_initialized_device():
    device = UnixLocal.__new__(UnixLocal)
    device.__del__()
    assert not hasattr(device, "_prompts_event")


def test_device_del_is_idempotent():
    runner = RunnerSingleThread()
    try:
        device = UnixLocal.__new__(UnixLocal)
        event = _FakePromptsEvent(runner=runner)
        device._prompts_event = event
        device.__del__()
        device.__del__()
        assert event.calls == ["remove_event_occurred_callback", "cancel"]
        assert device._prompts_event is None
    finally:
        runner.shutdown()


def test_garbage_collection_inside_runner_lock_does_not_deadlock():
    runner = RunnerSingleThread()
    try:
        event = _FakePromptsEvent(runner=runner)

        def make_garbage_device():
            device = UnixLocal.__new__(UnixLocal)
            device._prompts_event = event
            device._self_cycle = device  # reference cycle: only cyclic garbage collector can free it

        make_garbage_device()

        def check():
            with runner._connection_observer_lock:
                gc.collect()

        _run_in_thread(check)
        assert event.calls == ["remove_event_occurred_callback", "cancel"]
    finally:
        runner.shutdown()
