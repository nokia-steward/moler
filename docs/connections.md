# Connections and IO variants

Moler is **IO-agnostic**: observers (commands and events) do not know whether the data comes from a terminal, an SSH session, a TCP socket or a memory buffer. Two thin layers make this possible:

```text
 observer (command/event) <--- Moler connection ---> external IO (terminal, ssh, tcp, memory, ...)
        str in / str out        encode/decode             bytes (or str) in / out
                                dispatch to all observers
```

* **External IO connection** (`moler.io.*`): really talks to the world. Every one has a `moler_connection` attribute, and can be opened/closed (it is a context manager).
* **Moler connection** (for example `moler.moler_connection_for_single_thread_runner`, `moler.threaded_moler_connection`): encodes and decodes data, strips terminal control codes and **dispatches received data to all subscribed observers**. Sending goes the other way. By default Moler uses `MolerConnectionForSingleThreadRunner` (fewer threads than the older threaded connection).
* **Runner**: the machinery that lets an observer run in the background (threads, asyncio, ...).

[← Back to the README](../README.md)

## Getting a connection

```python
from moler.connection_factory import get_connection

terminal = get_connection(io_type="terminal", variant="threaded")      # by type and variant
conn_1 = get_connection(name="www_svr1")                               # by name (see Configuration)

with terminal.open():                                                  # opens now, closes at the end
    terminal.moler_connection.send("echo hello\n")
```

You usually do not need that, because a [device](devices.md) creates and owns its connection. Use `get_connection()` when you want to work *below* devices.

## Built-in connections

| `io_type` | Variants | Class | Notes |
| :-- | :-- | :-- | :-- |
| `terminal` | `threaded` (default), `multi-threaded`, `single-threaded`, `asyncio`, `asyncio-in-thread` | `moler.io.raw.terminal_no_fork.ThreadedTerminalNoFork` (and `moler.io.asyncio.terminal`) | local bash in a pseudo terminal; Unix-like systems only |
| `terminal_no_fork` | `threaded`, `multi-threaded`, `single-threaded` | `ThreadedTerminalNoFork` | the same as `terminal` threaded variants |
| `terminal_fork` | `threaded`, `multi-threaded`, `single-threaded` | `moler.io.raw.terminal.ThreadedTerminal` | **deprecated** (uses `forkpty`), kept for compatibility |
| `sshshell` | `threaded` (default) | `moler.io.raw.sshshell.ThreadedSshShell` | interactive shell over SSH (Paramiko); works also on Windows. Parameters: `host`, `port=22`, `username` / `login`, `password`, or `reuse_ssh_of_shell=<other sshshell>` |
| `tcp` | `threaded`, `asyncio`, `asyncio-in-thread` | `moler.io.raw.tcp.ThreadedTcp`, `moler.io.asyncio.tcp` | parameters: `host='localhost'`, `port` |
| `memory` | `threaded` | `moler.io.raw.memory.ThreadedFifoBuffer` | in-memory FIFO; ideal for tests, see below |

* A variant is selected by the `variant` argument, or taken from `IO_TYPES: default_variant:` in the configuration. Defaults are set for `terminal` and `sshshell` only; for `tcp` you must pass a variant or configure one.
* `terminal` **no longer forks**: since Moler 4.9.0 the default terminal is the no-fork implementation. The old `ThreadedTerminal` warns about deprecation.
* On Windows there is no `terminal`; use `sshshell` (or `tcp`).
* The type of connection used by devices comes from `DEVICES: DEFAULT_CONNECTION` or per device `CONNECTION_DESC`; any extra keys there are passed to the connection constructor:

```yaml
DEVICES:
  RemoteViaSshShell:
    DEVICE_CLASS: moler.device.unixremote.UnixRemote
    CONNECTION_DESC:
      io_type: sshshell
      variant: threaded
      host: 10.0.0.5
      username: tester
      password: secret
```

### Adding your own connection type

```python
from moler.connection_factory import ConnectionFactory, get_connection

def my_serial_connection(port, baudrate=115200, name=None):
    ...                                   # build external-IO connection with its moler_connection
    return io_conn

ConnectionFactory.register_construction(io_type="serial", variant="threaded", constructor=my_serial_connection)
serial = get_connection(io_type="serial", variant="threaded", port="/dev/ttyUSB0")
```

The only requirements for an external IO class: keep the Moler connection in `self.moler_connection`, plug its output (`moler_connection.how2send = self.send`) and forward received data to `moler_connection.data_received(data)`. See [`moler/io/raw/memory.py`](../moler/io/raw/memory.py) for the smallest example.

## Reuse freedom

The library gives you the freedom to choose which part you want to reuse. We are fans of "take what you need only".

* Configure with a file or by Python calls:

  ```python
  from moler.config import load_config
  load_config(config={"DEVICES": {"MyMachine": {"DEVICE_CLASS": "moler.device.unixlocal.UnixLocal"}}})
  ```
* Use devices, or create commands manually and give them a connection:

  ```python
  import time
  from moler.cmd.unix.ping import Ping
  from moler.connection_factory import get_connection

  host = "localhost"
  terminal = get_connection(io_type="terminal", variant="threaded")
  with terminal.open():
      ping_cmd = Ping(connection=terminal.moler_connection, destination=host, options="-c 4")
      ping_cmd.start()
      time.sleep(1)                       # do other stuff while pinging
      stats = ping_cmd.await_done(timeout=10)
      print(f"ping {host}: packet_loss={stats['packet_loss']}, time_avg={stats['time_avg']} [{stats['time_unit']}]")
  ```
* Take a connection, or build it yourself:

  ```python
  from moler.threaded_moler_connection import ThreadedMolerConnection
  from moler.io.raw.terminal_no_fork import ThreadedTerminalNoFork

  terminal = ThreadedTerminalNoFork(moler_connection=ThreadedMolerConnection())
  ```
* Install your own implementation in place of the default one, per connection type and variant (see above).

## Testing without a device: memory connection

The `memory` connection lets you play the device yourself. It is how Moler tests all of its commands:

```python
from moler.cmd.unix.whoami import Whoami
from moler.connection_factory import get_connection

conn = get_connection(io_type="memory", variant="threaded", echo=False)
with conn.open():
    cmd = Whoami(connection=conn.moler_connection, prompt=r"host:~ #")
    cmd.start(timeout=5)
    conn.inject([b"whoami\n", b"ute\n", b"host:~ # "])     # what the "device" answers
    print(cmd.await_done(timeout=5))                        # {'USER': 'ute'}
```

## Concurrency variants

Which concurrency machinery drives the observers is a **configuration** matter, not a code matter:

| Variant | Runner / connection | Use when |
| :-- | :-- | :-- |
| `threaded` (default) | thread based | ordinary scripts and test suites |
| `asyncio` | observers are awaited in an asyncio loop | your code is `async def` |
| `asyncio-in-thread` | asyncio loop in a helper thread, synchronous API outside | synchronous code, asyncio IO |

```python
import asyncio
from moler.connection_factory import get_connection
from moler.runner_factory import get_runner

conn = get_connection(name="www_svr1", variant="asyncio")
# MyObserver: any ConnectionObserver, see examples/layer_3/asyncio
detector = MyObserver(connection=conn.moler_connection, runner=get_runner(variant="asyncio"))
detector.start()
async with conn:
    result = await asyncio.wait_for(detector, timeout=10)
```

> With the default (threaded) setup call `cmd()` / `cmd.await_done()`. `await cmd` needs the asyncio runner.

## Layers of usage

You can enter Moler on the level that suits you. Each level has runnable examples in [`examples`](../examples):

| Layer | You glue... | Example directory |
| :-- | :-- | :-- |
| 1 | everything by hand: observer, Moler connection, IO data feeding, status polling | [`examples/layer_1`](../examples/layer_1) (threaded, asyncio, curio, twisted) |
| 2 | external IO + observer with its own runner (can be started and awaited) | [`examples/layer_2`](../examples/layer_2) |
| 3 | connections and variants come from configuration and factories | [`examples/layer_3`](../examples/layer_3) |
| 4 | devices: state machines, ready commands and events, logging | [`examples/command`](../examples/command), the rest of this documentation |

![layer 1](../images/moler_layer1.png)
![layer 2](../images/moler_layer2.png)
![layer 3](../images/moler_layer3.png)
![layer 4](../images/moler_layer4.png)
