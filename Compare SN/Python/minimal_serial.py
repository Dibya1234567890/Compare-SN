from __future__ import print_function, division

import errno
import fcntl
import os
import select
import struct
import sys
import termios
import time

PARITY_NONE = "N"
STOPBITS_ONE = 1
STOPBITS_TWO = 2

_IOSSIOSPEED = 0x80045402  


class SerialException(OSError):
    pass


class Serial(object):
    def __init__(self):
        self.port = None
        self.baudrate = 9600
        self.bytesize = 8
        self.parity = PARITY_NONE
        self.stopbits = STOPBITS_ONE
        self.rtscts = False
        self.dsrdtr = False
        self.timeout = None
        self.write_timeout = None
        self.dtr = False
        self.rts = False
        self._fd = None

    @property
    def is_open(self):
        return self._fd is not None

    def open(self):
        if not self.port:
            raise SerialException("port not set")
        fd = os.open(self.port, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        try:
            try:
                fcntl.ioctl(fd, termios.TIOCEXCL)
            except OSError:
                pass
            attrs = termios.tcgetattr(fd)
            iflag, oflag, cflag, lflag, ispeed, ospeed, cc = attrs
            iflag &= ~(termios.IGNBRK | termios.BRKINT | termios.PARMRK | termios.ISTRIP | termios.INLCR |
                       termios.IGNCR | termios.ICRNL | termios.IXON | termios.IXOFF)
            oflag &= ~termios.OPOST
            lflag &= ~(termios.ECHO | termios.ECHONL | termios.ICANON | termios.ISIG | termios.IEXTEN)
            cflag &= ~(termios.CSIZE | termios.PARENB | termios.CSTOPB)
            cflag |= termios.CLOCAL | termios.CREAD
            cflag |= {5: termios.CS5, 6: termios.CS6, 7: termios.CS7}.get(self.bytesize, termios.CS8)
            if self.stopbits == STOPBITS_TWO:
                cflag |= termios.CSTOPB
            if hasattr(termios, "CRTSCTS"):
                if self.rtscts or self.dsrdtr:
                    cflag |= termios.CRTSCTS
                else:
                    cflag &= ~termios.CRTSCTS
            cc[termios.VMIN] = 0
            cc[termios.VTIME] = 0

            custom_speed = None
            speed = getattr(termios, "B%d" % int(self.baudrate), None)
            if speed is None:
                if sys.platform == "darwin":
                    speed = termios.B38400
                    custom_speed = int(self.baudrate)
                else:
                    raise SerialException("unsupported baud rate %s" % self.baudrate)
            termios.tcsetattr(fd, termios.TCSANOW, [iflag, oflag, cflag, lflag, speed, speed, cc])
            if custom_speed is not None:
                fcntl.ioctl(fd, _IOSSIOSPEED, struct.pack("I", custom_speed))
            self._set_line(fd, termios.TIOCM_DTR, self.dtr)
            self._set_line(fd, termios.TIOCM_RTS, self.rts)
        except Exception:
            os.close(fd)
            raise
        self._fd = fd

    @staticmethod
    def _set_line(fd, bit, state):
        try:
            fcntl.ioctl(fd, termios.TIOCMBIS if state else termios.TIOCMBIC, struct.pack("I", bit))
        except OSError:
            pass

    def close(self):
        fd, self._fd = self._fd, None
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass

    def fileno(self):
        if self._fd is None:
            raise SerialException("port not open")
        return self._fd

    @property
    def in_waiting(self):
        buf = fcntl.ioctl(self.fileno(), termios.FIONREAD, struct.pack("I", 0))
        return struct.unpack("I", buf)[0]

    def read(self, size=1):
        fd = self.fileno()
        data = bytearray()
        deadline = None if self.timeout is None else time.time() + self.timeout
        while len(data) < size:
            wait = None if deadline is None else max(0.0, deadline - time.time())
            try:
                ready, _, _ = select.select([fd], [], [], wait)
            except select.error as error:  
                if error.args and error.args[0] == errno.EINTR:
                    continue
                raise SerialException(str(error))
            if not ready:
                break
            try:
                chunk = os.read(fd, size - len(data))
            except (OSError, IOError) as error:
                if error.errno in (errno.EAGAIN, errno.EWOULDBLOCK, errno.EINTR):
                    continue 
                raise SerialException(str(error))
            if not chunk:
                raise SerialException("device disconnected")
            data.extend(chunk)
            if deadline is not None and time.time() >= deadline:
                break
        return bytes(data)

    def write(self, data):
        fd = self.fileno()
        pending = bytes(data)
        total = len(pending)
        deadline = None if self.write_timeout is None else time.time() + self.write_timeout
        while len(pending):
            wait = None if deadline is None else max(0.0, deadline - time.time())
            try:
                _, ready, _ = select.select([], [fd], [], wait)
            except select.error as error: 
                if error.args and error.args[0] == errno.EINTR:
                    continue
                raise SerialException(str(error))
            if not ready:
                raise SerialException("write timeout")
            try:
                sent = os.write(fd, pending)
            except (OSError, IOError) as error:
                if error.errno in (errno.EAGAIN, errno.EWOULDBLOCK, errno.EINTR):
                    continue
                raise SerialException(str(error))
            pending = pending[sent:]
        return total

    def flush(self):
        termios.tcdrain(self.fileno())

    def reset_input_buffer(self):
        termios.tcflush(self.fileno(), termios.TCIFLUSH)

    def reset_output_buffer(self):
        termios.tcflush(self.fileno(), termios.TCOFLUSH)
