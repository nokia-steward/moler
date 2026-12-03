# -*- coding: utf-8 -*-
"""
Testing of free command.
"""

__author__ = 'Swaraj Kumar Sahu'
__copyright__ = 'Copyright (C) 2026, Nokia'
__email__ = 'swaraj.ks07@gmail.com'

import pytest

from moler.cmd.unix.free import Free


def test_calling_free_returns_result_parsed_from_command_output(buffer_connection, command_output_and_expected_result):
    command_output, expected_result = command_output_and_expected_result
    buffer_connection.remote_inject_response([command_output])
    free_cmd = Free(connection=buffer_connection.moler_connection)
    result = free_cmd()
    assert result == expected_result


def test_free_ignores_rows_before_header(buffer_connection):
    command_output = """
host:~ # free
Stray:        100     200     300
               total        used        free
Swap:        2097148           0     2097148
host:~ #"""
    buffer_connection.remote_inject_response([command_output])
    free_cmd = Free(connection=buffer_connection.moler_connection)
    assert free_cmd() == {"Swap": {"total": 2097148, "used": 0, "free": 2097148}}


@pytest.mark.parametrize("options, expected", [
    (None, "free"),
    ("-h", "free -h"),
    ("-m -w -t", "free -m -w -t"),
])
def test_free_builds_command_string(buffer_connection, options, expected):
    free_cmd = Free(connection=buffer_connection.moler_connection, options=options)
    assert free_cmd.command_string == expected


# --------------------------- resources


@pytest.fixture
def command_output_and_expected_result():
    data = """
user@server:~/work$ free
               total        used        free      shared  buff/cache   available
Mem:         8023944     2100212     3871984      212040     2051748     5435736
Swap:              0           0           0
user@server:~/work$"""
    result = {
        "Mem": {
            "total": 8023944,
            "used": 2100212,
            "free": 3871984,
            "shared": 212040,
            "buff/cache": 2051748,
            "available": 5435736,
        },
        "Swap": {
            "total": 0,
            "used": 0,
            "free": 0,
        },
    }
    return data, result
