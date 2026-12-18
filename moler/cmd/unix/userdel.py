# -*- coding: utf-8 -*-
"""
Userdel command module.
"""

__author__ = "Agnieszka Bylica, Marcin Usielski"
__copyright__ = "Copyright (C) 2018-2026, Nokia"
__email__ = "agnieszka.bylica@nokia.com, marcin.usielski@nokia.com"


import re

from moler.cmd.unix.genericunix import GenericUnixCommand
from moler.exceptions import CommandFailure, ParsingDone


class Userdel(GenericUnixCommand):
    def __init__(
        self,
        connection,
        prompt=None,
        newline_chars=None,
        runner=None,
        options=None,
        user=None,
    ):
        super().__init__(
            connection=connection,
            prompt=prompt,
            newline_chars=newline_chars,
            runner=runner,
        )

        self.options = options
        self.user = user

        self.current_ret["RESULT"] = []

    def build_command_string(self):
        cmd = "userdel"
        if self.options:
            cmd = f"{cmd} {self.options}"
        if self.user:
            cmd = f"{cmd} {self.user}"
        return cmd

    def on_new_line(self, line, is_full_line):
        if is_full_line:
            try:
                self._parse_line_with_force_option(line)
                self._command_error(line)
            except ParsingDone:
                pass
        return super().on_new_line(line, is_full_line)

    _re_command_error = re.compile(r"userdel:\s(?P<ERROR>.*)", re.IGNORECASE)
    _re_wrong_syntax = re.compile(r"Usage:\s(?P<HELP_MSG>.*)", re.IGNORECASE)

    def _command_error(self, line):
        if self._regex_helper.search_compiled(Userdel._re_command_error, line):
            self.set_exception(
                CommandFailure(
                    self, f"ERROR: {self._regex_helper.group('ERROR')}"
                )
            )
            raise ParsingDone
        if self._regex_helper.search_compiled(Userdel._re_wrong_syntax, line):
            self.set_exception(
                CommandFailure(
                    self,
                    f"ERROR: wrong syntax, should be: {self._regex_helper.group('HELP_MSG')}",
                )
            )
            raise ParsingDone

    _re_command_error_user_used = re.compile(
        r"userdel:\suser\s(?P<USER>.*)\sis\scurrently\sused\sby\sprocess"
        r"\s(?P<PROCESS>.*)",
        re.IGNORECASE,
    )

    def _parse_line_with_force_option(self, line):
        if self._is_force_option():
            if self._regex_helper.search_compiled(
                Userdel._re_command_error_user_used, line
            ):
                self.current_ret["RESULT"].append(
                    f"User {self._regex_helper.group('USER')} currently used by process {self._regex_helper.group('PROCESS')} was deleted"
                )
                raise ParsingDone

    def _is_force_option(self):
        """
        Checks if options contain force option: -f, --force or -f in group of short options (for example -rf).

        :return: True if force option is in options, False otherwise.
        """
        if not self.options:
            return False
        short_options_with_argument = ("R", "P")  # -R CHROOT_DIR, -P PREFIX_DIR.
        long_options_with_argument = ("--root", "--prefix")
        skip_next = False
        for option in self.options.split():
            if skip_next:  # Argument of previous option.
                skip_next = False
                continue
            if option == "--":  # End of options.
                break
            if option.startswith("--"):
                long_option = Userdel._match_long_option(option)
                if long_option is None:  # Unknown or ambiguous: userdel fails with usage, nothing is deleted.
                    return False
                if long_option == "--force":
                    return True
                if long_option in long_options_with_argument and "=" not in option:
                    skip_next = True  # Argument is the next token.
            elif option.startswith("-"):
                for index, short_option in enumerate(option[1:], start=1):
                    if short_option == "f":
                        return True
                    if short_option in short_options_with_argument:
                        # Rest of the group is the argument, or the next token if this is the last char.
                        skip_next = index == len(option) - 1
                        break
        return False

    _long_options = ("--force", "--help", "--remove", "--root", "--prefix", "--selinux-user")

    @staticmethod
    def _match_long_option(option):
        """
        Resolves long option like getopt_long does: exact name or unambiguous prefix (for example --forc).

        :param option: long option from command line, may contain =value.
        :return: full name of long option or None if option is unknown or ambiguous.
        """
        name = option.split("=", 1)[0]
        if name in Userdel._long_options:
            return name
        matches = [long_option for long_option in Userdel._long_options if long_option.startswith(name)]
        if len(matches) == 1:
            return matches[0]
        return None


COMMAND_OUTPUT = """xyz@debian:~$ userdel tmp_user
xyz@debian:~$"""

COMMAND_KWARGS = {"user": "tmp_user"}

COMMAND_RESULT = {"RESULT": []}


COMMAND_OUTPUT_with_option = """xyz@debian:~$ userdel --force tmp_user
xyz@debian:~$"""

COMMAND_KWARGS_with_option = {"user": "tmp_user", "options": "--force"}

COMMAND_RESULT_with_option = {"RESULT": []}


COMMAND_OUTPUT_with_force_option = """xyz@debian:~$ userdel --force tmp_user2
userdel: user tmp_user2 is currently used by process 10274
xyz@debian:~$"""

COMMAND_KWARGS_with_force_option = {"user": "tmp_user2", "options": "--force"}

COMMAND_RESULT_with_force_option = {
    "RESULT": ["User tmp_user2 currently used by process 10274 was deleted"]
}
