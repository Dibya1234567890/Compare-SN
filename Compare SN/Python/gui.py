from __future__ import print_function, division

import os

try:  
    import Tkinter as tk
    import tkFont as tkfont
except ImportError:  
    import tkinter as tk
    import tkinter.font as tkfont

from compat import to_native
from foundation import Bundle, DispatchQueue

WINDOW_TITLE = "Compare SN Developed by SAMAL"
WINDOW_WIDTH = 874
WINDOW_HEIGHT = 620

WINDOW_BG = "#ececec"
TEXT = "#262626"
FIELD_BG = "#ffffff"
BORDER = "#b8b8b8"
FRAME = "#a9a9a9"

NS_COLORS = {
    "black": "#000000",
    "red": "#ff0000",
    "green": "#00ff00",
    "blue": "#0000ff",
    "yellow": "#ffff00",
    "clear": WINDOW_BG,
}
OUTLINED = ("yellow", "green")  

POLL_MS = 40


def _font(size, family="Helvetica Neue"):
    return tkfont.Font(family=family, size=-int(size))  


class StatusText(tk.Canvas):
    def __init__(self, master, width, height, anchor="w", wrap=True, default_size=15):
        tk.Canvas.__init__(self, master, width=width, height=height, bg=FIELD_BG, highlightthickness=1,
                           highlightbackground=BORDER, bd=0)
        self._box_w, self._box_h = width, height
        self._text_anchor, self._text_wrap = anchor, wrap
        self._default_size = default_size
        self._last = None

    def set(self, text, color, size, background):
        text = to_native(text)
        key = (text, color, size, background)
        if key == self._last:
            return
        self._last = key
        self.delete("all")
        self.configure(bg=NS_COLORS.get(background, background) if background else FIELD_BG)
        fill = NS_COLORS.get(color, color) if color else TEXT
        font = _font(size or self._default_size)
        x = 6 if self._text_anchor == "w" else self._box_w / 2
        kw = dict(text=text, font=font, anchor=self._text_anchor if self._text_anchor == "w" else "center",
                  justify="left" if self._text_anchor == "w" else "center")
        if self._text_wrap:
            kw["width"] = self._box_w - 12
        y = self._box_h / 2
        if color in OUTLINED:
            for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1), (0, -1), (0, 1), (-1, 0), (1, 0)):
                self.create_text(x + dx, y + dy, fill="#000000", **kw)
        self.create_text(x, y, fill=fill, **kw)


class CompareSNWindow(object):

    def __init__(self, view_controller, on_quit):
        self.vc = view_controller
        self.on_quit = on_quit
        self.ui = view_controller.ui
        self._rev = -1
        self._focus_rev = -1
        self._value_rev = -1

        root = self.root = tk.Tk()
        root.title(WINDOW_TITLE)
        root.configure(bg=WINDOW_BG)
        root.resizable(False, False)
        x = max(0, (root.winfo_screenwidth() - WINDOW_WIDTH) // 2)
        y = max(0, (root.winfo_screenheight() - WINDOW_HEIGHT) // 3)
        root.geometry("%dx%d+%d+%d" % (WINDOW_WIDTH, WINDOW_HEIGHT, x, y))
        root.protocol("WM_DELETE_WINDOW", self._close)
        try:
            root.createcommand("tk::mac::Quit", self._close)
        except tk.TclError:
            pass

        res = Bundle.main.resource_path
        self._images = []
        self._set_app_icon(res, "icon_512")
        self._build(res, "fit_logo_ui")
        self.root.after(POLL_MS, self._poll)
        self.root.after(300, self.fgsn.focus_force)

    def _place(self, widget, left, top, width, height):
        widget.place(x=left, y=top, width=width, height=height)
        return widget

    def _label(self, text, left, top, width, height, size, anchor="w"):
        label = tk.Label(self.root, text=text, bg=WINDOW_BG, fg=TEXT, font=_font(size), anchor=anchor, bd=0)
        return self._place(label, left, top, width, height)

    def _box(self, left, top, width, height):
        box = tk.Frame(self.root, bg=WINDOW_BG, highlightthickness=1, highlightbackground=FRAME, bd=0)
        return self._place(box, left, top, width, height)

    @staticmethod
    def _load_image(res, name):
        for ext in ("png", "gif"):
            path = os.path.join(res, "%s.%s" % (name, ext))
            if not os.path.isfile(path):
                continue
            try:
                return tk.PhotoImage(file=path)
            except tk.TclError:
                continue  
        return None
    

    def _build(self, res, logo_name):
        self._box(20, 20, 834, 250)
        image = self._load_image(res, logo_name)

        if image is not None:
            self._images.append(image)
            tk.Label(self.root, image=image, bg=WINDOW_BG, bd=0, anchor="w").place(x=22, y=27, width=216, height=121)
        self.project = self._label("", 254, 64, 160, 47, 40)
        self.title_field = self._label("Compare SN", 418, 64, 416, 47, 40)
        self._label("Version:", 732, 35, 61, 21, 13, "center")
        self.version = self._label("1.0.0", 797, 35, 43, 21, 13, "center")

        self._box(20, 166, 834, 339)
        self._label("SN:", 53, 180, 200, 35, 30)
        self.fgsn_var = tk.StringVar()
        self.fgsn = tk.Entry(self.root, textvariable=self.fgsn_var, font=_font(22), bg=FIELD_BG, fg=TEXT,
                             insertbackground=TEXT, highlightthickness=2, highlightbackground=BORDER,
                             highlightcolor="#3b99fc", relief="flat", bd=0)
        self._place(self.fgsn, 268, 185, 559, 30)
        if hasattr(self.fgsn_var, "trace_add"): 
            self.fgsn_var.trace_add("write", self._on_typed)
        else:  
            self.fgsn_var.trace("w", self._on_typed)
        self.fgsn.bind("<Return>", self._on_enter)
        self.fgsn.bind("<KP_Enter>", self._on_enter)


        self.compare_btn = tk.Button(self.root, text="Compare", font=_font(18), state="disabled", takefocus=0,
                                     command=lambda: self._action(self.vc.compare_action))
        self._place(self.compare_btn, 48, 228, 110, 32)
        self.reset_btn = tk.Button(self.root, text="Reset", font=_font(18), takefocus=0,
                                   command=lambda: self._action(self.vc.reset_action))
        self._place(self.reset_btn, 48, 301, 110, 32)

        self.result2 = self._place(StatusText(self.root, 100, 40, anchor="center", wrap=False, default_size=24), 55, 381, 100, 40)
        self.result = self._place(StatusText(self.root, 559, 115, default_size=30), 268, 306, 559, 115)


        self._label("Total:", 22, 547, 63, 24, 20)
        self.total = self._place(StatusText(self.root, 96, 21, wrap=False), 129, 549, 96, 21)
        self._label("Pass:", 314, 547, 51, 24, 20)
        self.passed = self._place(StatusText(self.root, 96, 21, wrap=False), 440, 549, 96, 21)
        self._label("Fail:", 656, 547, 39, 24, 20)
        self.failed = self._place(StatusText(self.root, 96, 21, wrap=False), 758, 545, 96, 21)

    def _set_app_icon(self, res, name):
        icon = self._load_image(res, name)
        if icon is None:
            return
        self._images.append(icon)
        try:
            self.root.tk.call("wm", "iconphoto", self.root._w, "-default", icon)
        except Exception:
            pass

    def _on_typed(self, *_):
        field = self.vc.FgsnTextField
        field.set_string_value_from_ui(to_native(self.fgsn_var.get()))

    def _on_enter(self, _event=None):
        self.vc.FgsnTextField.set_string_value_from_ui(to_native(self.fgsn_var.get()))
        DispatchQueue.main.async_(lambda: self.vc.fgsn_action(None))
        return "break"

    def _action(self, handler):
        DispatchQueue.main.async_(lambda: handler(None))
        self.fgsn.focus_set()

    def _close(self):
        self.root.withdraw()
        self.on_quit()

    def _poll(self):
        try:
            self._render()
        except tk.TclError:
            return  
        self.root.after(POLL_MS, self._poll)

    def _render(self):
        state = self.ui.snapshot()
        F = state["fields"]
        if state["rev"] != self._rev:
            self._rev = state["rev"]

            def plain(widget, name):
                f = F[name]
                widget.configure(text=f["value"], fg=NS_COLORS.get(f["textColor"], f["textColor"]) if f["textColor"] else TEXT)

            plain(self.project, "ProjectTextField")
            plain(self.title_field, "CompareSNField")
            plain(self.version, "swVersion")

            for widget, name in ((self.result, "ResultTextField"), (self.result2, "Result2TextField"),
                                 (self.total, "TotalTextField"), (self.passed, "PassTextField"),
                                 (self.failed, "FailTextField")):
                f = F[name]
                widget.set(f["value"], f["textColor"], f["fontSize"], f["backgroundColor"])

            self.compare_btn.configure(state="normal" if F["CompareBtn"]["enabled"] else "disabled")

            fg = F["FgsnTextField"]
            if fg["valueRev"] != self._value_rev:
                self._value_rev = fg["valueRev"]
                if to_native(self.fgsn_var.get()) != fg["value"]:
                    self.fgsn_var.set(fg["value"])
                    self.vc.FgsnTextField.set_string_value_from_ui(fg["value"])

            if state["focusRev"] != self._focus_rev:
                self._focus_rev = state["focusRev"]
                self.fgsn.focus_set()
                self.fgsn.icursor("end")

    def run(self):
        self.root.mainloop()
