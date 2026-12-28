from __future__ import print_function, division

import plistlib

from foundation import Bundle
from utility import Utility


def _read_plist(handle):
    """plistlib.readPlist (Python 2.7) / plistlib.load (Python 3)."""
    if hasattr(plistlib, "readPlist"):
        return plistlib.readPlist(handle)
    return plistlib.load(handle) 


class PlistHelper(object):

    def __init__(self):
        self._plist_info = {}

        self._plist_info = self._get_plist(by="Equipment")

    def _get_plist(self, by):
        plist_name = by
        data = {}
        plist_path = Bundle.main.path(plist_name, "plist")
        if plist_path is None:
            Utility.dialog_ok(message="%s.plist is not found" % plist_name, text="")
            raise SystemExit("%s.plist is not found" % plist_name)

        try:  
            with open(plist_path, "rb") as handle:
                data = _read_plist(handle)
        except Exception as error:  
            print("Error reading %s.plist: %s" % (plist_name, error))

        return data

    def get_project(self):
        return str(self._plist_info["Project"])

    def get_side(self):
        return int(self._plist_info["Side"])

    def get_line(self):
        return min(max(int(self._plist_info["LINE"]), 1), 3)

    def get_testlog(self):
        return bool(self._plist_info["TestLog"])

    def get_check_uop(self):
        return bool(self._plist_info["CheckUOP"])

    def get_upload_mes(self):
        return bool(self._plist_info["UploadMES"])

    def get_read_sn(self):
        return bool(self._plist_info["ReadSN"])

    def get_spartan(self):
        return bool(self._plist_info["Spartan"])

    def get_py_path(self):
        return str(self._plist_info["PYPath"])

    def get_gn_path(self):
        return str(self._plist_info["GNPath"])

    def get_path(self):
        return str(self._plist_info["Path"])

    def get_location_id(self):
        return str(self._plist_info["LocationID"])

    def get_print_dev(self):
        return str(self._plist_info["PrintDev"])

    def get_test_interval(self):
        return float(self._plist_info["TestInterval"])

    def get_delay(self):
        return int(self._plist_info["Delay"])

    def get_uc_black_list(self):
        return bool(self._plist_info["UcBlackList"])

    def get_fw_check_enable(self):
        return bool(self._plist_info["FWCheck_Enable"])

    def get_case_fw_bank1(self):
        return str(self._plist_info["CaseFWBank1"])

    def get_case_fw_bank2(self):
        return str(self._plist_info["CaseFWBank2"])

    def get_bud_fw_diag(self):
        return str(self._plist_info["BudFW_Diag"])

    def get_bud_volt_check_enable(self):
        return bool(self._plist_info["BudVoltCheck_Enable"])

    def get_bud_volt_lower(self):
        return str(self._plist_info["BudVolt_LowerLimit"])

    def get_bud_volt_upper(self):
        return str(self._plist_info["BudVolt_UpperLimit"])
