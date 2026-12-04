# Configuration reference

Moler is configured with one `dict`, usually kept in a YAML file. Everything is optional: you may use only the parts you need, or skip configuration completely and build objects in code (see [Connections](connections.md#reuse-freedom)).

[← Back to the README](../README.md)

## Loading

```python
import os
from moler.config import load_config

load_config(config=os.path.abspath("my_devices.yml"))        # YAML file - absolute path required
load_config(config={"DEVICES": {...}})                       # python dict
load_config(from_env_var="MOLER_CONFIG")                     # path of the YAML file is in the env variable
```

Rules worth knowing:

* A file path **must be absolute**, otherwise `MolerException` is raised.
* Calling `load_config()` again with the same content does nothing. Calling it with a different content only **adds new devices** (logger and connection settings are applied by the first call).
* `moler.config.clear()` forgets the loaded configuration together with the connection and device definitions (mostly useful in tests). It does **not** touch the logger settings or devices that already exist (use `DeviceFactory.remove_all_devices()` for those). It also drops the default connection variants, so after `clear()` pass `variant=` to `get_connection()` or set it again with `moler.config.connections.set_default_variant()`.

## Top level sections

```yaml
LOGGER: ...             # where and how to log
NAMED_CONNECTIONS: ...  # connections that you can ask for by name
IO_TYPES: ...           # default implementation variants of connections
DEVICES: ...            # devices, their states and how to reach them
```

## `LOGGER`

```yaml
LOGGER:
  PATH: ./logs                  # directory for logs (default: current directory)
  DATE_FORMAT: "%H:%M:%S"       # strftime format of timestamps (default: "%d %H:%M:%S")
  MODE: append                  # "append" (default, also "a") or "write" ("w") - how log files are opened
  RAW_LOG: True                 # also write <device>.raw.log with unprocessed data from connections
  DEBUG_LEVEL: TRACE            # TRACE or DEBUG: create moler.debug.log (very verbose, for troubleshooting)
  ERROR_LOG_STACK: False        # True: log the whole call stack on errors, False: the last function only
  CONSOLE_LOGS:                 # loggers that should be also printed on stdout
    - moler
    - moler.MyMachine
  LOG_ROTATION:                 # see Logging
    KIND: size                  # "size" or "time"
    INTERVAL: 5242880           # bytes for "size", seconds for "time"
    BACKUP_COUNT: 999
    COMPRESS_AFTER_ROTATION: False
    COMPRESS_COMMAND: "zip -9mq {compressed} {log_input}"
    COMPRESSED_FILE_EXTENSION: ".zip"
```

* `DEBUG_LEVEL` can be also given by the environment variable `MOLER_DEBUG_LEVEL` (`TRACE` or `DEBUG`) for a quick, temporary change without touching the file.
* Putting `KIND`, `INTERVAL` or `BACKUP_COUNT` directly under `LOGGER` still works but prints a warning: move them to `LOG_ROTATION`.
* Log rotation, compression and suffixes are described in [Logging](logging.md).

## `NAMED_CONNECTIONS` and `IO_TYPES`

Give a meaningful name to a connection specification and get it later by that name:

```yaml
NAMED_CONNECTIONS:
  www_svr1:
    io_type: tcp
    host: 10.20.30.41
    port: 80
  www_svr2:
    io_type: tcp
    host: 10.20.30.42
    port: 80

IO_TYPES:
  default_variant:
    tcp: threaded          # which implementation to use when none is requested
```

```python
from moler.connection_factory import get_connection
conn = get_connection(name="www_svr1")
```

The keys other than `io_type` are passed to the constructor of the given connection type. Types and variants are listed in [Connections](connections.md#built-in-connections).

## `DEVICES`

```yaml
DEVICES:
  DEFAULT_CONNECTION:             # connection used by devices that do not state their own
    CONNECTION_DESC:
      io_type: terminal
      variant: threaded

  CREATE_AT_STARTUP: False        # True: create all devices right in load_config()

  LOGICAL_TOPOLOGY:               # optional: neighbours (the relation is bidirectional)
    MyMachine: [MyMachineClone]   # device.get_neighbour_devices(None) of each returns the other one

  MyMachine:                      # device name - you ask for it with DeviceFactory.get_device(name=...)
    DEVICE_CLASS: moler.device.unixlocal.UnixLocal
    CONNECTION_DESC:              # optional, overrides DEFAULT_CONNECTION; extra keys go to the connection constructor
      io_type: terminal
      variant: threaded
    CONNECTION_HOPS: {...}        # state transitions, see below
    INITIAL_STATE: UNIX_LOCAL     # optional: state to enter after creation (default depends on device class)
    LAZY_CMDS_EVENTS: False       # True: import commands/events when first used (faster start of a big device)
    ADDITIONAL_PARAMS: {...}      # optional: passed to the device class constructor

  MyMachineClone:
    CLONED_FROM: MyMachine        # new device built the same way (and its own connection)
    INITIAL_STATE: UNIX_LOCAL     # CLONED_FROM devices may also use INITIAL_STATE,
    LAZY_CMDS_EVENTS: False       # LAZY_CMDS_EVENTS and ADDITIONAL_PARAMS
```

### `CONNECTION_HOPS`

`CONNECTION_HOPS` tells the device **how to go from one state to another**: *from state* → *to state* → *which command to run with which parameters*.

```yaml
RebexTestMachine:
  DEVICE_CLASS: moler.device.unixremote.UnixRemote
  CONNECTION_HOPS:
    UNIX_LOCAL:                    # from state
      UNIX_REMOTE:                 # to state
        execute_command: ssh       # via command
        command_params:            # with parameters
          expected_prompt: demo@
          host: test.rebex.net
          login: demo
          password: password
          set_timeout: False       # this server doesn't support: export TMOUT
          target_newline: "\r\n"   # line ending of the remote host
```

* Only the hops you want to change have to be given; the device class brings defaults (`ssh` to go to a remote, `exit` to come back, `su`/`sudo` for root states...).
* Required parameters (typically `host`, `login`, `password`, `expected_prompt`) are checked when the device is created. A missing one raises `DeviceFailure` with a description of what is wrong.
* States and their defaults are described per device class in [Devices](devices.md#device-classes).

## Environment variables

| Variable | Effect |
| :-- | :-- |
| `MOLER_DEBUG_LEVEL` | `TRACE` or `DEBUG`: same as `LOGGER: DEBUG_LEVEL` |
| `MOLER_DEBUG_THREADS` | Default `True`: write `moler.threads.log` and dump the stacks of threads that stay alive. Set to `False` to disable. |

## Configuring from Python

Each part of the file has a Python equivalent:

```python
from moler.config import connections, devices, loggers

connections.define_connection("www_svr1", "tcp", host="10.20.30.41", port=80)
connections.set_default_variant("tcp", "threaded")
devices.set_default_connection(io_type="terminal", variant="threaded")
loggers.set_logging_path("./logs")
```

You may also skip the configuration and create a device directly:

```python
from moler.device import DeviceFactory

unix = DeviceFactory.get_device(device_class="moler.device.unixlocal.UnixLocal")
```
