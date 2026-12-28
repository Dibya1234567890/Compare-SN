from __future__ import print_function, division

import datetime
import os
import threading
import time

from compat import to_native
from flow import Flow, is_read_error
from foundation import DispatchQueue, Timer
from plisthelper import PlistHelper
from testlog import TestLog
from utility import Utility

try: 
    from urllib import quote as _quote
except ImportError:
    from urllib.parse import quote as _quote


def usleep(microseconds):
    time.sleep(microseconds / 1000000.0)


def _percent_encode_query(text):
    return _quote(to_native(text), safe="!$&'()*+,-./:;=?@_~")

class UIState(object):

    def __init__(self):
        self.cond = threading.Condition()
        self.rev = 0
        self.focus_rev = 0
        self.fields = {}

    def register(self, field):
        self.fields[field.name] = field

    def touch(self):
        with self.cond:
            self.rev += 1
            self.cond.notify_all()

    def request_focus(self):
        with self.cond:
            self.focus_rev += 1
            self.rev += 1
            self.cond.notify_all()

    def snapshot(self):
        with self.cond:
            return {
                "rev": self.rev,
                "focusRev": self.focus_rev,
                "fields": {name: field.to_dict() for name, field in self.fields.items()},
            }

    def wait_for_change(self, since, timeout):
        with self.cond:
            if self.rev == since:
                self.cond.wait(timeout)
        return self.snapshot()


class NSTextField(object):

    def __init__(self, ui, name, string_value="", text_color=None, background_color=None, font_size=None):
        self._ui = ui
        self.name = name
        self._string_value = string_value
        self._text_color = text_color
        self._background_color = background_color
        self._font_size = font_size
        self._is_enabled = True
        self.value_rev = 0
        ui.register(self)

    @property
    def string_value(self):
        return self._string_value

    @string_value.setter
    def string_value(self, value):
        self._string_value = value
        self.value_rev += 1
        self._ui.touch()

    def set_string_value_from_ui(self, value):
        self._string_value = value

    @property
    def text_color(self):
        return self._text_color

    @text_color.setter
    def text_color(self, value):
        self._text_color = value
        self._ui.touch()

    @property
    def background_color(self):
        return self._background_color

    @background_color.setter
    def background_color(self, value):
        self._background_color = value
        self._ui.touch()

    @property
    def font_size(self):
        return self._font_size

    @font_size.setter
    def font_size(self, value):
        self._font_size = value
        self._ui.touch()

    @property
    def is_enabled(self):
        return self._is_enabled

    @is_enabled.setter
    def is_enabled(self, value):
        self._is_enabled = value
        self._ui.touch()

    def become_first_responder(self):
        self._ui.request_focus()
        return True

    def resign_first_responder(self):
        return True

    def to_dict(self):
        return {
            "value": self._string_value,
            "valueRev": self.value_rev,
            "textColor": self._text_color,
            "backgroundColor": self._background_color,
            "fontSize": self._font_size,
            "enabled": self._is_enabled,
        }


VALID_PROJECTS = ("B768", "B735", "B868M", "B735M", "B868E", "B735E")
VALID_SIDES = (0, 1, 2)
WRONG_PROJECT_MESSAGE = "This project code is wrong ,Please check again"
WRONG_SIDE_MESSAGE = "This side is wrong ,Please check again"


class ViewController(object):

    def __init__(self):
        self.ui = UIState()
        self.ProjectTextField = NSTextField(self.ui, "ProjectTextField")
        self.CompareSNField = NSTextField(self.ui, "CompareSNField", "Compare SN")
        self.swVersion = NSTextField(self.ui, "swVersion", "1.0")
        self.FgsnTextField = NSTextField(self.ui, "FgsnTextField")
        self.UcsnTextField = NSTextField(self.ui, "UcsnTextField")  
        self.ResultTextField = NSTextField(self.ui, "ResultTextField")
        self.Result2TextField = NSTextField(self.ui, "Result2TextField")
        self.TotalTextField = NSTextField(self.ui, "TotalTextField")
        self.PassTextField = NSTextField(self.ui, "PassTextField")
        self.FailTextField = NSTextField(self.ui, "FailTextField")
        self.CompareBtn = NSTextField(self.ui, "CompareBtn")

        self._flow = Flow()
        self._plist_helper = PlistHelper()
        self._side = 0
        self._is_test_log = True
        self._i_line = 0
        self._i_total_count = 0
        self._i_pass_count = 0
        self._i_fail_count = 0
        self._start_time = ""
        self._stop_time = ""
        self._uopcheck = True
        self._uploadmes = True
        self._f_test_sec = 2.0
        self._correct_setting = True
        self._setting_message = ""
        self.stop_lock = threading.Lock()
        self._should_stop = False
        self._busy = False  
        self._busy_lock = threading.Lock()
        self._cycle_start = datetime.datetime.now()
        self.timer = None
        self._delay_time = 5000000

        self.view_did_load()
        self.view_did_appear()

    def fgsn_action(self, sender=None):
        if self._correct_setting is False:
            self.ResultTextField.string_value = self._setting_message
            self.ResultTextField.text_color = "red"
            return

        if len(self.FgsnTextField.string_value) == 0:
            self.FgsnTextField.become_first_responder()
            return

        DispatchQueue.main.async_after(float(self._delay_time // 1000), lambda: self.compare_sn())

    def compare_sn(self):
        if len(self.FgsnTextField.string_value) == 0:
            self.FgsnTextField.become_first_responder()
            self.ResultTextField.string_value = "DUT SN is empty"
            self.ResultTextField.text_color = "blue"
            return

        with self._busy_lock:
            if self._busy:
                return
            self._busy = True

        dut_sn = self.FgsnTextField.string_value.strip()
        cycle_start = datetime.datetime.now()
        self._cycle_start = cycle_start
        self.CompareBtn.is_enabled = False
        self.ResultTextField.string_value = "Reading DUT SN..."
        self.ResultTextField.text_color = "yellow"
        self.ResultTextField.font_size = 30
        self.Result2TextField.string_value = "Testing"
        self.Result2TextField.background_color = "yellow"
        self._flow.gn_inited = False

        def work():
            TestLog.reset_cycle() 
            self._flow.disconnect_all_uart()

            self.stop_lock.acquire()
            self._should_stop = False
            self.stop_lock.release()

            read_sn = self._read_dut_sn()
            retries = 2  
            while is_read_error(read_sn) and retries > 0:
                retries -= 1
                self._flow.disconnect_all_uart()  
                usleep(1000000)
                read_sn = self._read_dut_sn()

            if is_read_error(read_sn):
                self._flow.disconnect_all_uart()
                reason = read_sn if read_sn else "no serial number returned"
                if self._is_test_log is True:
                    TestLog.record(message="Compare: DUT SN read FAIL: %s" % reason)

                def show_fail():
                    self._i_total_count += 1
                    self._i_fail_count += 1
                    self.ResultTextField.string_value = "DUT SN read FAIL: %s" % reason
                    self.ResultTextField.text_color = "red"
                    self.ResultTextField.font_size = 24
                    self.Result2TextField.string_value = "FAIL"
                    self.Result2TextField.background_color = "red"

                self._finish_cycle(read_sn=read_sn, cycle_start=cycle_start, update_ui=show_fail)
                return

            self._flow.gn_inited = False
            matched = read_sn == dut_sn
            if self._is_test_log is True:
                TestLog.record(message="Compare: readSN %s, DUT_SN %s, %s" % (
                    read_sn, dut_sn, "PASS" if matched else "FAIL"))

            def show_result():
                self._i_total_count += 1
                if matched:
                    self.ResultTextField.string_value = "readSN is %s, PASS" % read_sn
                    self.ResultTextField.text_color = "green"
                    self.ResultTextField.font_size = 30
                    self.Result2TextField.string_value = "PASS"
                    self.Result2TextField.background_color = "green"
                    self._i_pass_count += 1
                else:
                    self.ResultTextField.string_value = "readSN is %s, DUT_SN is %s, FAIL" % (read_sn, dut_sn)
                    self.ResultTextField.text_color = "red"
                    self.ResultTextField.font_size = 24
                    self.Result2TextField.string_value = "FAIL"
                    self.Result2TextField.background_color = "red"
                    self._i_fail_count += 1

            self._finish_cycle(read_sn=read_sn, cycle_start=cycle_start, update_ui=show_result)

        DispatchQueue.global_async(work)

    def _read_dut_sn(self):
        if self._side == 0 or self._side == 1:
            return self._flow.get_bud_sn(plist_helper=self._plist_helper, is_test_log=self._is_test_log)
        return self._flow.get_case_sn(plist_helper=self._plist_helper, is_test_log=self._is_test_log)

    def _finish_cycle(self, read_sn, cycle_start, update_ui):
        self._flow.disconnect_all_uart()

        def run():
            update_ui()
            self.TotalTextField.string_value = "%d" % self._i_total_count
            self.PassTextField.string_value = "%d" % self._i_pass_count
            self.FailTextField.string_value = "%d" % self._i_fail_count
            self.FgsnTextField.string_value = ""
            self.FgsnTextField.become_first_responder()
            self.CompareBtn.is_enabled = False
            if self._is_test_log is True:
                TestLog.save_log(sn=read_sn, start_time=cycle_start)
            with self._busy_lock:
                self._busy = False

        DispatchQueue.main.async_(run)

    def compare_action(self, sender=None):
        DispatchQueue.main.async_after(float(self._delay_time // 1000), lambda: self.compare_sn())

    def run_action(self, sender=None):
        self.FgsnTextField.resign_first_responder()
        self.UcsnTextField.resign_first_responder()

        ucsn_count = 0
        result = 0
        message = ""
        read_sn = ""

        if self._side == 0 or self._side == 1:
            ucsn_count = 21
        elif self._side == 2:
            ucsn_count = 13
        else:
            self._side = 0
            ucsn_count = 21

        if len(self.UcsnTextField.string_value) != ucsn_count:
            self.ResultTextField.string_value = "Invalid Compare SN"
            self.ResultTextField.text_color = "yellow"
            self.restart_clear_ui()
            return

        if len(self.UcsnTextField.string_value) == ucsn_count:
            self._i_total_count += 1
            self._start_time = _percent_encode_query(
                Utility.date_to_string(date=datetime.datetime.now(), format="yyyy-MM-dd HH:mm:ss"))
            b_read_sn = self._plist_helper.get_read_sn()
            if b_read_sn:
                if self._side == 0 or self._side == 1:
                    self.ResultTextField.string_value = "Reading DUT SN..."
                    self.ResultTextField.text_color = "yellow"
                    read_sn = self._flow.get_bud_sn(plist_helper=self._plist_helper, is_test_log=self._is_test_log)
                else:
                    self.ResultTextField.string_value = "Reading DUT SN..."
                    self.ResultTextField.text_color = "yellow"
                    read_sn = self._flow.get_case_sn(plist_helper=self._plist_helper, is_test_log=self._is_test_log)
                if read_sn != self.FgsnTextField.string_value:
                    self.ResultTextField.string_value = "readSN is %s, DUT_SN is %s" % (
                        read_sn, self.FgsnTextField.string_value)
                    self.ResultTextField.text_color = "red"
                    self.ResultTextField.font_size = 20
                    self._i_fail_count += 1
                    self._reset_timer_schedule()
                    return
                else:
                    self.ResultTextField.string_value = "readSN is %s, PASS" % read_sn
                    self.ResultTextField.text_color = "green"

            if self._uopcheck is True:
                message = self._flow.checkuop(plist_helper=self._plist_helper, fgsn=self.FgsnTextField.string_value)
                if message != "UOP OK":
                    self.ResultTextField.string_value = message
                    self.ResultTextField.text_color = "red"
                    self.ResultTextField.font_size = 24
                    self._reset_timer_schedule()
                    return

            result = self._flow.ucaction(plist_helper=self._plist_helper, fgsn=self.FgsnTextField.string_value,
                                         ucsn=self.UcsnTextField.string_value)
            if result == 0:
                self.ResultTextField.string_value = "Compare SN PASS"
                self.ResultTextField.text_color = "green"
                self._i_pass_count += 1
            else:
                self.ResultTextField.string_value = "Compare SN FAIL"
                self.ResultTextField.text_color = "red"
                self._i_fail_count += 1
            if self._uploadmes is False:
                self._reset_timer_schedule()
                self.TotalTextField.string_value = "%d" % self._i_total_count
                self.PassTextField.string_value = "%d" % self._i_pass_count
                self.FailTextField.string_value = "%d" % self._i_fail_count
                if self._is_test_log is True:
                    TestLog.save_log(sn=self.FgsnTextField.string_value, start_time=datetime.datetime.now())
                return

            self._stop_time = _percent_encode_query(
                Utility.date_to_string(date=datetime.datetime.now(), format="yyyy-MM-dd HH:mm:ss"))
            if self._uploadmes is True:
                result = self._flow.add_record(plist_helper=self._plist_helper,
                                               fgsn=self.FgsnTextField.string_value,
                                               ucsn=self.UcsnTextField.string_value, result=result,
                                               start_time=self._start_time, stop_time=self._stop_time,
                                               version=self.swVersion.string_value)
                if result == 0:
                    self.ResultTextField.string_value = "UploadMES PASS"
                    self.ResultTextField.text_color = "green"
                else:
                    self.ResultTextField.string_value = "UploadMES FAIL"
                    self.ResultTextField.text_color = "red"
                self._reset_timer_schedule()

            self.TotalTextField.string_value = "%d" % self._i_total_count
            self.PassTextField.string_value = "%d" % self._i_pass_count
            self.FailTextField.string_value = "%d" % self._i_fail_count
            if self._is_test_log is True:
                TestLog.save_log(sn=self.FgsnTextField.string_value, start_time=datetime.datetime.now())

    def _reset_timer_schedule(self):
        if self.timer is not None:
            self.timer.invalidate()
        self.timer = Timer.scheduled_timer(with_time_interval=float(self._f_test_sec), repeats=False,
                                           block=lambda: self.restart_clear_ui())

    def reset_action(self, sender=None):
        self._i_total_count = 0
        self._i_pass_count = 0
        self._i_fail_count = 0
        self.TotalTextField.string_value = "%d" % self._i_total_count
        self.PassTextField.string_value = "%d" % self._i_pass_count
        self.FailTextField.string_value = "%d" % self._i_fail_count
        self.FgsnTextField.become_first_responder()

    def show_basic_config(self):
        self.show_project()
        self.show_side()
        self.show_version()

        DispatchQueue.main.async_(lambda: self.FgsnTextField.become_first_responder())

        self.ResultTextField.string_value = "Ready"
        self.ResultTextField.text_color = "black"
        self.ResultTextField.background_color = "clear"
        self.check_setting()
        self._is_test_log = self._plist_helper.get_testlog()
        self._uopcheck = self._plist_helper.get_check_uop()
        self._uploadmes = self._plist_helper.get_upload_mes()
        self._f_test_sec = self._plist_helper.get_test_interval()
        self._delay_time = self._plist_helper.get_delay()
        self.TotalTextField.string_value = "%d" % self._i_total_count
        self.PassTextField.string_value = "%d" % self._i_pass_count
        self.FailTextField.string_value = "%d" % self._i_fail_count

        self.refresh_ui()

    def refresh_ui(self):
        self.CompareBtn.is_enabled = False
        self.FgsnTextField.become_first_responder()

    def restart_clear_ui(self):
        self.FgsnTextField.string_value = ""
        self.CompareBtn.is_enabled = False
        DispatchQueue.main.async_(lambda: self.FgsnTextField.become_first_responder())

    def show_side(self):
        self._side = self._plist_helper.get_side()
        self._i_line = self._plist_helper.get_line()

        if self._i_line < 1:
            self._i_line = 1

        if self._side == 0:
            self.CompareSNField.string_value = "Compare SN L" + str(self._i_line)
        elif self._side == 1:
            self.CompareSNField.string_value = "Compare SN R" + str(self._i_line)
        elif self._side == 2:
            self.CompareSNField.string_value = "Compare SN Case" + str(self._i_line)
        else:
            self.CompareSNField.string_value = "Compare SN Side " + str(self._side)

    def show_project(self):
        self.ProjectTextField.string_value = self._plist_helper.get_project()

    def check_setting(self):
        project = self._plist_helper.get_project()
        side = self._plist_helper.get_side()
        message = ""

        if project not in VALID_PROJECTS:
            message = WRONG_PROJECT_MESSAGE
        elif side not in VALID_SIDES:
            message = WRONG_SIDE_MESSAGE
        elif project in ("B768", "B868E", "B868M") and side == 2:
            message = "Wrong project and side setting, please check again."
        elif project in ("B735", "B735M", "B735E") and side != 2:
            message = "Wrong project and side setting, please check again."

        if message:
            self._correct_setting = False
            self._setting_message = message
            self.ResultTextField.string_value = message
            self.ResultTextField.text_color = "red"
            self.ResultTextField.font_size = 24
        else:
            self._correct_setting = True
            self._setting_message = ""

    def show_version(self):
        self.swVersion.string_value = Utility.get_sw_version()

    def view_did_load(self):
        self.ResultTextField.font_size = 30
        self.show_basic_config()

    def view_did_appear(self):
        self.refresh_ui()

    def view_will_disappear(self):
        self.stop_lock.acquire()
        self._should_stop = True
        self.stop_lock.release()
        self._flow.disconnect_all_uart()
