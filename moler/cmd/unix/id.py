# -*- coding: utf-8 -*-
"""
id command module.
"""

__author__ = 'Michal Ernst, Marcin Usielski'
__copyright__ = 'Copyright (C) 2018-2020, Nokia'
__email__ = 'michal.ernst@nokia.com, marcin.usielski@nokia.com'

import re

from moler.cmd.unix.genericunix import GenericUnixCommand
from moler.exceptions import ParsingDone
from moler.util.converterhelper import ConverterHelper


class Id(GenericUnixCommand):

    def __init__(self, connection, user=None, prompt=None, newline_chars=None, runner=None):
        """
        :param connection: Moler connection to device, terminal when command is executed.
        :param user: user name in system.
        :param prompt: prompt (on system where command runs).
        :param newline_chars: Characters to split lines - list.
        :param runner: Runner to run command.
        """
        super().__init__(connection=connection, prompt=prompt, newline_chars=newline_chars, runner=runner)

        # Parameters defined by calling the command
        self.user = user

        self._converter_helper = ConverterHelper.get_converter_helper()

    def build_command_string(self):
        """
        Builds command string from parameters passed to object.
        :return: String representation of command to send over connection to device.
        """
        cmd = "id"
        if self.user:
            cmd = f"{cmd} {self.user}"
        return cmd

    def on_new_line(self, line, is_full_line):
        """
        Put your parsing code here.
        :param line: Line to process, can be only part of line. New line chars are removed from line.
        :param is_full_line: True if line had new line chars, False otherwise
        :return: None
        """
        if is_full_line:
            try:
                self._parse_uid_gid_groups(line)
            except ParsingDone:
                pass  # line has been fully parsed by one of above parse-methods
        return super().on_new_line(line, is_full_line)

    # uid=1000(user) gid=1000(user) groups=1000(user),24(cdrom),25(floppy),29(audio),30(dip),44(video),46(plugdev),
    # 108(netdev),110(lpadmin),113(scanner),118(bluetooth)
    _re_uid_gid_groups = re.compile(r"uid=(?P<UID>\S+)\s+gid=(?P<GID>\S+)\s+groups=(?P<GROUPS>\S+)")
    _ret_dict_key = ['UID', 'GID', 'GROUPS']

    def _parse_uid_gid_groups(self, line):
        return self._process_line_uid_gid_groups(line, Id._re_uid_gid_groups)

    def _process_line_uid_gid_groups(self, line, regexp):
        if self._regex_helper.search_compiled(regexp, line):
            self._parse_single_group()

            raise ParsingDone

    def _parse_single_group(self, ):
        _re_id_name = re.compile(r"((\d+?)\((\S+?)\)\,?)")

        for key in Id._ret_dict_key:
            self.current_ret[key] = []

            _id_name_values = self._regex_helper.group(key)
            _id_name_list = re.findall(_re_id_name, _id_name_values)

            self._add_single_entry_to_ret_dict(_id_name_list, key)

    def _add_single_entry_to_ret_dict(self, _id_name_list, key):
        for _id_name_entry in _id_name_list:
            self.current_ret[key].append(
                {
                    "ID": self._converter_helper.to_number(_id_name_entry[1]),
                    "NAME": _id_name_entry[2]
                }
            )


# -----------------------------------------------------------------------------
# Following documentation is required for library CI.
# It is used to perform command self-test.
# Parameters:
# user is Optional.User for Unix id command
# -----------------------------------------------------------------------------

COMMAND_OUTPUT_ver_execute = """
host:~ # id user
uid=1000(user) gid=1000(user) groups=1000(user),24(cdrom),25(floppy),29(audio),30(dip),44(video),46(plugdev),108(netdev),110(lpadmin),113(scanner),118(bluetooth)
host:~ #
"""

COMMAND_KWARGS_ver_execute = {'user': 'user'}

COMMAND_RESULT_ver_execute = {
    'UID': [
        {
            'ID': 1000,
            'NAME': 'user'
        },
    ],
    'GID': [
        {
            'ID': 1000,
            'NAME': 'user'
        }
    ],
    'GROUPS': [
        {
            'ID': 1000,
            'NAME': 'user'
        },
        {
            'ID': 24,
            'NAME': 'cdrom'
        },
        {
            'ID': 25,
            'NAME': 'floppy'
        },
        {
            'ID': 29,
            'NAME': 'audio'
        },
        {
            'ID': 30,
            'NAME': 'dip'
        },
        {
            'ID': 44,
            'NAME': 'video'
        },
        {
            'ID': 46,
            'NAME': 'plugdev'
        },
        {
            'ID': 108,
            'NAME': 'netdev'
        },
        {
            'ID': 110,
            'NAME': 'lpadmin'
        },
        {
            'ID': 113,
            'NAME': 'scanner'
        },
        {
            'ID': 118,
            'NAME': 'bluetooth'
        }
    ]
}
