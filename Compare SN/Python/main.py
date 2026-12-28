from __future__ import print_function, division

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from compat import install_safe_streams  

install_safe_streams()


class AppDelegate(object):

    def __init__(self):
        self.view_controller = None
        self._terminating = False


    def application_will_terminate_and_exit(self):
        if self._terminating:
            return
        self._terminating = True
        try:
            self.view_controller.view_will_disappear()
        except Exception:
            pass
        time.sleep(0.5)
        try:
            sys.stdout.flush()
        except Exception:
            pass
        os._exit(0)

    def run(self):
        from gui import CompareSNWindow
        from viewcontroller import ViewController

        self.view_controller = ViewController()
        window = CompareSNWindow(self.view_controller, self.application_will_terminate_and_exit)
        window.run()
        self.application_will_terminate_and_exit()


def main():
    AppDelegate().run()


if __name__ == "__main__":
    main()
