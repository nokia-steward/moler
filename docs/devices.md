# Devices

A **device** is the part of Moler you will use most. It has three responsibilities:

* it **owns a connection** (opens it when created, closes it when removed),
* it is a **state machine** that follows where you are (local shell, remote shell, root shell, a vendor CLI...),
* it is a **factory of commands and events** valid in the current state.

[← Back to the README](../README.md)

## Creating devices

Describe devices in a configuration (see [Configuration](configuration.md)) and ask the factory for them:

```yaml
# my_devices.yml
LOGGER:
  PATH: ./logs
  DATE_FORMAT: "%H:%M:%S"

DEVICES:
  MyMachine:
    DEVICE_CLASS: moler.device.unixlocal.UnixLocal

  RebexTestMachine:
    DEVICE_CLASS: moler.device.unixremote.UnixRemote
    INITIAL_STATE: UNIX_LOCAL       # default for UnixRemote is UNIX_REMOTE (connect right when created)
    CONNECTION_HOPS:
      UNIX_LOCAL:                   # from state
        UNIX_REMOTE:                # to state
          execute_command: ssh      # via command
          command_params:           # with params
            expected_prompt: demo@
            host: test.rebex.net
            login: demo
            password: password
            set_timeout: False      # remote doesn't support: export TMOUT
            target_newline: "\r\n"  # remote host needs \r\n as line end
```

```python
import os
from moler.config import load_config
from moler.device import DeviceFactory

load_config(config=os.path.abspath("my_devices.yml"))
my_unix = DeviceFactory.get_device(name="MyMachine")           # same name -> same object
remote = DeviceFactory.get_device(name="RebexTestMachine")     # starts in the local shell (INITIAL_STATE)
```

`DeviceFactory` keeps created devices, so asking for the same name again returns the same object (you can ask for it in any module of your test suite).

Every device class has its own default **initial state** that the device enters right after creation: `UNIX_LOCAL` for `UnixLocal`, `UNIX_REMOTE` for `UnixRemote` (so by default `get_device()` already runs `ssh` for you), and so on. Use `INITIAL_STATE` in the configuration (or `initial_state=` in `get_device()`) to choose another one. Other helpers:

| Call | Purpose |
| :-- | :-- |
| `DeviceFactory.get_device(name=...)` | get (and create when needed) a configured device |
| `DeviceFactory.get_device(device_class="moler.device.unixlocal.UnixLocal")` | create a device without any configuration |
| `DeviceFactory.get_cloned_device(source_device, new_name)` | new device built like an existing one (own connection). Same as `CLONED_FROM` in configuration |
| `DeviceFactory.create_all_devices(ignore_exception=False)` | create all configured devices now (`CREATE_AT_STARTUP: True` does it while loading) |
| `DeviceFactory.get_devices_by_type(device_type)` | all created devices (`None`) or only instances of a class |
| `DeviceFactory.remove_device(name=...)` | close the device, finish its commands and events |
| `DeviceFactory.remove_all_devices()` | remove all devices (and the device configuration) |

## State machine

Every device is a state machine. A change of state is an *action on the device*: Moler runs the proper command (for example `ssh`) and waits for the new prompt.

```python
remote.goto_state(state="UNIX_REMOTE")        # the config knows HOW: ssh to test.rebex.net
ls_cmd = remote.get_cmd(cmd_name="ls", cmd_params={"options": "-l"})
remote_files = ls_cmd()

if "readme.txt" in remote_files["files"]:
    for attr, value in remote_files["files"]["readme.txt"].items():
        print(f"  {attr:<18}: {value}")

remote.goto_state(state="UNIX_LOCAL")          # and back (exit)
```

```text
  permissions       : -rw-------
  hard_links_count  : 1
  owner             : demo
  group             : users
  size_raw          : 379
  size_bytes        : 379
  date              : Sep 19  2023
  name              : readme.txt
```

The client code only says "go to the remote". **Only the configuration knows that `ssh` is used.** You can replace `ssh` with `telnet`, add a jump host or change the credentials without touching test code.

The commands you get depend on the state: `ls` from a `UnixRemote` in `UNIX_REMOTE` runs on the remote machine. A command created in one state and started in another raises `CommandWrongState`, because the shell it was meant for is not the one you are in.

### Changing state

```python
device.goto_state(state="UNIX_REMOTE",
                  timeout=-1,                  # <0: take timeouts of the commands that change state
                  rerun=0,                     # repeat the whole procedure N times before failing
                  keep_state=False,            # True: if the device is thrown out of that state, go back to it
                  send_enter_after_changed_state=False,
                  sleep_after_changed_state=0.5)
```

* When Moler can not reach the state it raises `DeviceChangeStateFailure`.
* `keep_state=True` is the way to survive an unexpected change of state (for example a dropped ssh session): Moler notices the prompt change and brings the device back to the requested state in the background.
* `goto_state_bg(state)` starts the change in a thread and returns at once. `await_goto_state(timeout=10)` waits for it.
* `device.current_state` gives the current state, `device.get_prompt()` the prompt regex of the current state.

### Several devices in parallel

Each device has its own connection, so commands on different devices run really in parallel:

```python
host = "www.google.com"
ping_cmd = my_unix.get_cmd(cmd_name="ping", cmd_params={"destination": host, "options": "-w 6"})

remote.goto_state(state="UNIX_REMOTE")
ls_cmd = remote.get_cmd(cmd_name="ls", cmd_params={"options": "-l"})

print(f"Start pinging {host} ...")
ping_cmd.start()                                  # background
print(f"Let's check readme.txt at {remote.name} while pinging {host} ...")

remote_files = ls_cmd()                           # foreground "in the meantime"
file_info = remote_files["files"]["readme.txt"]
print("readme.txt file: owner={fi[owner]}, size={fi[size_bytes]}".format(fi=file_info))

ping_stats = ping_cmd.await_done(timeout=10)      # ping -w 6 needs ~6 s, so wait longer than that
print("ping {}: packet_loss={}, time_avg={} [{}]".format(
    host, ping_stats["packet_loss"], ping_stats["time_avg"], ping_stats["time_unit"]))
```

```text
Start pinging www.google.com ...
Let's check readme.txt at RebexTestMachine while pinging www.google.com ...
readme.txt file: owner=demo, size=379
ping www.google.com: packet_loss=0, time_avg=35.251 [ms]
```

> **One connection runs one command at a time.** If you start a second command on the same device while the first is still running, Moler logs a warning and the second one waits for a free slot. Events do not take a slot: any number of them can watch the same connection at once. If you need two commands at once, use two devices (for example `CLONED_FROM`).

## Device classes

| Class (`DEVICE_CLASS`) | States | Typical use |
| :-- | :-- | :-- |
| `moler.device.unixlocal.UnixLocal` | `UNIX_LOCAL`, `UNIX_LOCAL_ROOT` | the machine your script runs on (`su` to root) |
| `moler.device.unixremote.UnixRemote` | `UNIX_LOCAL`, `UNIX_REMOTE`, `UNIX_REMOTE_ROOT`, optional `PROXY_PC` | remote machine reached via ssh/telnet, optionally via a jump host |
| `moler.device.adbremote.AdbRemote` | as `UnixRemote` + `ADB_SHELL`, `ADB_SHELL_ROOT` | Android devices via `adb shell` |
| `moler.device.atremote.AtRemote` | as `UnixRemote` + `AT_REMOTE` | modems driven with AT commands over a serial line |
| `moler.device.juniper_ex.JuniperEX` | `PROXY_PC`, `CLI`, `CONFIGURE` | Juniper EX switches |
| `moler.device.pdu_aten.PduAten` | `PROXY_PC`, `PDU` | ATEN power distribution units |
| `moler.device.scpi.Scpi` | `PROXY_PC`, `SCPI` | measurement instruments speaking SCPI |

* The `PROXY_PC` state exists only when `CONNECTION_HOPS` mention it. Without it you go straight from `UNIX_LOCAL` to the target state.
* Modules with suffix `2` or `3` (for example `unixremote3`) are earlier generations of the same devices, kept for configurations written for them. Use the names without suffix in new code.
* Every class documents its default hops and a configuration example in its docstring.
* The state names are strings, handy constants live in the classes (`UnixRemote.unix_remote == "UNIX_REMOTE"`).

### Going root

`UnixLocal` and `UnixRemote` have root states. Give the password in the configuration (the default way is `su`; `sudo` is also available as a command):

```yaml
MyMachine:
  DEVICE_CLASS: moler.device.unixlocal.UnixLocal
  CONNECTION_HOPS:
    UNIX_LOCAL:
      UNIX_LOCAL_ROOT:
        command_params:
          password: root_password
          expected_prompt: 'root@my-host.*#'
```

```python
my_unix.goto_state("UNIX_LOCAL_ROOT")
```

### AT devices

```yaml
AT_1:
  DEVICE_CLASS: moler.device.atremote.AtRemote
  CONNECTION_HOPS:
    UNIX_LOCAL:
      UNIX_REMOTE:
        execute_command: ssh
        command_params:
          expected_prompt: unix_remote_prompt
          host: host_ip
          login: login
          password: password
    UNIX_REMOTE:
      AT_REMOTE:
        execute_command: plink_serial
        command_params:
          serial_devname: COM5
```

AT commands (`get_imei`, `get_imsi`, `set_apn`, `attach`, cell-id and Quectel/Fibocom specific ones...) become available in `AT_REMOTE`.

## Removing devices

```python
DeviceFactory.remove_device(name="RebexTestMachine")      # or device.remove()
```

The device finishes its commands and events, closes its connection (if neighbours share it, the last one closes it), shuts down the Moler connection and closes its logs. It is forgotten by `DeviceFactory`: asking for the same name later builds a **new** device (its log is then named `moler.<name>_2.log`, so earlier logs are not overwritten). Use `device.register_device_removal_callback(callable)` to be told when a device goes away.

## Neighbours

Devices that logically belong together (two views on the same machine, a device and its clone...) can be linked with `LOGICAL_TOPOLOGY` or `device.add_neighbour_device(other, bidirectional=True)`. `device.get_neighbour_devices(device_type)` lists them. Removing a device also removes the links to it.

## Logging of a device

Each device writes its own log. See [Logging](logging.md) for the logs themselves, and:

```python
my_unix.disable_logging()               # use with great care: you lose the ability to investigate
my_unix.enable_logging()
my_unix.set_logging_suffix("_run42")    # moler.MyMachine_run42.log (suffix goes just before ".log")
```

## Testing a state machine

`moler.util.devices_SM.iterate_over_device_states()` walks a device across its states (many times, optionally from several threads) - a quick way to check a new `CONNECTION_HOPS` definition. The repository uses it with in-memory connections, see [`test/device`](../test/device).
