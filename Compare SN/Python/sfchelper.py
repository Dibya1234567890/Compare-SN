from __future__ import print_function, division

from httprequest import HttpRequest
from testlog import TestLog


def _tsid_for(side, project, line):
    if side == 0:
        return ("FXHD_B02-2FT-01L_%d_STATION165" % line) if project == "B768" else ("FXHD_A03-2FT-01L_%d_STATION270" % line)
    elif side == 1:
        return ("FXHD_B02-2FT-01R_%d_STATION165" % line) if project == "B768" else ("FXHD_A03-2FT-01R_%d_STATION270" % line)
    else:
        return ("FXHD_B02-2FT-01_%d_STATION500" % line) if project == "B735" else ("FXHD_A03-2FT-02_%d_STATION500" % line)


class SfcHelper(object):

    @staticmethod
    def get_sfc_info(sfc_url, tsid, sn, command):

        print("Request start")

        message = ""
        if sn != "" and tsid != "":
            url_string = "%s?sn=%s&c=QUERY_RECORD&tsid=%s&%s" % (sfc_url, sn, tsid, command)
            http_request = HttpRequest()
            result = http_request.get(sfc_url=url_string)
            response = result[1]

            print("Request: %s" % url_string)

            if len(response) == 0:
                message = "UOP FAIL"
            else:
                message = response
        else:
            message = "SN & tsid error"
        print("Response: %s" % message)
        return message

    @staticmethod
    def get_sfc_info2(sfc_url, gs_sn, gs_mfgno, line, testlog):
        print("Request start")

        message = ""
        if gs_sn != "" and gs_mfgno != "":
            url_string = "%s?gs_sn=%s&gs_mfgno=%s&tsid=%s" % (sfc_url, gs_sn, gs_mfgno, line)
            http_request = HttpRequest()
            result = http_request.get(sfc_url=url_string)
            response = result[1]

            print("Request: %s" % url_string)
            if testlog is True:
                TestLog.record(message="Request: %s" % url_string)

            if len(response) == 0:
                message = "No Response"
            else:
                message = response
        else:
            message = "GS_SN or GS_MFGNO is empty!!"
        print("Response: %s" % message)
        if testlog is True:
            TestLog.record(message="Response: %s" % message)
        return message

    @staticmethod
    def get_sfc_info3(sfc_url, gs_mfgno, line, testlog):
        print("Request start")

        message = ""
        if gs_mfgno != "":
            url_string = "%s?gs_mfgno=%s&tsid=%s" % (sfc_url, gs_mfgno, line)
            http_request = HttpRequest()
            result = http_request.get(sfc_url=url_string)
            response = result[1]

            print("Request: %s" % url_string)
            if testlog is True:
                TestLog.record(message="Request: %s" % url_string)
            if len(response) == 0:
                message = "No Response"
            else:
                message = response
        else:
            message = "GS_MFGNO is empty!!"
        print("Response: %s" % message)
        if testlog is True:
            TestLog.record(message="Response: %s" % message)
        return message

    @staticmethod
    def get_sfc_uop(sfc_url, project, fgsn, side, line, testlog):

        print("UOP start")
        message = ""
        tsid = _tsid_for(side, project, line)

        if fgsn != "":
            url_string = "%s?p=unit_process_check&c=QUERY_RECORD&sn=%s&tsid=%s" % (sfc_url, fgsn, tsid)
            http_request = HttpRequest()
            result = http_request.get(sfc_url=url_string)
            response = result[1]

            if testlog is True:
                TestLog.record(message="Request: %s" % url_string)
            if len(response) == 0:
                message = "No Response"
            else:
                message = response

        if testlog is True:
            TestLog.record(message="Response: %s" % message)
        return message

    @staticmethod
    def get_sfc_binding(sfc_url, project, fgsn, ucsn, side, line, testlog):
        print("Binding start")
        message = ""
        tsid = _tsid_for(side, project, line)
        print(tsid)
        print("in binding, fgsn is %s, ucsn is %s" % (fgsn, ucsn))
        if fgsn != "" and ucsn != "":
            url_string = "%s?p=SnBindFixture&c=QUERY_RECORD&sn=%s&fixture=%s&tsid=%s" % (sfc_url, fgsn, ucsn, tsid)
            http_request = HttpRequest()
            result = http_request.get(sfc_url=url_string)
            response = result[1]

            print("Request: %s" % url_string)
            print("response: %s" % response)
            if testlog is True:
                TestLog.record(message="Request: %s" % url_string)
            if len(response) == 0:
                message = "No Response"
            else:
                message = response

        print("Response: %s" % message)
        if testlog is True:
            TestLog.record(message="Response: %s" % message)
        return message

    @staticmethod
    def get_sfc_record(sfc_url, project, fgsn, ucsn, side, line, result, start_time, stop_time, version, testlog):
        print("AddRecord start")
        station_name = ""
        message = ""
        tsid = _tsid_for(side, project, line)

        if side == 0:
            station_name = "FT050"
        elif side == 1:
            station_name = "FT050"
        else:
            station_name = "FT345"
        print(tsid)
        print("in add_record, fgsn is %s, ucsn is %s" % (fgsn, ucsn))

        if fgsn != "":
            url_string = ("%s?result=%s&c=ADD_RECORD&product=%s&test_station_name=%s&station_id=%s&sw_version=V%s"
                          "&audit_mode=0&start_time=%s&stop_time=%s&sn=%s&fixture_id=%s&test_head_id=group1") % (
                sfc_url, result, project, station_name, tsid, version, start_time, stop_time, fgsn, ucsn)

            http_request = HttpRequest()
            http_result = http_request.get(sfc_url=url_string)

            response = http_result[1]

            print("Request: %s" % url_string)
            print("response: %s" % response)
            if testlog is True:
                TestLog.record(message="Request: %s" % url_string)
            if len(response) == 0:
                message = "No Response"
            else:
                message = response

        print("Response: %s" % message)
        if testlog is True:
            TestLog.record(message="Response: %s" % message)
        return message

    @staticmethod
    def post_sfc_info(sfc_url, tsid, sn, command):

        print("Request start")

        message = ""
        if sn != "" and tsid != "":

            temp_command = ""
            temps = [p for p in command.split("=") if p != ""]
            if len(temps) > 1:
                temp_command = temps[1]
            params = {"sn": sn, "c": "QUERY_RECORD", "tsid": tsid, "p": temp_command}
            http_request = HttpRequest()
            result = http_request.post(sfc_url=sfc_url, params=params)
            response = result[1]

            if len(response) == 0:
                message = "UOP FAIL"
            else:
                message = response
        else:
            message = "SN & tsid error"

        return message
