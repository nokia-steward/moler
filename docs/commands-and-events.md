# Commands and events

Commands and events are the two kinds of *connection observers*. They watch the data that arrives over a connection and turn it into a result. The difference is who acts first:

| | Command | Event |
| :-- | :-- | :-- |
| Sends something to the device | yes: the command string | never |
| Finishes when | the prompt returns (or it fails / times out) | it has been seen `till_occurs_times` times (or never, when `-1`) |
| Result | parsed output, usually a `dict` or a `list` of `dict`s | list of occurrences, each one a `dict` |
| Typical use | `ping`, `ls`, `ps`, `ssh`, `cd` | an alarm, a reboot, a login banner, ping replies |

[← Back to the README](../README.md)

## Commands

### Getting a command

From a device (the usual way):

```python
ping = my_unix.get_cmd(cmd_name="ping", cmd_params={"destination": "localhost", "options": "-c 3"})
```

* `cmd_name` is the class name in lower case with underscores: class `IpAddr` is `"ip_addr"`, `Ls` is `"ls"`.
* `cmd_params` are the constructor parameters of the command class (they are documented in the class docstring).
* Which commands exist depends on the device **state**. Asking for an unknown one raises `DeviceFailure` listing the names available in that state.

Or create the object yourself, giving it a connection (see [Connections](connections.md#reuse-freedom)):

```python
from moler.cmd.unix.ping import Ping
ping = Ping(connection=my_unix.io_connection.moler_connection, destination="localhost", options="-c 3")
```

### Running a command

| You write | Behaviour |
| :-- | :-- |
| `result = cmd()` | start, wait, return the result (or raise) |
| `cmd.start(timeout=None)` | run in the background; returns the command |
| `result = cmd.await_done(timeout=None)` | wait for a started command, return the result (or raise) |
| `cmd.done()` / `cmd.running()` / `cmd.cancelled()` | status queries |
| `cmd.result()` | result of a finished command (raises the stored exception on failure) |
| `cmd.cancel()` | stop it; the command sends `Ctrl+C` to the device |
| `cmd.break_cmd()` | send `Ctrl+C` to the device and let the command finish by itself |

A command object is **single-use**: starting a command that is already done raises `WrongUsage`. Get a fresh one (`get_cmd()` is cheap) for every run.

#### Commands wait for each other

A connection runs one command at a time. A command started while another one is running on the same connection is put on hold and starts when the previous one is finished (Moler logs a warning about it). Events are not held back.

### Timeouts

* The default timeout of a command is **20 seconds**. Set it with `cmd(timeout=...)`, `cmd.start(timeout=...)` or `cmd.timeout = ...`.
* `await_done(timeout=N)` gives **N seconds from the moment you start waiting**. Choose it with the real duration of the command in mind: `ping -w 6` needs about 6 seconds, so `await_done(timeout=6)` is a race you will sometimes lose, `await_done(timeout=10)` is not.
* On timeout the command raises `CommandTimeout`. Unix commands first send `Ctrl+C` (`break_on_timeout`) and give the device `terminating_timeout` (3 s) to bring the prompt back. For commands that ignore `Ctrl+C` use `cmd.set_timeout_action("z")`: Moler then sends `Ctrl+Z` and kills the job (`all_instances=True` changes it for all commands).
* `cmd.extend_timeout(seconds)` makes a running command's timeout longer.
* `cmd.life_status.inactivity_timeout` (seconds, default `0.0` = off) lets a command react via `on_inactivity()` when nothing arrives on the connection for that long.

### Failures

All problems end as an exception of the `moler.exceptions.MolerException` family:

| Exception | Meaning |
| :-- | :-- |
| `CommandTimeout` (`ConnectionObserverTimeout`, `MolerTimeout`) | no end of the command within the timeout |
| `CommandFailure` | the output contains a failure indication (`not found`, `No such file or directory`, `Input/output error`... for Unix commands) or the command decided it failed |
| `CommandWrongState` / `EventWrongState` | observer created for one device state but started in another |
| `ConnectionObserverNotStarted` | `await_done()` on a command that was never started |
| `NoConnectionProvided` | observer without a connection was started |
| `WrongUsage` | misuse (running a finished command again...) |
| `DeviceFailure`, `DeviceChangeStateFailure` | device level problems, see [Devices](devices.md) |

Failure detection can be tuned for a single command object. Lines matching *failure indications* fail the command, lines matching a *failure exception* are let through even when they match an indication:

```python
cmd = my_unix.get_cmd("ls", {"path": "/some/dir"})
cmd.add_failure_indication("Permission denied")       # string or regex, added to the built-in ones
cmd.add_failure_exception(r"Permission denied.*lost\+found")   # ... but this one is harmless
cmd.add_failure_indication(None)                      # None clears the indications
```

An exception raised in a *background* run is stored in the command and is raised at `await_done()` / `result()`. Test code that starts observers and may forget to check them should use [`MolerTest.raise_background_exceptions`](#moler-test-helpers).

### Commands that come with Moler

| Package | Count | Examples |
| :-- | --: | :-- |
| `moler.cmd.unix` | ~120 | `ls`, `ps`, `ping`, `ssh`, `scp`, `sudo`, `su`, `tar`, `grep`, `cat`, `ip_addr`, `iperf3`, `tcpdump`, `systemctl`, `uptime`, `df`, `ctrl_c`, `ctrl_z` |
| `moler.cmd.at` | ~35 | `get_imei`, `get_imsi`, `set_apn`, `attach`, `detach`, `get_cell_id`, `fibocom_get_cell_info`, `quectel_lock_nr_earfcn` |
| `moler.cmd.adb` | 1 | `adb_shell` (Android: see `AdbRemote`); `adb_devices`, `adb_forward`, `adb_root` live in `moler.cmd.unix` |
| `moler.cmd.juniper`, `juniper_ex` | few | `cli` / `configure` commands for Juniper |
| `moler.cmd.pdu_aten` | few | `pdu` commands for ATEN |
| `moler.cmd.scpi` | few | `scpi` commands for instruments |

Browse the packages in [`moler/cmd`](../moler/cmd) - each module holds the command and, at its bottom, an example of the output with the expected result.

## Events

An event watches the connection and tells you when something interesting appears.

```python
def on_response(event):
    print("seen:", event.get_last_occurrence()["line"])

response = my_unix.get_event("ping_response", {"till_occurs_times": 2})   # finish after 2 occurrences
response.add_event_occurred_callback(on_response, callback_params={"event": response})
response.start(timeout=10)                                                 # runs in the background

ping = my_unix.get_cmd("ping", {"destination": "localhost", "options": "-c 4"})
ping.start()
stats = ping.await_done(timeout=10)

occurrences = response.await_done(timeout=3)            # list with 2 dicts: line, groups, named_groups, time
```

* The callback is called **without arguments** unless you give `callback_params` (a dict of keyword arguments, here used to pass the event itself).
* Only one callback per event. Remove it with `remove_event_occurred_callback()`.
* `till_occurs_times=-1` (default) means "watch until I stop you": call `event.break_event(force=True)` or `event.cancel()`.
* `event.pause()` / `event.resume()` stop and resume the processing without removing the event.
* `event.get_last_occurrence()` returns the newest occurrence, `event.enable_log_occurrence()` logs every one of them.

Moler comes with events for the Unix world (`ping_response`, `ping_no_response`, `shutdown`, `last_login`, `failed_login_counter`, `wait4prompt`, `wait4prompts`, `warning_default_password`...), for Juniper, PDU and SCPI devices and generic ones in `moler.events.shared` (`wait4`, `password_prompt`). See [`moler/events`](../moler/events).

Devices use events internally too: `Wait4prompts` runs all the time on every device to notice where you are - this is what makes the state machine work.

### Working with several observers

`moler.event_awaiter.EventAwaiter` helps when you juggle many events:

```python
from moler.event_awaiter import EventAwaiter

EventAwaiter.wait_for_all(timeout=5, events=[event1, event2])    # True when all are done in time
EventAwaiter.wait_for_any(timeout=5, events=[event1, event2])    # True when any one is done
done, not_done = EventAwaiter.separate_done_events([event1, event2])
EventAwaiter.cancel_all_events([event1, event2])
```

`EventAwaiter.start_command_after_event(cmds, events, event_timeout=6.)` starts commands one after another, each one when the previous event has occurred. It is the building block for "do X **when** Y happens" scenarios, like starting a second `ping` after the first one saw its first reply.

## Moler test helpers

`moler.util.moler_test.MolerTest` collects small helpers for test scripts:

```python
from moler.util.moler_test import MolerTest

@MolerTest.raise_background_exceptions        # raise exceptions of observers that nobody awaited
def test_reboot_is_detected():
    ...
    MolerTest.info("rebooting the device")    # goes to moler log
    MolerTest.sleep(5)                        # logged sleep
    MolerTest.error("not expected", raise_exception=False)   # mark failure, continue
    MolerTest.steps_end()                     # (with check_steps_end=True) proves the test reached its end
```

## Moler is not only for terminals

Observers are independent of the IO: the same `Ping` runs on a local terminal, on ssh, over a serial line proxy... The same holds for your own observers - see [Writing your own command](writing-commands.md).
