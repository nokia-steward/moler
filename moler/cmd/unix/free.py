# -*- coding: utf-8 -*-
"""
Free command module.
"""

__author__ = 'Swaraj Kumar Sahu'
__copyright__ = 'Copyright (C) 2026, Nokia'
__email__ = 'swaraj.ks07@gmail.com'

import re

from moler.cmd.unix.genericunix import GenericUnixCommand
from moler.exceptions import ParsingDone


class Free(GenericUnixCommand):
    """
    Unix command free.

    Result is a dict keyed by row name ("Mem", "Swap", "Total", ...). Each row is a dict keyed by the
    column names from the header line ("total", "used", "free", "shared", "buff/cache", "available", ...).
    Plain numbers are returned as int, human readable values (free -h) as str, e.g. "15Gi".
    """

    def __init__(self, connection, options=None, prompt=None, newline_chars=None, runner=None):
        """
        :param connection: Moler connection to device, terminal when command is executed.
        :param options: free unix command options, e.g. "-h", "-m", "-w", "-t".
        :param prompt: prompt (on system where command runs).
        :param newline_chars: Characters to split lines - list.
        :param runner: Runner to run command.
        """
        super(Free, self).__init__(connection=connection, prompt=prompt, newline_chars=newline_chars, runner=runner)
        self.options = options
        self._columns = None

    def build_command_string(self):
        """
        Builds command string from parameters passed to object.
        :return: String representation of command to send over connection to device.
        """
        cmd = "free"
        if self.options:
            cmd = f"{cmd} {self.options}"
        return cmd

    def on_new_line(self, line, is_full_line):
        """
        Parses output of command.
        :param line: Line to process, can be only part of line. New line chars are removed from line.
        :param is_full_line: True if line had new line chars, False otherwise
        :return: None
        """
        if is_full_line:
            try:
                self._parse_header(line)
                self._parse_buffers_cache(line)
                self._parse_row(line)
            except ParsingDone:
                pass
        return super(Free, self).on_new_line(line, is_full_line)

    #               total        used        free      shared  buff/cache   available
    _re_header = re.compile(r"^\s*total\s+used\s+free(\s+\S+)*\s*$")

    def _parse_header(self, line):
        """
        Parses header line with column names.
        :param line: Line from device.
        :return: None but raises ParsingDone if line matches regex.
        """
        if self._regex_helper.match_compiled(Free._re_header, line):
            self._columns = line.split()
            raise ParsingDone()

    # -/+ buffers/cache:    1560124    6502512
    _re_buffers_cache = re.compile(r"^\s*-/\+\s*buffers/cache:\s+(?P<USED>\S+)\s+(?P<FREE>\S+)\s*$")

    def _parse_buffers_cache(self, line):
        """
        Parses "-/+ buffers/cache" row printed by older procps. It has only used and free values.
        :param line: Line from device.
        :return: None but raises ParsingDone if line matches regex.
        """
        if self._columns and self._regex_helper.match_compiled(Free._re_buffers_cache, line):
            self.current_ret["-/+ buffers/cache"] = {
                "used": self._convert(self._regex_helper.group("USED")),
                "free": self._convert(self._regex_helper.group("FREE")),
            }
            raise ParsingDone()

    # Mem:        16303508     3412340     9852448      456112     3038720    12134972
    # Swap:          2.0Gi          0B       2.0Gi
    _re_row = re.compile(r"^\s*(?P<NAME>[A-Za-z]+):(?P<VALUES>(\s+\d+(\.\d+)?[A-Za-z]*)+)\s*$")

    def _parse_row(self, line):
        """
        Parses row with values, e.g. Mem, Swap, Total, Low, High.
        :param line: Line from device.
        :return: None but raises ParsingDone if line matches regex.
        """
        if self._columns and self._regex_helper.match_compiled(Free._re_row, line):
            name = self._regex_helper.group("NAME")
            values = self._regex_helper.group("VALUES").split()
            self.current_ret[name] = {column: self._convert(value) for column, value in zip(self._columns, values)}
            raise ParsingDone()

    @staticmethod
    def _convert(value):
        """
        Converts value to int if it is a plain number.
        :param value: Value from output as string.
        :return: int for plain numbers, str otherwise (e.g. "15Gi").
        """
        return int(value) if value.isdigit() else value


# -----------------------------------------------------------------------------
# Following documentation is required for library CI.
# It is used to perform command self-test.
# -----------------------------------------------------------------------------

COMMAND_OUTPUT = """
host:~ # free
               total        used        free      shared  buff/cache   available
Mem:        16303508     3412340     9852448      456112     3038720    12134972
Swap:        2097148           0     2097148
host:~ #"""

COMMAND_KWARGS = {}

COMMAND_RESULT = {
    "Mem": {
        "total": 16303508,
        "used": 3412340,
        "free": 9852448,
        "shared": 456112,
        "buff/cache": 3038720,
        "available": 12134972,
    },
    "Swap": {
        "total": 2097148,
        "used": 0,
        "free": 2097148,
    },
}

COMMAND_OUTPUT_human = """
host:~ # free -h
               total        used        free      shared  buff/cache   available
Mem:            15Gi       3.3Gi       9.4Gi       445Mi       2.9Gi        11Gi
Swap:          2.0Gi          0B       2.0Gi
host:~ #"""

COMMAND_KWARGS_human = {"options": "-h"}

COMMAND_RESULT_human = {
    "Mem": {
        "total": "15Gi",
        "used": "3.3Gi",
        "free": "9.4Gi",
        "shared": "445Mi",
        "buff/cache": "2.9Gi",
        "available": "11Gi",
    },
    "Swap": {
        "total": "2.0Gi",
        "used": "0B",
        "free": "2.0Gi",
    },
}

COMMAND_OUTPUT_wide_total = """
host:~ # free -m -w -t
               total        used        free      shared     buffers       cache   available
Mem:           15921        3332        9621         445         412        2555       11850
Swap:           2047           0        2047
Total:         17968        3332       11668
host:~ #"""

COMMAND_KWARGS_wide_total = {"options": "-m -w -t"}

COMMAND_RESULT_wide_total = {
    "Mem": {
        "total": 15921,
        "used": 3332,
        "free": 9621,
        "shared": 445,
        "buffers": 412,
        "cache": 2555,
        "available": 11850,
    },
    "Swap": {
        "total": 2047,
        "used": 0,
        "free": 2047,
    },
    "Total": {
        "total": 17968,
        "used": 3332,
        "free": 11668,
    },
}

COMMAND_OUTPUT_old_procps = """
host:~ # free
             total       used       free     shared    buffers     cached
Mem:       8062636    7724040     338596          0     216896    5947020
-/+ buffers/cache:    1560124    6502512
Swap:      8388604      20524    8368080
host:~ #"""

COMMAND_KWARGS_old_procps = {}

COMMAND_RESULT_old_procps = {
    "Mem": {
        "total": 8062636,
        "used": 7724040,
        "free": 338596,
        "shared": 0,
        "buffers": 216896,
        "cached": 5947020,
    },
    "-/+ buffers/cache": {
        "used": 1560124,
        "free": 6502512,
    },
    "Swap": {
        "total": 8388604,
        "used": 20524,
        "free": 8368080,
    },
}
