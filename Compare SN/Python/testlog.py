# -*- coding: utf-8 -*-
from __future__ import print_function, division

import datetime
import os
import threading

from compat import makedirs, to_native
from utility import Utility


class TestLog(object):

    log_lock = threading.Lock()

    run_time_log = ""
    folder_path = os.path.join(os.path.expanduser("~"), "Desktop", "CompareSNlog")

    @staticmethod
    def record(message, is_keep=True):
        message = to_native(message)
        time_text = Utility.date_to_string(date=datetime.datetime.now(), format="yyyyMMdd_HH-mm-ss.SSSS")
        data = "%s %s\n" % (time_text, message)
        TestLog.log_lock.acquire()
        try:
            if is_keep:
                TestLog.run_time_log = data if TestLog.run_time_log == "" else TestLog.run_time_log + data
            TestLog.save_runtime_log(message=data)
            print("%s %s" % (time_text, message))
        finally:
            TestLog.log_lock.release()

    @staticmethod
    def reset_cycle():
        with TestLog.log_lock:
            TestLog.run_time_log = ""

    @staticmethod
    def save_log(sn, start_time):
        sn_folder = "NoSerial" if sn is None or len(sn) == 0 else to_native(sn)
        date = Utility.date_to_string(date=start_time, format="yyyyMMdd")
        time_text = Utility.date_to_string(date=start_time, format="yyyyMMdd_HH-mm-ss")
        file_path = TestLog.folder_path + "/CompareSN/%s/%s/%s/" % (date, sn_folder, time_text)  +"/UART/"
        log_file_name = file_path + "Fixture.log"

        with TestLog.log_lock:
            content = TestLog.run_time_log
            TestLog.run_time_log = ""

        try:
            makedirs(file_path)
        except OSError as error:
            print(error)
            return

        with open(log_file_name, "wb") as handle:
            handle.write(Utility.string_to_data(value=content))

    @staticmethod
    def save_runtime_log(message):
        date = Utility.date_to_string(date=datetime.datetime.now(), format="yyyyMMdd")
        file_path = TestLog.folder_path + "/CompareSN/%s/" % date
        log_file_name = file_path + "Runtime.log"

        try:
            makedirs(file_path)
        except OSError as error:
            print(error)
            return

        if not os.path.exists(log_file_name):
            with open(log_file_name, "wb") as handle:
                handle.write(Utility.string_to_data(value=message))
        else:
            try:
                with open(log_file_name, "ab") as handle:
                    handle.write(Utility.string_to_data(value=message))
            except (OSError, IOError):
                pass
