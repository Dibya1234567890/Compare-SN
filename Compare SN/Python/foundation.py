from __future__ import print_function, division

import os
import threading
import traceback

try:
    import Queue as queue  
except ImportError:  
    import queue


def python_split(text, separator):
    return [part for part in text.split(separator) if part != ""]


class Bundle(object):

    def __init__(self):
        self.resource_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    def path(self, for_resource, of_type):
        candidate = os.path.join(self.resource_path, "%s.%s" % (for_resource, of_type))
        return candidate if os.path.isfile(candidate) else None


Bundle.main = Bundle()


class NotificationCenter(object):

    def __init__(self):
        self._observers = {}
        self._lock = threading.Lock()

    def add_observer(self, name, callback):
        with self._lock:
            self._observers.setdefault(name, []).append(callback)

    def post(self, name, obj=None, user_info=None):
        with self._lock:
            callbacks = list(self._observers.get(name, []))
        for callback in callbacks:
            try:
                callback(user_info or {})
            except Exception:
                traceback.print_exc()


NotificationCenter.default = NotificationCenter()


def _daemon_thread(target, name):
    thread = threading.Thread(target=target, name=name)
    thread.daemon = True  
    return thread


class _MainQueue(object):

    def __init__(self):
        self._queue = queue.Queue()
        self._thread = _daemon_thread(self._run, "main-queue")
        self._thread.start()

    def _run(self):
        while True:
            block = self._queue.get()
            try:
                block()
            except Exception:
                traceback.print_exc()

    def async_(self, block):
        self._queue.put(block)

    def async_after(self, delay, block):
        timer = threading.Timer(delay, lambda: self._queue.put(block))
        timer.daemon = True
        timer.start()
        return timer


class DispatchQueue(object):
    main = _MainQueue()

    @staticmethod
    def global_async(block):
        def runner():
            try:
                block()
            except Exception:
                traceback.print_exc()

        thread = _daemon_thread(runner, "global-queue")
        thread.start()
        return thread


class Timer(object):

    def __init__(self, interval, repeats, block):
        self._interval = interval
        self._repeats = repeats
        self._block = block
        self._valid = True
        self._timer = None
        self._schedule()

    def _schedule(self):
        self._timer = threading.Timer(self._interval, self._fire)
        self._timer.daemon = True
        self._timer.start()

    def _fire(self):
        if not self._valid:
            return

        def run():
            if self._valid:
                self._block()

        DispatchQueue.main.async_(run)
        if self._repeats and self._valid:
            self._schedule()

    def invalidate(self):
        self._valid = False
        if self._timer is not None:
            self._timer.cancel()

    @staticmethod
    def scheduled_timer(with_time_interval, repeats, block):
        return Timer(with_time_interval, repeats, block)
