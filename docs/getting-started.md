# Getting started

This page takes you from `pip install` to running commands on a device, in the foreground and in the background.

[← Back to the README](../README.md)

## Installation

```bash
pip install moler
```

or, from a clone of the repository:

```bash
git clone https://github.com/nokia/moler.git
cd moler
pip install .
```

| Requirement | Details |
| :-- | :-- |
| Python | 3.10 or newer (CI runs 3.10 - 3.15) |
| Operating system | Linux, macOS, FreeBSD, SunOS: everything works. Windows: there is **no `terminal` connection**; use the `sshshell` connection instead (see [Connections](connections.md)). |
| Dependencies | `ptyprocess` (not on Windows), `pyyaml`, `transitions`, `apscheduler`, `psutil`, `python-dateutil`, `pyserial`, `cryptography`, `paramiko` (see [`requirements/base.txt`](../requirements/base.txt)) |

## Your first command

Moler talks to *devices*. A device is created from a configuration (a Python `dict` or a YAML file) and gives you ready-to-run commands.

```python
from moler.config import load_config
from moler.device import DeviceFactory

load_config(config={
    "LOGGER": {"PATH": "./logs"},
    "DEVICES": {
        "MyMachine": {"DEVICE_CLASS": "moler.device.unixlocal.UnixLocal"},
    },
})

my_unix = DeviceFactory.get_device(name="MyMachine")        # opens a local bash terminal
print(my_unix.current_state)                                 # UNIX_LOCAL

ps_cmd = my_unix.get_cmd(cmd_name="ps", cmd_params={"options": "-ef"})
processes = ps_cmd()                                         # run in foreground, get the parsed result

for proc in processes:
    if "python" in proc["CMD"]:
        print("PID: {info[PID]} CMD: {info[CMD]}".format(info=proc))
```

What happened:

1. `load_config()` registered the logger settings and the device *definition*. It did not start anything yet.
2. `DeviceFactory.get_device()` created the device, opened its connection (a bash under a pseudo terminal) and started following its prompt. The first call takes a second or two because Moler sets a recognisable prompt in the shell.
3. `get_cmd()` created a *command object* bound to the device. Nothing was sent to the shell yet.
4. Calling the command (`ps_cmd()`) sent `ps -ef`, collected the output until the prompt returned, parsed it and returned the result (here a list of dicts).

> `load_config()` accepts either a `dict` or the **absolute** path of a YAML file. Relative paths are rejected. See [Configuration](configuration.md).

## Running modes

A command is both a callable and a *future* (see [API design](api-design.md)). You choose how to run it:

```python
ping = my_unix.get_cmd("ping", {"destination": "localhost", "options": "-c 3"})

result = ping()                       # 1. foreground: start + wait + return result
```

```python
ping = my_unix.get_cmd("ping", {"destination": "localhost", "options": "-c 3"})

ping.start()                          # 2. background: returns immediately
# ... do something else, run other commands on other devices ...
result = ping.await_done(timeout=10)  #    bring it back to foreground
```

Two shortcuts create and run the command in one go:

```python
whoami = my_unix.run("whoami")                                    # foreground
ping = my_unix.start("ping", cmd_params={"destination": "localhost",
                                         "options": "-c 3"})       # background
stats = ping.await_done(timeout=10)
```

> The parameters of the command have to be passed via `cmd_params={...}` also in `run()` and `start()`.

Some handy queries on a running command: `done()`, `running()`, `cancelled()`, `result()` (raises if the command failed), `cancel()`.

## Timeouts and errors

Every command has a timeout (**20 seconds** by default). You can change it per call or per object:

```python
ls_cmd = my_unix.get_cmd("ls", {"options": "-l"})
result = ls_cmd(timeout=5)         # per call
ls_cmd.timeout = 30                # per object (before start)
result = ping.await_done(timeout=10)   # counted from the moment you start waiting
```

Problems are reported as exceptions from `moler.exceptions`:

```python
from moler.exceptions import CommandTimeout, CommandFailure

try:
    my_unix.get_cmd("cd", {"path": "/nonexistent"})()
except CommandFailure as err:      # the device said "No such file or directory"
    print("failed:", err)

try:
    my_unix.get_cmd("ping", {"destination": "10.255.255.1", "options": "-c 5"})(timeout=2)
except CommandTimeout:
    print("no answer in time")
```

On timeout, commands on Unix-like devices send `Ctrl+C` to the shell so the device is usable again. More in [Commands and events](commands-and-events.md#timeouts).

## Core concepts

| Concept | What it is | Read more |
| :-- | :-- | :-- |
| **Command** | Active observer: sends a command string, parses the output, returns the result | [Commands and events](commands-and-events.md) |
| **Event** | Passive observer: waits for some text on the connection (alarm, reboot, prompt...) and may call a callback | [Commands and events](commands-and-events.md#events) |
| **Connection** | Thin layer binding observers with real IO (terminal, TCP, SSH, memory...) | [Connections](connections.md) |
| **Device** | State machine + factory of commands/events valid in the current state | [Devices](devices.md) |
| **Configuration** | YAML/dict describing devices, connections and logging | [Configuration](configuration.md) |
| **Logs** | `moler.log` with the high level story, one log per device with the raw conversation | [Logging](logging.md) |

## Where to next

* Several devices, state changes (ssh to a remote host), parallel work: [Devices](devices.md).
* Need a command that Moler does not have yet: [Writing your own command](writing-commands.md).
* Runnable scripts: the [`examples`](../examples) directory.
