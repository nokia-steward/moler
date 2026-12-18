# -*- coding: utf-8 -*-
"""
Userdel test module.
"""

__author__ = 'Agnieszka Bylica'
__copyright__ = 'Copyright (C) 2018-2026, Nokia'
__email__ = 'agnieszka.bylica@nokia.com'


import pytest

from moler.exceptions import CommandFailure
from moler.cmd.unix.userdel import Userdel


def test_userdel_returns_proper_command_string(buffer_connection):
    userdel_cmd = Userdel(connection=buffer_connection.moler_connection, user='xyz', prompt=None, newline_chars=None)
    assert "userdel xyz" == userdel_cmd.command_string


def test_userdel_returns_proper_command_string_with_option(buffer_connection):
    userdel_cmd = Userdel(connection=buffer_connection.moler_connection, user='xyz', options='-R CHROOT_DIR',
                          prompt=None, newline_chars=None)
    assert "userdel -R CHROOT_DIR xyz" == userdel_cmd.command_string


def test_userdel_raises_command_error(buffer_connection, command_output_and_expected_result):
    command_output, expected_result = command_output_and_expected_result
    buffer_connection.remote_inject_response([command_output])
    userdel_cmd = Userdel(connection=buffer_connection.moler_connection, options='-p', user='tmp_user', prompt=None,
                          newline_chars=None)
    with pytest.raises(CommandFailure):
        userdel_cmd()


def test_userdel_raises_command_error_with_help(buffer_connection, command_output_and_expected_result_help):
    command_output, expected_result = command_output_and_expected_result_help
    buffer_connection.remote_inject_response([command_output])
    userdel_cmd = Userdel(connection=buffer_connection.moler_connection, options='-f', prompt=None, newline_chars=None)
    with pytest.raises(CommandFailure):
        userdel_cmd()


@pytest.mark.parametrize("options", [None, "-r", "--remove", "-R CHROOT_DIR", "-Rf", "-Z", "-r --", "-P PREFIX_DIR",
                                     "-Pf", "-rPf", "-R -f", "-P -f", "--root -f", "--prefix -f", "--root=-f",
                                     "--roo -f", "--pre -f", "--pref=-f", "--r -f", "--re"])
def test_userdel_without_force_option_fails_when_user_is_used_by_process(buffer_connection, options):
    # Without -f/--force userdel does not delete user used by process, so it must not be reported as deleted.
    # -Rf: f is argument of -R (chroot directory), not force option. --: end of options.
    userdel_cmd = Userdel(connection=buffer_connection.moler_connection, options=options, user='tmp_user2')
    command_output = f"""xyz@debian:~$ {userdel_cmd.command_string}
userdel: user tmp_user2 is currently used by process 10274
xyz@debian:~$"""
    buffer_connection.remote_inject_response([command_output])
    with pytest.raises(CommandFailure):
        userdel_cmd()
    assert [] == userdel_cmd.current_ret["RESULT"]


@pytest.mark.parametrize("options", ["-f", "--force", "-r -f", "-r --force", "-rf", "-fr", "-fP PREFIX_DIR",
                                     "-P PREFIX_DIR -f", "-R CHROOT_DIR --force", "--root CHROOT_DIR -f",
                                     "--forc", "--fo", "-r --forc", "--roo CHROOT_DIR -f", "--pre PREFIX_DIR --forc"])
def test_userdel_with_force_option_reports_user_used_by_process_was_deleted(buffer_connection, options):
    command_output = f"""xyz@debian:~$ userdel {options} tmp_user2
userdel: user tmp_user2 is currently used by process 10274
xyz@debian:~$"""
    buffer_connection.remote_inject_response([command_output])
    userdel_cmd = Userdel(connection=buffer_connection.moler_connection, options=options, user='tmp_user2')
    result = userdel_cmd()
    assert ["User tmp_user2 currently used by process 10274 was deleted"] == result["RESULT"]


@pytest.fixture
def command_output_and_expected_result():
    data = """xyz@debian:~$ userdel -p tmp_user
userdel: invalid option -- 'p'
xyz@debian:~$"""
    result = dict()
    return data, result


@pytest.fixture
def command_output_and_expected_result_help():
    data = """xyz@debian:~$ userdel -f
Usage: userdel [options] LOGIN

Options:
  -f, --force                   force removal of files,
                                even if not owned by user
  -h, --help                    display this help message and exit
  -r, --remove                  remove home directory and mail spool
  -R, --root CHROOT_DIR         directory to chroot into
  -Z, --selinux-user            remove any SELinux user mapping for the user


xyz@debian:~$"""
    result = dict()
    return data, result
