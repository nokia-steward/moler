[![image](https://img.shields.io/badge/pypi-v4.15.0-blue.svg)](https://pypi.org/project/moler/)
[![image](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13%20%7C%203.14%20%7C%203.15-blue.svg)](https://pypi.org/project/moler/)
[![Build Status](https://github.com/nokia/moler/actions/workflows/ci.yaml/badge.svg?branch=main)](https://github.com/nokia/moler/actions)
[![License](https://img.shields.io/badge/License-BSD%203--Clause-blue.svg)](https://github.com/nokia/moler/blob/main/LICENSE)

![moler logo](https://i.imgur.com/mkPutdC.png)

# Moler

Moler ([name origin](https://github.com/nokia/moler/wiki#moler-name-origin)) is a Python library
that provides "bricks" for building automated tests.
All these "bricks" have clearly defined responsibilities, have a similar API,
and follow the same construction pattern (so new ones are easy to create).

Here they are:
* **Commands as self-reliant objects**
  * command triggering and output parsing are encapsulated in a single object (lower maintenance cost)
  * over 150 ready commands: Unix/Linux (`ls`, `ps`, `ping`, `ssh`, `iperf3`, ...), AT (modems), ADB, Juniper, PDU, SCPI
* **Event observers & callbacks** (alarms are an example of events)
  * real-time reaction instead of offline post-processing
* **Run observers/commands in the background**
  * test logic decomposes into multiple commands running in parallel
  * handling of unexpected system behavior (reboots, alarms)
* **Devices as state machines** (local shell, remote shell, root shell, vendor CLI...)
  * "go to the remote" in the code, "how to reach the remote" in the configuration
  * automatic reconnection after a dropped connection, which improves the framework's auto-recovery
    and helps in troubleshooting "what went wrong"
* **Automatic logging of all connections** towards the devices used by tests
  * logs focused on different parts of the system under test reduce investigation time
  * log rotation and compression for long-running tests
* **IO agnostic**: terminal, SSH, TCP and memory connections; threaded or asyncio
  * you may take just the part you need, from a single observer up to complete devices

# Table of Contents
1. [Installation](#installation)
2. [Moler in action](#moler-in-action)
3. [Documentation](#documentation)
4. [Examples](#examples)
5. [What's new](#whats-new)
6. [Changelog](#changelog)
7. [Contributing](#contributing)
8. [Video introduction](#video-introduction)

# Installation

```bash
pip install moler
```

* Python **3.10 or newer** (CI covers 3.10-3.15).
* Linux, macOS, FreeBSD, SunOS. On Windows, the local `terminal` connection is not available; use the `sshshell` connection.

# Moler in action

Let's see Moler in action. Here is a hypothetical use case: "find PIDs of all python processes":

```python
from moler.config import load_config
from moler.device import DeviceFactory

load_config(config={"DEVICES": {                                          # description of available devices
    "MyMachine": {"DEVICE_CLASS": "moler.device.unixlocal.UnixLocal"}}})
my_unix = DeviceFactory.get_device(name="MyMachine")    # take a specific device out of the available ones
ps_cmd = my_unix.get_cmd(cmd_name="ps",                 # take a command of that device
                         cmd_params={"options": "-ef"})

processes_info = ps_cmd()                               # run the command; it returns a result
for proc_info in processes_info:
    if "python" in proc_info["CMD"]:
        print("PID: {info[PID]} CMD: {info[CMD]}".format(info=proc_info))
```

* To have a command we ask the device "give me such command".
* To run a command we just call it as a function (the command object is callable).
* What a command returns is usually a dict or a list of dicts - easy to process.

The code above displays:

```bash
PID: 1817 CMD: /usr/bin/python /usr/share/system-config-printer/applet.py
PID: 21825 CMD: /usr/bin/python /home/gl/moler/examples/command/unix_ps.py
```

The same device definition may live in a YAML file (`load_config(config="/abs/path/my_devices.yml")`):

```yaml
DEVICES:
  MyMachine:
    DEVICE_CLASS: moler.device.unixlocal.UnixLocal

  RebexTestMachine:
    DEVICE_CLASS: moler.device.unixremote.UnixRemote
    INITIAL_STATE: UNIX_LOCAL
    CONNECTION_HOPS:
      UNIX_LOCAL:                # from state
        UNIX_REMOTE:             # to state
          execute_command: ssh   # via command
          command_params:        # with params
            expected_prompt: demo@
            host: test.rebex.net
            login: demo
            password: password
            set_timeout: False   # remote doesn't support: export TMOUT
            target_newline: "\r\n"
```

The device is a **state machine**. The state transitions are defined inside the configuration file under
`CONNECTION_HOPS`. Please note that only the configuration file knows "I need to use ssh to be on the remote" -
the client code just says "go to remote". Thanks to that, you can change "how to reach the remote"
without any change in the main code:

```python
from moler.device import DeviceFactory
remote_unix = DeviceFactory.get_device(name="RebexTestMachine")  # it starts in the local shell
remote_unix.goto_state(state="UNIX_REMOTE")                      # make it go to the remote shell

ls_cmd = remote_unix.get_cmd(cmd_name="ls", cmd_params={"options": "-l"})
remote_files = ls_cmd()

if "readme.txt" in remote_files["files"]:
    print("readme.txt file:")
    for attr, value in remote_files["files"]["readme.txt"].items():
        print("  {:<18}: {}".format(attr, value))
```

```bash
readme.txt file:
  permissions       : -rw-------
  hard_links_count  : 1
  owner             : demo
  group             : users
  size_raw          : 379
  size_bytes        : 379
  date              : Sep 19  2023
  name              : readme.txt
```

**Doing things in parallel.** A command is also a "future" (a result promise): start it in the background,
do something else, and await its completion later:

```python
ping_cmd = my_unix.get_cmd(cmd_name="ping", cmd_params={"destination": "www.google.com", "options": "-w 6"})

ls_cmd = remote_unix.get_cmd(cmd_name="ls", cmd_params={"options": "-l"})   # a command object runs once

ping_cmd.start()                                # run the command in the background
remote_files = ls_cmd()                         # foreground "run in the meantime" (other device)
ping_stats = ping_cmd.await_done(timeout=10)    # await the background command
print("packet_loss={}, time_avg={} [{}]".format(
    ping_stats["packet_loss"], ping_stats["time_avg"], ping_stats["time_unit"]))
```

**Events.** An observer that does not send anything; it just reacts when something appears on the connection:

```python
response = my_unix.get_event("ping_response", {"till_occurs_times": 2})
response.add_event_occurred_callback(lambda: print("got a reply!"))
response.start(timeout=10)                      # runs in the background

ping_cmd = my_unix.get_cmd(cmd_name="ping", cmd_params={"destination": "localhost", "options": "-c 3"})
ping_cmd()                                      # the replies of this ping trigger the event
```

**Logs for free.** With a `LOGGER: {PATH: ./logs}` section, Moler writes the main log (`moler.log`) with a
high-level view of what happens on all devices, and a log per device with the whole conversation
(`moler.RebexTestMachine.log`). More in [Logging](https://github.com/nokia/moler/blob/main/docs/logging.md).

```log
11:37:34.547 INFO         RebexTestMachine    |Command moler.cmd.unix.ssh.Ssh("TERM=xterm-mono ssh -l demo ... test.rebex.net", ...) started, ...
11:37:35.484 INFO         RebexTestMachine    |Changed state from 'UNIX_LOCAL' into 'UNIX_REMOTE'.
11:37:36.133 INFO         MyMachine           |Command moler.cmd.unix.ping.Ping("ping localhost -c 4", ...) started, ...
11:37:36.152 INFO         RebexTestMachine    |Command moler.cmd.unix.ls.Ls("ls -l", ...) started, ...
11:37:36.207 INFO         RebexTestMachine    |Command moler.cmd.unix.ls.Ls(id:7c13ca27cd70) finished, ...
```

# Documentation

| Document | What you will find |
| :-- | :-- |
| [Getting started](https://github.com/nokia/moler/blob/main/docs/getting-started.md) | Installation, first command, foreground/background, timeouts and errors, core concepts |
| [Configuration](https://github.com/nokia/moler/blob/main/docs/configuration.md) | Complete reference of the YAML/dict configuration: `LOGGER`, `NAMED_CONNECTIONS`, `IO_TYPES`, `DEVICES`, `CONNECTION_HOPS` |
| [Devices](https://github.com/nokia/moler/blob/main/docs/devices.md) | State machines, device classes (Unix, ADB, AT, Juniper, PDU, SCPI), changing state, cloning, removing, parallel work |
| [Commands and events](https://github.com/nokia/moler/blob/main/docs/commands-and-events.md) | Running modes, timeouts, failures, command queue, events and callbacks, `EventAwaiter`, `MolerTest` |
| [Connections](https://github.com/nokia/moler/blob/main/docs/connections.md) | Built-in connections and variants, building your own, memory connection for tests, asyncio, layers of usage |
| [Logging](https://github.com/nokia/moler/blob/main/docs/logging.md) | Main/device/raw/debug logs, rotation, compression, suffixes, switching logs on/off |
| [Writing your own command](https://github.com/nokia/moler/blob/main/docs/writing-commands.md) | Anatomy of a command and an event, self-documenting examples, tests, contributing |
| [API design reasoning](https://github.com/nokia/moler/blob/main/docs/api-design.md) | Why a command is a future, and how it relates to `concurrent.futures` and `asyncio` |

# Examples

Runnable scripts live in the [`examples`](https://github.com/nokia/moler/tree/main/examples) directory:

* [`examples/command`](https://github.com/nokia/moler/tree/main/examples/command) - devices and commands (the code from this page)
* [`examples/layer_1`](https://github.com/nokia/moler/tree/main/examples/layer_1),
  [`layer_2`](https://github.com/nokia/moler/tree/main/examples/layer_2),
  [`layer_3`](https://github.com/nokia/moler/tree/main/examples/layer_3) - using observers and connections at lower levels
  (threaded, asyncio, curio, twisted)

# What's new

* **4.15** - new `free` command for Unix (current and older `procps` output, `-w`, `-t`, `-h`).
  Fixed a possible deadlock when the garbage collector destroys a device while the runner is busy.
* **4.14** - Python 3.10+ is required (3.15 is supported); `six`, `importlib-metadata` and `mock` are no longer
  dependencies. `ThreadedTerminal` (forkpty) is deprecated in favor of `ThreadedTerminalNoFork`.
  Devices can be removed: `DeviceFactory.remove_device()`.
* **4.9** - the terminal without `fork` is the default `terminal` connection.
* **4.4** - warning when a command has to wait because another one is running on the same connection.
* **4.3** - `Ctrl+C` command, richer `MolerTimeout` information, traceback in logs when an exception is set.
* **4.0** - device state machines changed: the `PROXY_PC` state is optional.
* **3.x** - `start_command_after_event`, failure indications for commands, optional `Ctrl+Z`/kill on timeout.
* **2.x** - fewer threads by default (single thread runner), log compression after rotation.

# Changelog
View our [chronological list](https://github.com/nokia/moler/blob/main/CHANGELOG.md) of user-facing changes, large and small, made to the Moler project.

# Contributing

Issues and pull requests are welcome at [github.com/nokia/moler](https://github.com/nokia/moler).
How to add a command or an event, test it and pass the CI checks is described in
[Writing your own command](https://github.com/nokia/moler/blob/main/docs/writing-commands.md#contributing-to-moler).

# Video introduction
You can [watch videos on how to use Moler on YouTube](https://www.youtube.com/channel/UCgToo2qq8kLMyEgzd4btM9g).
