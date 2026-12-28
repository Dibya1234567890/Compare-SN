from __future__ import print_function

import errno
import os
import sys

PY2 = sys.version_info[0] == 2

if PY2:
    text_type = unicode  
else:
    text_type = str


def to_native(value):
    if PY2:
        if isinstance(value, text_type):
            return value.encode("utf-8")
        return value
    if isinstance(value, (bytes, bytearray)):
        return bytes(value).decode("utf-8", "replace")
    return value


def to_bytes(value):
    if isinstance(value, text_type):
        return value.encode("utf-8")
    if isinstance(value, bytearray):
        return bytes(value)
    return value


def makedirs(path):
    try:
        os.makedirs(path)
    except OSError as error:
        if error.errno != errno.EEXIST or not os.path.isdir(path):
            raise


class _SafeStream(object):

    def __init__(self, stream):
        self._stream = stream

    def write(self, data):
        if isinstance(data, text_type) and PY2:
            data = data.encode("utf-8", "replace")
        try:
            self._stream.write(data)
        except UnicodeError:
            self._stream.write(repr(data))

    def flush(self):
        try:
            self._stream.flush()
        except Exception:
            pass

    def __getattr__(self, name):
        return getattr(self._stream, name)


def install_safe_streams():
    if not PY2:
        for stream in (sys.stdout, sys.stderr):
            try:
                stream.reconfigure(errors="replace")
            except Exception:
                pass
        return
    for name in ("stdout", "stderr"):
        stream = getattr(sys, name, None)
        if stream is None:
            stream = open(os.devnull, "w")
        setattr(sys, name, _SafeStream(stream))


try:
    from pipes import quote as shell_quote 
except ImportError: 
    from shlex import quote as shell_quote
