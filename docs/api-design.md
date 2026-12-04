# API design reasoning

Why do commands look the way they do? This page explains the thinking behind the API of Moler's commands and events.

[← Back to the README](../README.md)

The main goal of a command is its usage simplicity: **just run it and give me back its result**.

A command hides from its caller:

* the way it realizes "runs",
* how it gets the data of the output to be parsed,
* how it parses that data.

A command shows to its caller:

* an API to start/stop it or await its completion,
* an API to query for its result or result readiness.

A command works as [futures and promises](https://en.wikipedia.org/wiki/Futures_and_promises).

After starting, we await its result, which is the parsed output of the command, provided usually as a `dict`. Running the command and parsing its output may take some time, so until then the result computation is incomplete.

## Command as a future

* it starts some command on a device/shell over a connection
  (as a future-function starts its execution)
* it parses data incoming over such a connection
  (as a future-function does its processing)
* it stores the result of that parsing
  (as a future-function concludes in a calculation result)
* it provides means to return that result
  (as a future-function does via `return` or `yield`)
* its result is not ready "just after" calling the command
  (as it is with a future, in contrast to a function)

So a command should have a future API.

Quote from **_"Professional Python"_** by **Luke Sneeringer**:
> The Future is a standalone object. It is independent of the actual function that is running.
> It does nothing but store the state and result information.

A command differs in that it is both:

* a function-like object performing the computation,
* a future-like object storing the result of that computation.

## Command vs. connection observer

A command is just the "active version" of a connection observer.

A **connection observer** is passive: it only observes a connection for some data; data that may just asynchronously appear (alarms, reboots or anything you want). The intention is a split of responsibility: one observer looks for alarms, another one for reboots. In Moler's vocabulary a passive observer which reports occurrences is an [**event**](commands-and-events.md#events).

A **command** is active: it actively triggers some output on the connection by sending a command string over that connection. So it activates some action on the device-behind-the-connection. That action is "command" in device terminology, like `ping` on a bash console/device. It produces that "command" output, and that output is what Moler's command, as a connection observer, is looking for.

## The most well known Python futures

* [concurrent.futures.Future](https://docs.python.org/3/library/concurrent.futures.html)
* [asyncio.Future](https://docs.python.org/3/library/asyncio-task.html#future)

| API                     | concurrent.futures.Future                   | asyncio.Future                                      |
| :---------------------- | :------------------------------------------ | :-------------------------------------------------- |
| storing result          | :white_check_mark: `set_result()`           | :white_check_mark: `set_result()`                   |
| result retrieval        | :white_check_mark: `result()`               | :white_check_mark: `result()`                       |
| storing failure cause   | :white_check_mark: `set_exception()`        | :white_check_mark: `set_exception()`                |
| failure cause retrieval | :white_check_mark: `exception()`            | :white_check_mark: `exception()`                    |
| stopping                | :white_check_mark: `cancel()`               | :white_check_mark: `cancel()`                       |
| check if stopped        | :white_check_mark: `cancelled()`            | :white_check_mark: `cancelled()`                    |
| check if running        | :white_check_mark: `running()`              | :no_entry_sign: `(but AbstractEventLoop.running())` |
| check if completed      | :white_check_mark: `done()`                 | :white_check_mark: `done()`                         |
| subscribe completion    | :white_check_mark: `add_done_callback()`    | :white_check_mark: `add_done_callback()`            |
| unsubscribe completion  | :no_entry_sign:                             | :white_check_mark: `remove_done_callback()`         |

Starting a callable to be run "as a future" is done by entities external to the future object:

| API              | concurrent.futures<br>start via Executor objects (thread/proc) | asyncio<br>start via module-lvl functions or ev-loop |
| ---------------- | ---------------------------------------- | ---------------------------------------------- |
| start callable   | submit(fn, *args, **kwargs)<br>Schedules callable to be executed as<br>fn(*args **kwargs) -> Future | ensure_future(coro_or_future) -> Task<br>future = run_coroutine_threadsafe(coro, loop) |
| start same callable<br>on data iterator | map(fn, *iterables, timeout) -> iterator | join_future = asyncio.gather(*map(f, iterable))<br>loop.run_until_complete(join_future)|

Awaiting completion of a future is done by entities external to the future object:

| API               | concurrent.futures<br>awaiting by module level functions | asyncio<br>awaiting by module-lvl functions or ev-loop |
| ----------------- | ------------------------------------------ | -------------------------------------------- |
| await completion  |  done, not_done = wait(futures, timeout) -> futures | done, not_done = await wait(futures)<br>results = await gather(futures)<br>result = await future<br>result = await coroutine<br>result = await wait_for(future, timeout)<br>loop.run_until_complete(future) -> blocking run |
| process as they<br>complete | for done in as_completed(futures, timeout) -> futures | for done in as_completed(futures, timeout) -> futures |

## Fundamental difference of a command

Contrary to **concurrent.futures** and **asyncio** we don't want a command to be run by some external entity. We want it to be self-executable for usage simplicity. We want to take a command and just say to it:

* **"run"** or **"run in background"**
* and not **"Hi, external runner, would you run/run-background that command for me"**

## The designed API

1. Create the command object. Usually the device does it for you:

   ```python
   command = my_unix.get_cmd("ping", {"destination": "localhost"})
   ```

2. Run it synchronously/blocking and get the result in one shot. It behaves like a function call since a command is callable.

   Run-as-callable gives a big advantage since it fits well into the Python ecosystem:

   ```python
   result = command()
   ```

   function example - results for many machines:

   ```python
   results = [ping_cmd() for ping_cmd in ping_cmds_of_all_machines_to_validate_reachability]
   ```

3. Run it asynchronously/non-blocking:

   ```python
   command_as_future = command.start()      # returns the command itself
   ```

4. Shift from background to foreground.

   The **asyncio** variant looks like:

   ```python
   result = await future
   done_futures, pending = await asyncio.wait(futures)
   result = await asyncio.wait_for(future, 60.0)
   ```

   and the **concurrent.futures** variant looks like:

   ```python
   done_futures, pending = wait(futures)
   ```

   Moler's API maps to the above well-known APIs:

   ```python
   result = command.await_done(timeout)
   ```

   * it is "internal" to the command: "Hi command, that is what I want from you" (the above APIs say "Hi you there, that is what I want you to do with the command"),
   * it directly (Zen of Python) shows what we are awaiting for,
   * the wait is always bounded: when you give no `timeout`, the timeout of the command applies (20 seconds by default). We don't expect endless execution of a command: the user must know the worst-case time to await its completion.

   With the asyncio runner the command can also be awaited the asyncio way (`await command`), see [Connections](connections.md#concurrency-variants).

## Where the layers are

The same design runs through the whole library, from the lowest piece to the highest. See [Layers of usage](connections.md#layers-of-usage).

![Moler concurrency variants](../images/concurrency_variants.png)
![Moler external IO variants](../images/ext_IO_variants.png)
![Moler connection as dispatcher](../images/moler_connection_as_dispatcher.png)
