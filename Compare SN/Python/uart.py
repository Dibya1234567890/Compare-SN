# -*- coding: utf-8 -*-
from __future__ import print_function, division

import threading
import time

from compat import to_bytes, to_native
from foundation import NotificationCenter
from orsserial import ORSSerialPort, ORSSerialPortDelegate, ORSSerialPortManager


def usleep(microseconds):
    time.sleep(microseconds / 1000000.0)


class Uart(ORSSerialPortDelegate):

    def __init__(self, device_path=None, baud_rate=None):
        self._receive_map = {}  
        self._receive_lock = threading.Lock()
        self.serial_port = None
        self.serial_port_name = ""
        self._device_path = ""
        self._baud_rate = 0

        if device_path is not None and baud_rate is not None:
            self.open(device_path=device_path, baud_rate=baud_rate)

            self._device_path = device_path
            self._baud_rate = baud_rate

    def re_open(self):
        if not self.check_open():
            self.open(device_path=self._device_path, baud_rate=self._baud_rate)

    def check_open(self):
        if self.serial_port is None:
            return False

        return self.serial_port.is_open

    def open(self, device_path, baud_rate):

        if self.serial_port is not None and self.serial_port.is_open:
            self.close()
            usleep(300000) 

        try:
            self.serial_port = ORSSerialPort(device_path)
        except ValueError:
            self.serial_port = None
        if self.serial_port is None:
            print("❌Unable to create serial port instance: %s" % device_path)
            return
        serial_port = self.serial_port

        serial_port.delegate = self

        self.serial_port.baud_rate = baud_rate

        self.serial_port.number_of_stop_bits = 1
        self.serial_port.parity = "none"
        self.serial_port.number_of_data_bits = 8
        self.serial_port.uses_rtscts_flow_control = False
        self.serial_port.uses_dtrdsr_flow_control = False
        self.serial_port.should_echo_received_data = False

        print("🔧 Serial port configuration: Baud rate=%s, data bits=8, stop bits=1, parity=none" % baud_rate)
        self.serial_port.dtr = True  
        self.serial_port.rts = True 
        self.serial_port.flush_all_buffer()
        self.serial_port.open()

        if serial_port.is_open:
            print("✅ Serial port opened successfully: %s" % device_path)
            self.serial_port_name = serial_port.name
            with self._receive_lock:
                self._receive_map[self.serial_port_name] = ""  
        else:
            self.serial_port.flush_all_buffer()  
            print("❌ Failed to open serial port: %s" % device_path)

        self._device_path = device_path
        self._baud_rate = baud_rate

    def _check_path_exist(self, device_path):
        uart_paths = self.get_all_uart_path()
        return device_path in uart_paths

    def close(self):
        if self.serial_port is None or not self.serial_port.is_open:
            return

        self.serial_port.flush_all_buffer()  
        self.serial_port.delegate = None
        self.serial_port.close()
        self.serial_port = None
        print("🔒 Serial port closed successfully")
        usleep(500000)  

    def write(self, command):
        if self.serial_port is None:
            print("❌ Serial port not open; unable to send.")
            return

        text_to_send = "%s\n" % command
        print("📤 Send command: %s" % text_to_send)
        print("📤 Send raw data: %r" % text_to_send)
        try:
            data_to_send = to_bytes(text_to_send)
        except UnicodeError:
            print("❌ Unable to convert string to data")
            return

        with self._receive_lock:
            self._receive_map[self.serial_port_name] = ""  
        print("📤 Send bytes: %r" % data_to_send)
        self.serial_port.send(data_to_send)

    def read(self):
        with self._receive_lock:
            value = self._receive_map.get(self.serial_port_name)
        if value is None:
            print("nil, self.serialPortName is %s" % self.serial_port_name)
            return ""
        print("not nil, self.serialPortName is %s" % self.serial_port_name)
        result = value
        print("self._receiveMap[self.serialPortName] is %s" % result)
        return result

    def query(self, command):
        response = ""
        timeout = 5.0

        port = self.serial_port
        if port is None or not port.is_open:
            print("❌ Serial port not open; unable to query.")
            return ""

        port.flush_all_buffer()
        if self.serial_port_name != "":
            with self._receive_lock:
                self._receive_map[self.serial_port_name] = ""

        self.write(command=command)
        start_time = time.time()
        while time.time() - start_time < timeout:
            response = self.read()
            if '"\n' in response or '"\r\n' in response:
                break
            usleep(150000)

        port.flush_all_buffer()
        if response == "":
            print("❌ Query timed out: %s" % command)
        else:
            print("✅ Response received: %s" % response)
        return response

    def serial_port_was_removed_from_system(self, serial_port):
        serial_port.close()

        NotificationCenter.default.post("serialPortWasRemoved", None, {"Path": serial_port.path})

    def _append_rx(self, serial_port, result):
        """Append decoded text (native str) to the receive buffer of this port."""
        with self._receive_lock:
            existing = self._receive_map.get(serial_port.name)
            if isinstance(existing, str):
                self._receive_map[serial_port.name] = existing + result
            else:
                self._receive_map[serial_port.name] = result

    def serial_port_did_receive(self, serial_port, data):
        print("\n📥 Received raw data: %r" % data)
        try:
            result = to_native(data.decode("utf-8"))
        except UnicodeDecodeError:
            result = None

        if result is not None:
            print("📩 Decoding successful: %r" % result)
            print("Rx delegate => %r" % result)

            self._append_rx(serial_port, result)

            NotificationCenter.default.post(
                "serialPortRx", None, {"Rx": result, "PortName": serial_port.name})
        else:
            for encoding in ["utf-16", "ascii", "latin-1", "utf-16"]:
                try:
                    result = to_native(data.decode(encoding))
                except (UnicodeDecodeError, UnicodeError):
                    continue
                print("📩 Successfully decoded using a non-UTF-8 encoding(%s): %s" % (encoding, result))
                self._append_rx(serial_port, result)
                return
            print("❌ None of the encoding formats can decode the data.")

    def serial_port_was_opened(self, serial_port):
        print("✅ Serial port opened successfully: %s" % serial_port.path)
        serial_port.dtr = True
        serial_port.rts = True
        with self._receive_lock:
            self._receive_map[self.serial_port_name] = ""

    def serial_port_was_closed(self, serial_port):
        print("🔒 Serial port closed: %s" % serial_port.path)

    def serial_port_did_encounter_error(self, serial_port, error):
        print("❌ Serial port error: %s" % error)

    def get_all_uart_path(self):

        uart_path = []
        uart_manager = ORSSerialPortManager()

        for port in uart_manager.available_ports:
            if "dev/cu.usb" in port.path:
                uart_path.append(port.path)

        return uart_path
