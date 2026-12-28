from __future__ import print_function, division

import glob
import os
import threading
import traceback

try:
    import serial 
except ImportError:
    import minimal_serial as serial


PARITY_NONE = "none"


class ORSSerialPortDelegate(object):
    """Delegate protocol (override the methods you need)."""

    def serial_port_was_removed_from_system(self, serial_port):
        pass

    def serial_port_did_receive(self, serial_port, data):
        pass

    def serial_port_was_opened(self, serial_port):
        pass

    def serial_port_was_closed(self, serial_port):
        pass

    def serial_port_did_encounter_error(self, serial_port, error):
        pass


class ORSSerialPort(object):
    def __init__(self, path):

        if not path:
            raise ValueError("empty path")
        if os.name == "posix" and not os.path.exists(path):
            raise ValueError("no such serial device: %s" % path)
        
        self.path = path
        self.name = os.path.basename(path)
        self.delegate = None
        self.baud_rate = 9600
        self.number_of_stop_bits = 1
        self.parity = PARITY_NONE
        self.number_of_data_bits = 8
        self.uses_rtscts_flow_control = False
        self.uses_dtrdsr_flow_control = False
        self.should_echo_received_data = False
        self.dtr = False
        self.rts = False
        self._serial = None
        self._reader = None
        self._stop = threading.Event()
        self._write_lock = threading.Lock()

    @property
    def is_open(self):
        return self._serial is not None and self._serial.is_open

    @property
    def file_descriptor(self):
        if self._serial is not None and self._serial.is_open:
            try:
                return self._serial.fileno()
            except Exception:
                return -1
        return -1

    def open(self):

        if self.is_open:
            return
        try:
            port = serial.Serial()
            port.port = self.path
            port.baudrate = int(self.baud_rate)
            port.bytesize = self.number_of_data_bits
            port.parity = serial.PARITY_NONE
            port.stopbits = serial.STOPBITS_ONE if self.number_of_stop_bits == 1 else serial.STOPBITS_TWO
            port.rtscts = bool(self.uses_rtscts_flow_control)
            port.dsrdtr = bool(self.uses_dtrdsr_flow_control)
            port.timeout = 0.05
            port.write_timeout = 2
            port.dtr = bool(self.dtr)
            port.rts = bool(self.rts)
            port.open()
        except Exception as error:  
            self._serial = None
            self._notify_error(error)
            return
        self._serial = port
        self._stop.clear()
        self._reader = threading.Thread(target=self._read_loop, name="uart-rx")
        self._reader.daemon = True  
        self._reader.start()
        if self.delegate is not None:
            self.delegate.serial_port_was_opened(self)

    def close(self):
        if self._serial is None:
            return
        self._stop.set()
        port = self._serial
        try:
            port.close()
        except Exception:
            pass
        reader = self._reader
        if reader is not None and reader is not threading.current_thread():
            reader.join(1.0)
        self._reader = None
        self._serial = None
        if self.delegate is not None:
            self.delegate.serial_port_was_closed(self)

    def flush_all_buffer(self):
        port = self._serial
        if port is None or not port.is_open:
            return
        try:
            port.reset_input_buffer()
            port.reset_output_buffer()
        except Exception:
            pass

    def send(self, data):
        port = self._serial
        if port is None or not port.is_open:
            return False
        try:
            with self._write_lock:
                port.write(data)
                port.flush()
            return True
        except Exception as error:  
            self._notify_error(error)
            return False

    def _read_loop(self):
        port = self._serial
        while not self._stop.is_set():
            try:
                chunk = port.read(1)
                if chunk:
                    waiting = port.in_waiting
                    if waiting:
                        chunk += port.read(waiting)
            except Exception: 
                if self._stop.is_set():
                    return
                self._removed()
                return
            if chunk and self.delegate is not None:
                try:
                    self.delegate.serial_port_did_receive(self, bytes(chunk))
                except Exception:
                    traceback.print_exc()


    def _removed(self):
        delegate = self.delegate
        if delegate is not None:
            delegate.serial_port_was_removed_from_system(self)
            

    def _notify_error(self, error):
        if self.delegate is not None:
            self.delegate.serial_port_did_encounter_error(self, error)


class ORSSerialPortManager(object):
    @property
    def available_ports(self):
        ports = []
        if os.name == "posix":
            for path in sorted(glob.glob("/dev/cu.*") + glob.glob("/dev/ttyUSB*") + glob.glob("/dev/ttyACM*")):
                try:
                    ports.append(ORSSerialPort(path))
                except ValueError:
                    pass
        else:
            from serial.tools import list_ports

            for info in list_ports.comports():
                ports.append(ORSSerialPort(info.device))
        return ports
