# Logging

Logging is one of Moler's main features: **everything that happens on the connections of your test is logged automatically**, and the logs are split so that you can find the cause of a problem fast.

[← Back to the README](../README.md)

## Which logs are written

Enable the logs with a `LOGGER` section in the configuration (see [Configuration](configuration.md#logger)):

```yaml
LOGGER:
  PATH: ./logs
  DATE_FORMAT: "%H:%M:%S"
```

| File | Content |
| :-- | :-- |
| `moler.log` | **High level story** of the whole run: devices opened, states changed, commands and events started and finished. Data on connections is *not* here. Also the versions of Python, OS and the installed packages. |
| `moler.<device>.log` | **One log per device**: what was sent (`>`), what was received (`<`), state changes, commands and events of that device. |
| `moler.threads.log` | Threads tracked by Moler (switch off with `MOLER_DEBUG_THREADS=False`) |
| `moler.debug.log` | Only with `DEBUG_LEVEL: DEBUG` or `TRACE`: library internals with thread names and code locations. For troubleshooting Moler itself. |
| `moler.<device>.raw.log`, `moler.<device>.raw.trace.log` | Only with `RAW_LOG: True` (the `trace` one also with `DEBUG_LEVEL: TRACE`): unprocessed data of the connection. |

Let's run a local `ping` in the background while listing a file on a remote host (the script is the one from [Devices](devices.md#several-devices-in-parallel)). `moler.log` shows the activity of both devices from a high level view:

```log
11:37:29.175 INFO         MyMachine           |Connection to: 'MyMachine' has been opened.
11:37:29.175 INFO         MyMachine           |Changed state from 'NOT_CONNECTED' into 'UNIX_LOCAL'.
11:37:29.838 INFO         MyMachine           |Event 'moler.events.unix.wait4prompts.Wait4prompts(id:7c13ca27c2f0)' started, remaining 3075839999.996 [sec], already passed 0.004 [sec]
11:37:34.310 INFO         RebexTestMachine    |Connection to: 'RebexTestMachine' has been opened.
11:37:34.310 INFO         RebexTestMachine    |Changed state from 'NOT_CONNECTED' into 'UNIX_LOCAL'.
11:37:34.547 INFO         RebexTestMachine    |Command moler.cmd.unix.ssh.Ssh("TERM=xterm-mono ssh -l demo ... test.rebex.net", id:7c13ca27cec0, prompt_regex:r'^moler_bash#', ...) started, remaining 89.990 [sec], already passed 0.010 [sec]
11:37:35.484 INFO         RebexTestMachine    |Changed state from 'UNIX_LOCAL' into 'UNIX_REMOTE'.
11:37:35.625 INFO         RebexTestMachine    |Command moler.cmd.unix.ssh.Ssh(id:7c13ca27cec0) finished, remaining 88.918 [sec], already passed 1.082 [sec]
11:37:36.133 INFO         MyMachine           |Command moler.cmd.unix.ping.Ping("ping localhost -c 4", id:7c13ca27c6e0, prompt_regex:r'^moler_bash#') started, remaining 19.997 [sec], already passed 0.003 [sec]
11:37:36.152 INFO         RebexTestMachine    |Command moler.cmd.unix.ls.Ls("ls -l", id:7c13ca27cd70, prompt_regex:r'demo@') started, remaining 19.983 [sec], already passed 0.017 [sec]
11:37:36.207 INFO         RebexTestMachine    |Command moler.cmd.unix.ls.Ls(id:7c13ca27cd70) finished, remaining 19.927 [sec], already passed 0.073 [sec]
```

Notice that the `ls` finished while `ping` was still running - they work in parallel on two devices.

If you want to see in detail what has happened on a device, open its log. `moler.RebexTestMachine.log` (`>` is data sent to the device, `<` is data received from it):

```log
11:37:34.547 >|TERM=xterm-mono ssh -l demo -o ServerAliveInterval=7 -o ServerAliveCountMax=2 test.rebex.net

11:37:35.435 <|Welcome to test.rebex.net! See https://test.rebex.net/ for more information.

11:37:35.483 <|(demo@test.rebex.net) Password:
11:37:35.484  |Changed state from 'UNIX_LOCAL' into 'UNIX_REMOTE'.
11:37:35.486 >|**********                       <- the password is hidden by Moler
11:37:35.621 <|For a list of supported commands, type 'help'.
              |demo@test:/$
11:37:35.625  |Command moler.cmd.unix.ssh.Ssh(id:7c13ca27cec0) finished, remaining 88.918 [sec], already passed 1.082 [sec]
11:37:36.152  |Command moler.cmd.unix.ls.Ls("ls -l", id:7c13ca27cd70, prompt_regex:r'demo@') started, ...
11:37:36.152 >|ls -l

11:37:36.193 <|ls -l
              |drwx------ 2 demo users          0 Mar 31  2023 .
              |drwx------ 2 demo users          0 Mar 31  2023 ..
              |drwx------ 2 demo users          0 Mar 31  2023 pub
              |-rw------- 1 demo users        379 Sep 19  2023 readme.txt
              |demo@test:/$
11:37:36.207  |Command moler.cmd.unix.ls.Ls(id:7c13ca27cd70) finished, ...
```

and `moler.MyMachine.log`:

```log
11:37:36.134 >|ping localhost -c 4

11:37:36.151 <|PING localhost (127.0.0.1) 56(84) bytes of data.

11:37:36.185 <|64 bytes from localhost (127.0.0.1): icmp_seq=1 ttl=64 time=1.35 ms

11:37:37.185 <|64 bytes from localhost (127.0.0.1): icmp_seq=2 ttl=64 time=0.062 ms
...
11:37:39.239 <|64 bytes from localhost (127.0.0.1): icmp_seq=4 ttl=64 time=0.064 ms
              |
              |--- localhost ping statistics ---
              |4 packets transmitted, 4 received, 0% packet loss, time 3057ms
              |rtt min/avg/max/mdev = 0.062/0.386/1.351/0.557 ms
              |moler_bash#
```

(The excerpts are shortened. The `id:` values and timestamps will differ in your logs.)

## Logs on the console

```yaml
LOGGER:
  PATH: ./logs
  CONSOLE_LOGS:
    - moler               # the main log
    - moler.MyMachine     # log of device MyMachine
```

## Splitting the logs (rotation)

Long runs produce big logs. Moler can split them by **size** or by **time**.

By size, here 5 MB (5242880 bytes), keeping at most 999 files:

```yaml
LOGGER:
  PATH: ./logs
  DATE_FORMAT: "%H:%M:%S"
  LOG_ROTATION:
    KIND: size
    INTERVAL: 5242880
    BACKUP_COUNT: 999       # default value
```

By time, here every 30 minutes (1800 seconds):

```yaml
LOGGER:
  PATH: ./logs
  DATE_FORMAT: "%H:%M:%S"
  LOG_ROTATION:
    KIND: time
    INTERVAL: 1800
    BACKUP_COUNT: 999       # default value
```

### Compression

To save space Moler can compress rotated logs with an external tool:

```yaml
LOGGER:
  PATH: ./logs
  LOG_ROTATION:
    KIND: size
    INTERVAL: 5242880
    BACKUP_COUNT: 999
    COMPRESS_AFTER_ROTATION: True                           # default is False
    COMPRESS_COMMAND: "zip -9mq {compressed} {log_input}"   # default value
    COMPRESSED_FILE_EXTENSION: ".zip"                       # default value
```

`{log_input}` is replaced with the rotated file and `{compressed}` with the name of the archive. The command is split into arguments (like a shell does) but it is **not run through a shell**, so redirections and pipes do not work. The tool (`zip` by default) must be installed on your machine.

## Control from your script

Disable logging of a device. **Use it very carefully**: investigating any issue may be impossible without the full logs.

```python
from moler.device import DeviceFactory

my_unix = DeviceFactory.get_device(name="MyMachine")
my_unix.disable_logging()     # stop logging on the device
my_unix.enable_logging()      # and bring it back
```

Add a suffix to log file names, for all logs or for one device only. The suffix is put just before `.log`:

```python
from moler.config.loggers import change_logging_suffix

change_logging_suffix("_run1")       # moler_run1.log, moler.MyMachine_run1.log, ...
change_logging_suffix(None)          # back to the plain names

my_unix.set_logging_suffix("_dev")   # only moler.MyMachine_dev.log
my_unix.set_logging_suffix(None)
```

> Suffixes can not be changed while the log rotation is configured. Moler writes a note about it to `moler.log` and keeps the names.

Move the logs to another directory while the script runs (for example one directory per test case):

```python
from moler.config import reconfigure_logging_path

reconfigure_logging_path("./logs/test_case_2")
```

Add your own lines to the main log (they are also useful to mark the steps of a test):

```python
from moler.util.moler_test import MolerTest

MolerTest.info("Starting phase 2", dump={"cells": 3})
MolerTest.warning("Retrying...")
```
