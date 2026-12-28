from __future__ import print_function, division

import os
import platform
import time

from foundation import Bundle, NotificationCenter, python_split
from sfchelper import SfcHelper
from testlog import TestLog
from uart import Uart
from utility import Utility, last_line


def usleep(microseconds):
    time.sleep(microseconds / 1000000.0)


def _strip_response(text):
    return (text.replace("\n", "").replace("\0", "").replace("\r", "").replace("\r\n", ""))


_READ_ERROR_PREFIXES = ("UART ", "Initial Grassninja", "No Serial", "No Resource", "No grassninja",
                        "No Response", "SEARCHING", "The SN of")


def is_read_error(read_sn):
    if read_sn is None or read_sn.strip() == "":
        return True
    if "UART" in read_sn or "mismatch" in read_sn:
        return True
    return read_sn.startswith(_READ_ERROR_PREFIXES)


def _system_version():
    release = platform.mac_ver()[0]
    if not release:
        release = platform.release()
    parts = release.replace("-", ".").split(".")
    digits = []
    for part in parts:
        if part.isdigit():
            digits.append(int(part))
        else:
            break
    major = digits[0] if len(digits) > 0 else 0
    minor = digits[1] if len(digits) > 1 else 0
    return major, minor


class Flow(object):

    def __init__(self):
        self._uart = Uart()
        self.gn_inited = False

    def get_bud_sn(self, plist_helper, is_test_log):
        read_sn = ""
        reopen_times = 3
        temp_reopen_time = 0
        GNPort = ""
        response = ""
        b_spartan = plist_helper.get_spartan()

        if not b_spartan:
            if self.gn_inited is True:
                response = Utility.scan_gn(is_test_log=is_test_log)
            if "ch-2" not in response:
                PYPath = plist_helper.get_py_path()
                GNPath = self.test_grass_ninja_path()
                if GNPath.startswith("No "): 
                    if is_test_log is True:
                        TestLog.record(message="Bud: GNPath is %s" % GNPath)
                    return "Initial Grassninja Fail: %s" % GNPath

                GNPort = plist_helper.get_path()
                if is_test_log is True:
                    TestLog.record(message="Bud: old GNPort is %s" % GNPort)
                gn_error = ""
                while temp_reopen_time < reopen_times:
                    temp_reopen_time += 1
                    if is_test_log is True:
                        TestLog.record(message="Initial Grassninja, tempReopenTime is %d" % temp_reopen_time)
                    returncode, gn_output = Utility.initial_gn(PYPath=PYPath, GNPath=GNPath, GNPort=GNPort,
                                                               is_test_log=is_test_log)
                    if returncode != 0:
                        gn_error = last_line(gn_output)
                    usleep(300000)
                    response = Utility.scan_gn(is_test_log=is_test_log)
                    if "ch-2" in response:
                        self.gn_inited = True
                        break
                    Utility.switch_off_gn(PYPath=PYPath, GNPath=GNPath, GNPort=GNPort, is_test_log=is_test_log)
                if "ch-2" not in response:
                    if gn_error == "":
                        gn_error = "kis ch-2 port not found"
                    return "Initial Grassninja Fail: %s" % gn_error
            if "ch-2" in response:
                i = 0
                result = python_split(response, "\n")
                for res in result:
                    print(res)
                    if "ch-2" in res:
                        break
                    i += 1
                GNPort = result[i].replace(" ", "")
                if self._uart.check_open():
                    self._uart.close()
                    usleep(300000)
                self._uart = Uart()
            if is_test_log is True:
                TestLog.record(message="Bud: new GNPort is %s" % GNPort)
        else:
            if self._uart.check_open():
                self._uart.close()
                usleep(300000)
            self._uart = Uart()
            GNPort = plist_helper.get_path()
            if is_test_log is True:
                TestLog.record(message="Spartan uart create: %s" % GNPort)


        if is_test_log is True:
            TestLog.record(message="UART Device is %s" % GNPort)
        temp_reopen_time = 0
        while not self._uart.check_open() and temp_reopen_time < reopen_times:
            if b_spartan is True:
                self._uart.open(device_path=GNPort, baud_rate=230400)
            else:
                self._uart.open(device_path=GNPort, baud_rate=921600)
            temp_reopen_time += 1
            usleep(800000)
            if is_test_log is True:
                TestLog.record(message="UART connect, tempReopenTime is %d" % temp_reopen_time)
        side = "L" if plist_helper.get_side() == 0 else "R"
        if not self._uart.check_open():
            self._uart.close()
            self._uart = Uart()  
            return "UART %s is not connected!!" % GNPort
        else:
            if b_spartan is True:
                if is_test_log is True:
                    TestLog.record(message="Bud command: ft serial")
                response = _strip_response(self._uart.query(command="ft serial"))
                if is_test_log is True:
                    TestLog.record(message="Bud response: %s" % response)
                temp = ""
                for res in python_split(response, "\n"):
                    if "Bud %s FG" % side in res:
                        res1 = python_split(res, ":")
                        if len(res1) > 1:
                            temp = res1[1]
                        break
                read_sn = temp.replace(" ", "")
            else:
                read_retry = 2
                response = ""
                while True:
                    if is_test_log is True:
                        TestLog.record(message="Bud command: syscfg print SrNm")
                    response = _strip_response(self._uart.query(command="syscfg print SrNm"))
                    if is_test_log is True:
                        TestLog.record(message="Bud response: %s" % response)
                    if '"' in response:
                        result = python_split(response, '"')
                        if len(result) > 1:
                            read_sn = result[1]
                        else:
                            read_sn = "No Serial"
                        break
                    read_retry -= 1
                    usleep(400000)
                    if not (read_retry >= 0):
                        break
            self._uart.close()
            return read_sn

        
    def get_case_sn(self, plist_helper, is_test_log):
        reopen_times = 3
        temp_reopen_time = 0
        s_location = ""
        s_serial = ""
        s_path = ""
        response = ""
        major, minor = _system_version()
        b_spartan = plist_helper.get_spartan()

        if not b_spartan:
            s_location = plist_helper.get_location_id()
            s_serial = Utility.get_sn_by_location_id(locationid=s_location, is_test_log=is_test_log)
            if is_test_log is True:
                TestLog.record(message="Case: sLocation is %s, sSerial is %s" % (s_location, s_serial))
            if s_serial == "No Serial Number":
                return "SEARCHING"
            else:
                version = "%d.%d" % (major, minor)
                if (major, minor) >= (10, 14):
                    s_path = "/dev/cu.usbmodem" + s_serial + "2"
                else:
                    s_path = plist_helper.get_path()
                if is_test_log is True:
                    TestLog.record(message="Case: version is %s, sPath is %s" % (version, s_path))
                if self._uart.check_open():
                    self._uart.close()
                    usleep(300000)
                self._uart = Uart()
        else:
            if self._uart.check_open():
                self._uart.close()
                usleep(300000)
            self._uart = Uart()
            s_path = plist_helper.get_path()


        if is_test_log is True:
            TestLog.record(message="UART Device is %s" % s_path)
        temp_reopen_time = 0
        while not self._uart.check_open() and temp_reopen_time < reopen_times:
            self._uart.open(device_path=s_path, baud_rate=230400)
            temp_reopen_time += 1
            usleep(800000)
            if is_test_log is True:
                TestLog.record(message="UART connect, tempReopenTime is %d" % temp_reopen_time)
        if not self._uart.check_open():
            self._uart.close()
            self._uart = Uart() 
            return "UART %s is not connected!!" % s_path
        else:
            response = _strip_response(self._uart.query(command="syscfg print SrNm"))
            if is_test_log is True:
                TestLog.record(message="Case command: syscfg print SrNm")
                TestLog.record(message="Case response: %s" % response)

            if not b_spartan:
                if s_serial not in response:
                    return "The SN of B735 case is mismatch between location ID and command!!"
            else:
                res = python_split(response, '"')
                if len(res) > 1 and len(res[1]) == 10:
                    s_serial = res[1]
                else:
                    s_serial = "No Serial"
        self._uart.close()
        return s_serial

    
    def test_grass_ninja_path(self):
        resources_path = Bundle.main.resource_path
        if resources_path is None:
            return "No Resource"
        print("resourcesPath is %s" % resources_path)
        gn_folder_path = resources_path + "/grassninja/grassninja.py"

        if os.path.exists(gn_folder_path):
            return gn_folder_path
        else:
            return "No grassninja.py"

    @staticmethod
    def _sfc_url_for(project):
        sfc_url = ""
        if project == "B768" or project == "B735":
            sfc_url = "http://10.64.98.148/Bobcat.ashx"
        elif project == "B868M" or project == "B735M":
            sfc_url = "http://10.64.98.180/Bobcat.ashx"    
        elif project == "B868E" or project == "B735E":
            sfc_url = "http://10.64.98.80/Bobcat.ashx"
        return sfc_url

    def checkuop(self, plist_helper, fgsn):
        value = ""

        is_test_log = plist_helper.get_testlog()
        i_side = plist_helper.get_side()
        i_line = plist_helper.get_line()
        project = plist_helper.get_project()

        sfc_url = Flow._sfc_url_for(project)
        value = SfcHelper.get_sfc_uop(sfc_url=sfc_url, project=project, fgsn=fgsn, side=i_side, line=i_line,
                                      testlog=is_test_log)

        if "0 SFC_OK" in value:
            if "unit_process_check=OK" in value:
                return "UOP OK"
            else:
                response = python_split(value, "=")
                return response[1] if len(response) > 1 else value
        else:
            return value

    def ucaction(self, plist_helper, fgsn, ucsn):
        response = ""
        value = ""

        is_test_log = plist_helper.get_testlog()
        i_side = plist_helper.get_side()
        i_line = plist_helper.get_line()
        project = plist_helper.get_project()

        sfc_url = Flow._sfc_url_for(project)
        value = SfcHelper.get_sfc_binding(sfc_url=sfc_url, project=project, fgsn=fgsn, ucsn=ucsn, side=i_side,
                                          line=i_line, testlog=is_test_log)

        if "SnBindFixture=OK" in value:
            response = "PASS"
            self._final(s_message=response)
            return 0
        else:
            response = "FAIL"
            self._final(s_message=response)
            return 1

    def add_record(self, plist_helper, fgsn, ucsn, result, start_time, stop_time, version):
        value = ""

        is_test_log = plist_helper.get_testlog()
        i_side = plist_helper.get_side()
        i_line = plist_helper.get_line()
        s_result = "PASS" if result == 0 else "FAIL"
        project = plist_helper.get_project()

        sfc_url = Flow._sfc_url_for(project)
        value = SfcHelper.get_sfc_record(sfc_url=sfc_url, project=project, fgsn=fgsn, ucsn=ucsn, side=i_side,
                                         line=i_line, result=s_result, start_time=start_time,
                                         stop_time=stop_time, version=version, testlog=is_test_log)
        if "0 SFC_OK" in value:
            return 0
        else:
            return 1

    def disconnect_all_uart(self):
        if self._uart.check_open():
            self._uart.close()
        self._uart = Uart()  

    def _final(self, s_message):
        NotificationCenter.default.post("CompareSN", None, {"Message": s_message})
