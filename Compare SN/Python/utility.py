# -*- coding: utf-8 -*-
from __future__ import print_function, division

import os
import re
import subprocess
import sys

from compat import to_bytes, to_native, shell_quote
from foundation import python_split

APP_VERSION = "1.0.0"

GN_MODULES = ("serial", "pyftdi")

_PY2_FALLBACKS = (
    "/Library/Frameworks/Python.framework/Versions/2.7/bin/python2.7",
    "/usr/local/bin/python2.7",
    "/opt/homebrew/bin/python2.7",
    "/usr/bin/python2.7",
)
_PY3_FALLBACKS = (
    "/usr/local/bin/python3",
    "/opt/homebrew/bin/python3",
    "/Library/Frameworks/Python.framework/Versions/Current/bin/python3",
    "/usr/bin/python3",
)

_gn_python_cache = {}


def _run_shell(cmd, wait_first=True):
    """task.launchPath = /bin/sh ; task.arguments = ["-c", cmd] ; stdout -> pipe"""
    proc = subprocess.Popen(["/bin/sh", "-c", cmd], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    data, _ = proc.communicate()
    return proc.returncode, data


def _is_executable(path):
    return os.path.isfile(path) and os.access(path, os.X_OK)


def _has_gn_modules(python):
    """True when `python` can import every module GrassNinja needs."""
    try:
        proc = subprocess.Popen([python, "-c", "import %s" % ", ".join(GN_MODULES)],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        proc.communicate()
        return proc.returncode == 0
    except OSError:
        return False


def _gn_python_candidates(py_path):
    candidates = []
    if py_path: 
        candidates.append(os.path.join(py_path, "python2.7"))
    candidates.extend(_PY2_FALLBACKS)
    candidates.append("python2.7")
    if py_path:
        candidates.append(os.path.join(py_path, "python3"))
    candidates.extend(_PY3_FALLBACKS)
    result = []
    for candidate in candidates:
        if candidate not in result and (candidate == "python2.7" or _is_executable(candidate)):
            result.append(candidate)
    return result


def _python_for_gn(py_path):
    key = py_path or ""
    if key in _gn_python_cache:
        return _gn_python_cache[key]

    candidates = _gn_python_candidates(py_path)
    chosen = None
    for candidate in candidates:
        if _has_gn_modules(candidate):
            chosen = candidate
            break
    if chosen is None:
        py2 = [c for c in candidates if "python3" not in os.path.basename(c)]
        chosen = py2[0] if py2 else "python2.7"
    _gn_python_cache[key] = chosen
    return chosen


def last_line(text):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return lines[-1] if lines else ""


class Utility(object):

    @staticmethod
    def string_to_data(value):
        return to_bytes(value)

    @staticmethod
    def data_to_string(value):
        return to_native(value)

    @staticmethod
    def date_to_string(date, format):

        def repl(match):
            token = match.group(0)
            if token == "yyyy":
                return "%04d" % date.year
            if token == "MM":
                return "%02d" % date.month
            if token == "dd":
                return "%02d" % date.day
            if token == "HH":
                return "%02d" % date.hour
            if token == "mm":
                return "%02d" % date.minute
            if token == "ss":
                return "%02d" % date.second
            if token.startswith("S"):
                return ("%06d" % date.microsecond)[:len(token)].ljust(len(token), "0")
            return token

        return re.sub(r"yyyy|MM|dd|HH|mm|ss|S+", repl, format)

    @staticmethod
    def get_sw_version():
        return APP_VERSION

    @staticmethod
    def dialog_ok(message, text, is_sheet=False):
        Utility._alert(message, text)

    @staticmethod
    def dialog_check_ok(message, text):
        return Utility._alert(message, text)

    @staticmethod
    def _alert(message, text):
        message = to_native(message)
        text = to_native(text)
        shown = False
        if sys.platform == "darwin":
            try:
                script = 'display alert "%s" message "%s" as warning buttons {"OK"} default button "OK"' % (
                    message.replace('"', "'"), text.replace('"', "'"))
                with open(os.devnull, "w") as devnull:
                    shown = subprocess.call(["osascript", "-e", script], stdout=devnull, stderr=devnull) == 0
            except Exception:
                shown = False
        if not shown:
            try:
                try:
                    import Tkinter as tkinter
                    import tkMessageBox as messagebox
                except ImportError: 
                    import tkinter
                    from tkinter import messagebox

                root = tkinter.Tk()
                root.withdraw()
                messagebox.showwarning(message, text)
                root.destroy()
                shown = True
            except Exception:
                shown = False
        if not shown:
            print("[ALERT] %s %s" % (message, text), file=sys.stderr)
        return True

    @staticmethod
    def get_sn_by_location_id(locationid, is_test_log):
        from testlog import TestLog

        cmd = "system_profiler SPUSBDataType"
        is_pass = False
        s_serial = ""

        returncode, data = _run_shell(cmd)
        response = to_native(data)
        if is_test_log is True:
            TestLog.record(message="Command: %s" % cmd)
            TestLog.record(message="Response: %s" % response)

        response = response.replace("\n", ":")
        result = python_split(response, ":")

        i = 0
        is_pass = returncode == 0
        if locationid in response:
            for res in result:
                if locationid in res:
                    break
                i += 1
            if i - 6 >= 0:
                s_serial = result[i - 6].replace(" ", "")
            else:
                is_pass = False
        else:
            is_pass = False

        if is_pass is True:
            return s_serial
        else:
            return "No Serial Number"

    @staticmethod
    def initial_gn(PYPath, GNPath, GNPort, is_test_log):
        from testlog import TestLog

        python = _python_for_gn(PYPath)
        cmd = "%s %s -p %s" % (shell_quote(python), shell_quote(GNPath), shell_quote(GNPort))
        returncode, data = _run_shell(cmd)
        response = to_native(data)

        if is_test_log is True:
            TestLog.record(message="Interpreter: %s" % python)
            TestLog.record(message="Command: %s" % cmd)
            TestLog.record(message="Response: %s" % response)
            TestLog.record(message="Terminateion：%s" % returncode)
        return returncode, response

    @staticmethod
    def switch_off_gn(PYPath, GNPath, GNPort, is_test_log):
        from testlog import TestLog

        python = _python_for_gn(PYPath)
        cmd = "%s %s -p %s -s off" % (shell_quote(python), shell_quote(GNPath), shell_quote(GNPort))
        returncode, data = _run_shell(cmd)
        response = to_native(data)

        if is_test_log is True:
            TestLog.record(message="Command: %s" % cmd)
            TestLog.record(message="Response: %s" % response)
            TestLog.record(message="Terminateion：%s" % returncode)
        return returncode, response

    @staticmethod
    def scan_gn(is_test_log):
        from testlog import TestLog

        cmd = "ls /dev/cu*"
        returncode, data = _run_shell(cmd)
        response = to_native(data)
        response = response.replace(" ", "\n")

        if is_test_log is True:
            TestLog.record(message="Command: %s" % cmd)
            TestLog.record(message="Response: %s" % response)
            TestLog.record(message="Terminateion：%s" % returncode)
        return response
