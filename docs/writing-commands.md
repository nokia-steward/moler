# Writing your own command or event

Moler's commands are small classes. If a command you need is not in [`moler/cmd`](../moler/cmd), writing it takes a few minutes, and **all commands follow the same pattern**, so the next person will understand yours.

[← Back to the README](../README.md)

## A command in four steps

Let's wrap `nproc` (number of CPUs). The output on the device looks like:

```text
host:~ # nproc
22
host:~ #
```

```python
import re

from moler.cmd.unix.genericunix import GenericUnixCommand
from moler.exceptions import ParsingDone


class Nproc(GenericUnixCommand):
    """Run `nproc` and return the number of CPUs."""

    def __init__(self, connection, prompt=None, newline_chars=None, runner=None):
        super().__init__(connection=connection, prompt=prompt,
                         newline_chars=newline_chars, runner=runner)

    def build_command_string(self):                          # 1. what to send
        return "nproc"

    def on_new_line(self, line, is_full_line):               # 2. what to do with every line of output
        if is_full_line:
            try:
                self._parse_number(line)
            except ParsingDone:
                pass
        return super().on_new_line(line, is_full_line)       #    base class detects the prompt = end of command

    _re_number = re.compile(r"^(?P<NUM>\d+)\s*$")

    def _parse_number(self, line):                           # 3. parse and fill the result
        if self._regex_helper.search_compiled(Nproc._re_number, line):
            self.current_ret["cpus"] = int(self._regex_helper.group("NUM"))
            raise ParsingDone                                #    "this line is consumed"
```

Step 4 is to run it:

```python
nproc = Nproc(connection=my_unix.io_connection.moler_connection, prompt=my_unix.get_prompt())
print(nproc(timeout=5))          # {'cpus': 22}
```

How it works:

* Base classes (`GenericUnixCommand` for Unix-like shells, `CommandTextualGeneric` for any textual device) send `build_command_string()`, swallow the echo of the command, feed `on_new_line()` with the lines of output, and finish the command when the prompt shows up.
* `self.current_ret` is the result "as it grows". When the command finishes it becomes the result of `cmd()` / `await_done()`.
* `self._regex_helper` is a convenience wrapper over `re` (`search_compiled`, `match_compiled`, `group`) and `ParsingDone` is a way to say "no more parsing of this line".
* Failure indications such as `No such file or directory` are handled by the base class (see [Commands and events](commands-and-events.md#failures)).
* Parameters of your command are plain constructor arguments: add them to `__init__`, use them in `build_command_string()`, and users pass them with `cmd_params={...}`.

> A device finds commands by scanning the packages of the device (for example `moler.cmd.unix`) and names them by the class name (`IpAddr` → `ip_addr`). A command that lives in **your** module is created by hand as above; a command added to Moler's `moler/cmd/unix/<name>.py` is also available as `my_unix.get_cmd("<name>")`.

## Document and test it at once

Every command module of Moler ends with an example of the output and of the expected result. These are used as the unit test of the parser **and** as documentation:

```python
COMMAND_OUTPUT = """
host:~ # nproc
22
host:~ #"""

COMMAND_KWARGS = {}

COMMAND_RESULT = {
    "cpus": 22
}
```

* Names are fixed: `COMMAND_OUTPUT`, `COMMAND_KWARGS` (constructor arguments), `COMMAND_RESULT`.
* Need more than one case? Add a suffix to all three: `COMMAND_OUTPUT_with_option`, `COMMAND_KWARGS_with_option`, `COMMAND_RESULT_with_option`.
* The same for events: `EVENT_OUTPUT`, `EVENT_KWARGS`, `EVENT_RESULT`.

Moler runs these examples for **every** command and event ([`test/test_cmds_events_doc.py`](../test/test_cmds_events_doc.py)). You can run the check yourself on a directory (an absolute path to `moler/cmd` or `moler/events`):

```bash
python -m moler.util.cmds_events_doc -c "$PWD/moler/events"
# ...
# All of 20 processed events have correct documentation
```

A missing or wrong example is reported with the name of the command.

## Testing with a fake device

Besides the documentation example, write a normal test in `test/cmd/unix/test_cmd_<name>.py`. The repository has the fixture `buffer_connection` (an in-memory connection) so you can play the device:

```python
def test_calling_nproc_returns_result(buffer_connection):
    from moler.cmd.unix.nproc import Nproc
    buffer_connection.remote_inject_response(["host:~ # nproc\n22\nhost:~ #"])
    nproc_cmd = Nproc(connection=buffer_connection.moler_connection)
    assert nproc_cmd() == {"cpus": 22}
```

Outside of the repository use the `memory` connection directly, see [Connections](connections.md#testing-without-a-device-memory-connection).

## An event in three lines

Events based on a regular expression only need the patterns:

```python
import re
from moler.events.unix.genericunix_lineevent import GenericUnixLineEvent


class LinkDown(GenericUnixLineEvent):
    _re_detect = re.compile(r"link (?P<IFACE>\w+) is down")

    def __init__(self, connection, till_occurs_times=-1, runner=None):
        super().__init__(connection=connection, runner=runner, till_occurs_times=till_occurs_times,
                         detect_patterns=[LinkDown._re_detect], match="any")
```

```python
link_down = LinkDown(connection=my_unix.io_connection.moler_connection, till_occurs_times=1)
link_down.start(timeout=60)
...
occurrences = link_down.await_done(timeout=60)
# [{'line': 'kernel: link eth0 is down', 'named_groups': {'IFACE': 'eth0'}, 'groups': ('eth0',), 'matched': 'link eth0 is down', 'time': datetime(...)}]
```

`match="any"` fires on a line that matches any of the patterns, `"all"` when all patterns were seen, `"sequence"` when they were seen in the given order.

## Contributing to Moler

1. Fork, clone and install the test dependencies:

   ```bash
   pip install -Ur requirements/test.txt
   ```
2. Add the module (`moler/cmd/unix/nproc.py`), the test (`test/cmd/unix/test_cmd_nproc.py`) and make sure the documentation example is there.
3. Run the tests. The whole suite includes integration tests that need local ssh users (the CI creates them, see [`.github/workflows/ci.yaml`](../.github/workflows/ci.yaml)), so while developing run what you touched:

   ```bash
   python -m pytest -vvvsss test/cmd/unix/test_cmd_nproc.py test/test_cmds_events_doc.py
   ```
4. Check the style the way CI does:

   ```bash
   pycodestyle --statistics --count moler
   pylint moler --rcfile=./pylint.cfg
   flake8 moler --count --select=E9,F63,F7,F82 --show-source --statistics
   ```
5. CI requires **100% test coverage of `moler/cmd` and `moler/events`**, and 91% overall.
6. Add a line to [`CHANGELOG.md`](../CHANGELOG.md) if the change is visible to users.
