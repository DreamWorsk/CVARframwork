import subprocess
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

import cv2
from PIL import Image, ImageTk

from framework.i18n import language, load_settings, set_language, set_theme, t, theme, theme_name
from framework.markers import marker_sheet, save_print_sheet, save_route_markers
from framework.package import export_package, import_model
from framework.route import is_builtin, load_route, object_label, save_route

ROOT = Path(__file__).resolve().parent
COLOR_VALUES = {
    "green": [47, 111, 94],
    "copper": [166, 92, 48],
    "blue": [62, 84, 140],
}
COLOR_HEX = {
    "green": "#2f6f5e",
    "copper": "#a65c30",
    "blue": "#3e548c",
}
OBJECT_KEYS = ("cube", "pyramid", "hearthstone", "waver", "owl")
ROW_H = 30
FONT = "Segoe UI"


class Editor(tk.Tk):
    def __init__(self):
        super().__init__()
        load_settings()
        self.geometry("1360x800")
        self.minsize(1120, 700)
        self.project_path = None
        self.points = []
        self.selected = None
        self.marker_photo = None
        self.color_swatches = {}
        self.camera_id = "live"
        self._traces = False

        self.title_var = tk.StringVar()
        self.point_title = tk.StringVar()
        self.marker_id = tk.StringVar(value="0")
        self.object_title = tk.StringVar()
        self.model_path = tk.StringVar(value="")
        self.color_name = tk.StringVar(value="green")
        self.camera_name = tk.StringVar()

        self._rebuild()
        if not self._traces:
            self.marker_id.trace_add("write", lambda *_: self.update_marker_preview())
            self.object_title.trace_add("write", lambda *_: self._on_object_changed())
            self.color_name.trace_add("write", lambda *_: self._refresh_swatches())
            self.title_var.trace_add("write", lambda *_: self.draw_viewport())
            self._traces = True
        demo = ROOT / "routes" / "demo_museum.yaml"
        if demo.is_file():
            self.load_path(demo)
        else:
            self.new_project()

    @property
    def C(self):
        return theme()

    def _rebuild(self):
        status_text = self.status.cget("text") if getattr(self, "status", None) else ""
        for child in self.winfo_children():
            child.destroy()
        self.color_swatches = {}
        colors = self.C
        self.title(t("app.title"))
        self.configure(bg=colors["bg"])
        self._sync_camera_label()
        if self.object_title.get() not in self._object_labels():
            self.object_title.set(t("object.owl"))
        self._build_menu()
        self._build()
        if self.selected is not None and self.points:
            self.load_form(self.points[self.selected])
        self.refresh_list()
        if status_text:
            self._set_status(status_text)

    def change_language(self, lang: str):
        object_id = self.current_object()
        set_language(lang)
        if is_builtin(object_id):
            self.object_title.set(t(f"object.{object_id}"))
        else:
            self.object_title.set(t("object.custom"))
            self.model_path.set(object_id)
        self._rebuild()

    def change_theme(self, name: str):
        set_theme(name)
        self._rebuild()

    def _sync_camera_label(self):
        self.camera_name.set(t("camera.live") if self.camera_id == "live" else t("camera.still"))

    def _object_labels(self):
        return [t(f"object.{key}") for key in OBJECT_KEYS] + [t("object.custom")]

    def _build_menu(self):
        colors = self.C
        menu = tk.Menu(self, tearoff=0, bg=colors["menu"], fg=colors["text"], activebackground=colors["select"], activeforeground=colors["text"], bd=0)
        file_menu = tk.Menu(menu, tearoff=0, bg=colors["menu"], fg=colors["text"], activebackground=colors["select"], activeforeground=colors["text"])
        file_menu.add_command(label=t("file.new"), command=self.new_project, accelerator="Ctrl+N")
        file_menu.add_command(label=t("file.open"), command=self.open_project, accelerator="Ctrl+O")
        file_menu.add_command(label=t("file.demo"), command=self.open_demo)
        file_menu.add_command(label=t("file.open_package"), command=self.open_package)
        file_menu.add_separator()
        file_menu.add_command(label=t("file.save"), command=self.save_project, accelerator="Ctrl+S")
        file_menu.add_command(label=t("file.export"), command=self.export_playable)
        menu.add_cascade(label=t("menu.file"), menu=file_menu)

        route_menu = tk.Menu(menu, tearoff=0, bg=colors["menu"], fg=colors["text"], activebackground=colors["select"], activeforeground=colors["text"])
        route_menu.add_command(label=t("route.add"), command=self.add_point)
        route_menu.add_command(label=t("route.delete"), command=self.delete_point)
        route_menu.add_separator()
        route_menu.add_command(label=t("route.markers"), command=self.export_markers)
        menu.add_cascade(label=t("menu.route"), menu=route_menu)

        play_menu = tk.Menu(menu, tearoff=0, bg=colors["menu"], fg=colors["text"], activebackground=colors["select"], activeforeground=colors["text"])
        play_menu.add_command(label=t("play.run"), command=self.run_project)
        menu.add_cascade(label=t("menu.play"), menu=play_menu)

        view_menu = tk.Menu(menu, tearoff=0, bg=colors["menu"], fg=colors["text"], activebackground=colors["select"], activeforeground=colors["text"])
        lang_menu = tk.Menu(view_menu, tearoff=0, bg=colors["menu"], fg=colors["text"], activebackground=colors["select"], activeforeground=colors["text"])
        lang_menu.add_command(label=t("lang.ru"), command=lambda: self.change_language("ru"))
        lang_menu.add_command(label=t("lang.en"), command=lambda: self.change_language("en"))
        theme_menu = tk.Menu(view_menu, tearoff=0, bg=colors["menu"], fg=colors["text"], activebackground=colors["select"], activeforeground=colors["text"])
        theme_menu.add_command(label=t("theme.dark"), command=lambda: self.change_theme("dark"))
        theme_menu.add_command(label=t("theme.light"), command=lambda: self.change_theme("light"))
        view_menu.add_cascade(label=t("view.language"), menu=lang_menu)
        view_menu.add_cascade(label=t("view.theme"), menu=theme_menu)
        menu.add_cascade(label=t("menu.view"), menu=view_menu)
        self.config(menu=menu)
        self.bind("<Control-n>", lambda _: self.new_project())
        self.bind("<Control-o>", lambda _: self.open_project())
        self.bind("<Control-s>", lambda _: self.save_project())

    def _hover(self, widget, rest, over):
        widget.bind("<Enter>", lambda _: widget.config(bg=over))
        widget.bind("<Leave>", lambda _: widget.config(bg=rest))

    def _tool_button(self, parent, text, command, bg=None, active=None, padx=11):
        colors = self.C
        bg = bg or colors["field"]
        active = active or colors["button_hover"]
        button = tk.Button(
            parent,
            text=text,
            command=command,
            bg=bg,
            fg=colors["text"] if bg not in (colors["play"], colors["apply"]) else "#f4f4f4",
            activebackground=active,
            activeforeground="#f4f4f4" if bg in (colors["play"], colors["apply"]) else colors["text"],
            relief="flat",
            bd=0,
            padx=padx,
            pady=4,
            font=(FONT, 9),
            cursor="hand2",
            highlightthickness=0,
        )
        self._hover(button, bg, active)
        return button

    def _lang_button(self, parent, label, lang):
        colors = self.C
        active = language() == lang
        return self._tool_button(
            parent,
            label,
            lambda: self.change_language(lang),
            bg=colors["select"] if active else colors["field"],
            active=colors["button_hover"],
            padx=8,
        )

    def _section(self, parent, title):
        colors = self.C
        wrap = tk.Frame(parent, bg=colors["panel"], highlightbackground=colors["border"], highlightthickness=1)
        header = tk.Frame(wrap, bg=colors["header"], height=26)
        header.pack(fill="x")
        header.pack_propagate(False)
        tk.Frame(header, bg=colors["accent"], width=3).pack(side="left", fill="y")
        tk.Label(header, text=title, bg=colors["header"], fg=colors["header_text"], font=(FONT, 8, "bold")).pack(side="left", padx=8)
        body = tk.Frame(wrap, bg=colors["panel"])
        body.pack(fill="both", expand=True, padx=10, pady=8)
        return wrap, body

    def _prop(self, parent, label):
        colors = self.C
        row = tk.Frame(parent, bg=colors["panel"])
        row.pack(fill="x", pady=3)
        tk.Label(row, text=label, bg=colors["panel"], fg=colors["muted"], font=(FONT, 8), width=13, anchor="w").pack(side="left")
        cell = tk.Frame(row, bg=colors["panel"])
        cell.pack(side="left", fill="x", expand=True)
        return cell

    def _entry(self, parent, variable):
        colors = self.C
        entry = tk.Entry(
            parent,
            textvariable=variable,
            bg=colors["field"],
            fg=colors["text"],
            insertbackground=colors["text"],
            relief="flat",
            highlightthickness=1,
            highlightbackground=colors["line"],
            highlightcolor=colors["accent"],
            font=(FONT, 10),
        )
        entry.pack(fill="x", ipady=3)
        return entry

    def _dropdown(self, parent, variable, values, command=None):
        colors = self.C
        button = tk.Menubutton(
            parent,
            textvariable=variable,
            bg=colors["field"],
            fg=colors["text"],
            activebackground=colors["button_hover"],
            activeforeground=colors["text"],
            relief="flat",
            highlightthickness=1,
            highlightbackground=colors["line"],
            font=(FONT, 9),
            anchor="w",
            padx=8,
            pady=4,
            cursor="hand2",
        )
        menu = tk.Menu(
            button,
            tearoff=0,
            bg=colors["dropdown"],
            fg=colors["text"],
            activebackground=colors["select"],
            activeforeground=colors["text"],
            bd=0,
            font=(FONT, 9),
        )
        for value in values:
            menu.add_radiobutton(label=value, variable=variable, value=value, command=command)
        button.config(menu=menu)
        return button

    def _chip(self, canvas, x, y, text):
        colors = self.C
        width = 8 * len(text) + 16
        canvas.create_rectangle(x, y, x + width, y + 18, fill=colors["chip"], outline=colors["chip_line"])
        canvas.create_text(x + width / 2, y + 9, text=text, fill=colors["chip_text"], font=(FONT, 8))
        return width

    def _build(self):
        colors = self.C
        toolbar = tk.Frame(self, bg=colors["toolbar"], height=44)
        toolbar.pack(fill="x")
        toolbar.pack_propagate(False)
        inner = tk.Frame(toolbar, bg=colors["toolbar"])
        inner.pack(fill="both", expand=True, padx=8, pady=7)

        mark = tk.Canvas(inner, width=18, height=18, bg=colors["toolbar"], highlightthickness=0)
        mark.create_rectangle(2, 2, 16, 16, fill=colors["accent"], outline="")
        mark.create_rectangle(6, 6, 12, 12, fill=colors["toolbar"], outline="")
        mark.pack(side="left", padx=(0, 8))

        for key, command in (
            ("toolbar.new", self.new_project),
            ("toolbar.open", self.open_project),
            ("toolbar.save", self.save_project),
            ("toolbar.demo", self.open_demo),
        ):
            self._tool_button(inner, t(key), command).pack(side="left", padx=2)
        tk.Frame(inner, bg=colors["line"], width=1).pack(side="left", fill="y", padx=8, pady=1)
        self._tool_button(inner, t("toolbar.markers"), self.export_markers).pack(side="left", padx=2)
        self._tool_button(inner, t("toolbar.package"), self.export_playable).pack(side="left", padx=2)
        tk.Frame(inner, bg=colors["line"], width=1).pack(side="left", fill="y", padx=8, pady=1)
        self._dropdown(
            inner,
            self.camera_name,
            (t("camera.live"), t("camera.still")),
            command=self._on_camera_changed,
        ).pack(side="left", padx=6)
        self._tool_button(inner, t("toolbar.play"), self.run_project, bg=colors["play"], active=colors["play_hover"], padx=16).pack(side="left", padx=8)

        self._lang_button(inner, "EN", "en").pack(side="right", padx=1)
        self._lang_button(inner, "RU", "ru").pack(side="right", padx=1)
        self._tool_button(
            inner,
            t("theme.light") if theme_name() == "dark" else t("theme.dark"),
            lambda: self.change_theme("light" if theme_name() == "dark" else "dark"),
        ).pack(side="right", padx=6)
        tk.Label(inner, text="AR Studio", bg=colors["toolbar"], fg=colors["muted"], font=(FONT, 9, "bold")).pack(side="right", padx=8)

        workspace = tk.PanedWindow(
            self,
            orient=tk.HORIZONTAL,
            bg=colors["bg"],
            sashwidth=4,
            sashrelief="flat",
            bd=0,
            opaqueresize=True,
        )
        workspace.pack(fill="both", expand=True, padx=5, pady=5)

        outliner, outliner_body = self._section(workspace, t("panel.hierarchy"))
        tk.Label(outliner_body, text=t("hierarchy.scene"), bg=colors["panel"], fg=colors["muted"], font=(FONT, 8, "bold")).pack(anchor="w")
        self._entry(outliner_body, self.title_var)
        tk.Label(outliner_body, text=t("hierarchy.points"), bg=colors["panel"], fg=colors["muted"], font=(FONT, 8, "bold")).pack(anchor="w", pady=(10, 4))
        tree_wrap = tk.Frame(outliner_body, bg=colors["field"], highlightbackground=colors["line"], highlightthickness=1)
        tree_wrap.pack(fill="both", expand=True)
        self.tree = tk.Canvas(tree_wrap, bg=colors["field"], highlightthickness=0, bd=0, cursor="hand2")
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<Button-1>", self.on_tree_click)
        self.tree.bind("<Configure>", lambda _: self.refresh_list())
        tools = tk.Frame(outliner_body, bg=colors["panel"])
        tools.pack(fill="x", pady=(8, 0))
        self._tool_button(tools, t("hierarchy.add"), self.add_point).pack(side="left")
        self._tool_button(tools, t("hierarchy.remove"), self.delete_point).pack(side="left", padx=6)
        workspace.add(outliner, minsize=250, width=270)

        viewport, viewport_body = self._section(workspace, t("panel.scene"))
        viewport_body.pack_configure(padx=0, pady=0)
        self.view = tk.Canvas(viewport_body, bg=colors["viewport"], highlightthickness=0, bd=0)
        self.view.pack(fill="both", expand=True)
        self.view.bind("<Configure>", lambda _: self.draw_viewport())
        workspace.add(viewport, minsize=460)

        inspector, inspector_body = self._section(workspace, t("panel.inspector"))
        tk.Label(inspector_body, text=t("inspector.point"), bg=colors["panel"], fg=colors["text"], font=(FONT, 10, "bold")).pack(anchor="w", pady=(0, 6))
        self._entry(self._prop(inspector_body, t("inspector.name")), self.point_title)
        self._entry(self._prop(inspector_body, t("inspector.marker")), self.marker_id)
        self._dropdown(self._prop(inspector_body, t("inspector.object")), self.object_title, self._object_labels()).pack(fill="x")
        model_cell = self._prop(inspector_body, t("inspector.mesh"))
        self._tool_button(model_cell, t("inspector.import"), self.import_model_file).pack(side="left")
        tk.Label(inspector_body, textvariable=self.model_path, bg=colors["panel"], fg=colors["muted"], font=(FONT, 8), anchor="w").pack(fill="x")
        swatch_cell = self._prop(inspector_body, t("inspector.gizmo"))
        for name in COLOR_VALUES:
            chip = tk.Canvas(swatch_cell, width=24, height=24, bg=colors["panel"], highlightthickness=0, cursor="hand2")
            chip.pack(side="left", padx=3)
            chip.bind("<Button-1>", lambda _event, value=name: self.color_name.set(value))
            self.color_swatches[name] = chip
        tk.Label(inspector_body, text=t("inspector.task"), bg=colors["panel"], fg=colors["muted"], font=(FONT, 8, "bold")).pack(anchor="w", pady=(10, 4))
        self.task = tk.Text(
            inspector_body,
            height=7,
            bg=colors["field"],
            fg=colors["text"],
            insertbackground=colors["text"],
            relief="flat",
            highlightthickness=1,
            highlightbackground=colors["line"],
            highlightcolor=colors["accent"],
            font=(FONT, 10),
            wrap="word",
            padx=8,
            pady=8,
        )
        self.task.pack(fill="both", expand=True)
        actions = tk.Frame(inspector_body, bg=colors["panel"])
        actions.pack(fill="x", pady=(8, 0))
        self._tool_button(actions, t("inspector.apply"), self.apply_point, bg=colors["apply"], active=colors["apply_hover"]).pack(fill="x")
        workspace.add(inspector, minsize=270, width=310)

        status = tk.Frame(self, bg=colors["status"], height=24)
        status.pack(fill="x")
        status.pack_propagate(False)
        self.status = tk.Label(status, text="", bg=colors["status"], fg=colors["muted"], font=(FONT, 8), anchor="w")
        self.status.pack(side="left", padx=10)
        self.stats = tk.Label(status, text="", bg=colors["status"], fg=colors["muted"], font=(FONT, 8), anchor="e")
        self.stats.pack(side="right", padx=10)
        self._refresh_swatches()

    def _on_camera_changed(self):
        self.camera_id = "still" if self.camera_name.get() == t("camera.still") else "live"

    def new_project(self):
        self.project_path = None
        self.points = []
        self.selected = None
        self.title_var.set(t("project.untitled"))
        self.refresh_list()
        self.clear_form()
        self._set_status(t("status.new"))

    def open_demo(self):
        self.load_path(ROOT / "routes" / "demo_museum.yaml")

    def open_project(self):
        path = filedialog.askopenfilename(
            initialdir=ROOT / "routes",
            filetypes=[(t("dialog.route"), "*.yaml"), (t("dialog.all"), "*.*")],
        )
        if path:
            self.load_path(path)

    def open_package(self):
        path = filedialog.askdirectory(initialdir=ROOT / "exports")
        if path:
            self.load_path(path)

    def load_path(self, path):
        try:
            route = load_route(path)
        except Exception as error:
            messagebox.showerror(t("dialog.open_fail"), str(error))
            return
        self.project_path = str(path)
        self.title_var.set(route["title"])
        self.points = route["points"]
        self.selected = 0 if self.points else None
        if self.selected is not None:
            self.load_form(self.points[0])
        else:
            self.clear_form()
        self.refresh_list()
        self._set_status(self.project_path)

    def save_project(self):
        if not self.commit_current(silent=False):
            return False
        if not self.title_var.get().strip():
            messagebox.showerror(t("dialog.save_fail"), t("dialog.need_title"))
            return False
        if not self.points:
            messagebox.showerror(t("dialog.save_fail"), t("dialog.need_points"))
            return False
        path = self.project_path
        if not path:
            path = filedialog.asksaveasfilename(
                initialdir=ROOT / "routes",
                defaultextension=".yaml",
                filetypes=[(t("dialog.route"), "*.yaml")],
            )
        if not path:
            return False
        try:
            self._embed_models(Path(path).parent)
            save_route(path, self.title_var.get(), self.points)
            marker_dir = Path(path).parent / "markers"
            save_route_markers(self.points, marker_dir)
            save_print_sheet(self.points, marker_dir / "print_sheet.png")
        except Exception as error:
            messagebox.showerror(t("dialog.save_error"), str(error))
            return False
        self.project_path = path
        self._set_status(t("status.saved", path=path))
        return True

    def export_markers(self):
        if not self.commit_current(silent=False):
            return
        if not self.points:
            messagebox.showerror(t("dialog.markers"), t("dialog.need_point_first"))
            return
        try:
            marker_dir = Path(self.project_path).parent / "markers" if self.project_path else ROOT / "routes" / "markers"
            save_route_markers(self.points, marker_dir)
            sheet = save_print_sheet(self.points, marker_dir / "print_sheet.png")
        except Exception as error:
            messagebox.showerror(t("dialog.markers"), str(error))
            return
        self._set_status(t("status.markers", path=sheet))
        messagebox.showinfo(t("dialog.markers"), t("dialog.markers_info", path=sheet))

    def run_project(self):
        self._on_camera_changed()
        if not self.save_project():
            return
        command = [sys.executable, str(ROOT / "player.py"), self.project_path, "--lang", language()]
        if self.camera_id == "still":
            command.extend(["--image", str(ROOT / "routes" / "markers" / "demo_frame.png")])
        else:
            command.extend(["--camera", "0"])
        subprocess.Popen(command, cwd=ROOT)
        self._set_status(t("status.player"))

    def add_point(self):
        if not self.commit_current(silent=True):
            return
        marker = self.next_marker()
        point = {
            "id": f"point_{len(self.points) + 1}",
            "marker_id": marker,
            "title": t("project.point", n=len(self.points) + 1),
            "task": "",
            "object": "owl",
            "color": COLOR_VALUES["green"],
        }
        self.points.append(point)
        self.selected = len(self.points) - 1
        self.load_form(point)
        self.refresh_list()

    def delete_point(self):
        if self.selected is None:
            return
        del self.points[self.selected]
        self.selected = min(self.selected, len(self.points) - 1) if self.points else None
        if self.selected is None:
            self.clear_form()
        else:
            self.load_form(self.points[self.selected])
        self.refresh_list()

    def apply_point(self):
        if self.commit_current(silent=False):
            self._set_status(t("status.point"))

    def on_tree_click(self, event):
        index = event.y // ROW_H
        if index < 0 or index >= len(self.points):
            return
        if self.selected is not None and self.selected != index:
            if not self.commit_current(silent=True):
                self.refresh_list()
                return
        self.selected = index
        self.load_form(self.points[index])
        self.refresh_list()

    def commit_current(self, silent: bool) -> bool:
        if self.selected is None:
            return True
        try:
            marker = int(self.marker_id.get())
        except ValueError:
            if not silent:
                messagebox.showerror(t("dialog.point"), t("dialog.marker_number"))
            return False
        if marker < 0 or marker > 49:
            if not silent:
                messagebox.showerror(t("dialog.point"), t("dialog.marker_range"))
            return False
        for index, point in enumerate(self.points):
            if index != self.selected and point["marker_id"] == marker:
                if not silent:
                    messagebox.showerror(t("dialog.point"), t("dialog.marker_used", id=marker))
                return False
        title = self.point_title.get().strip()
        if not title:
            if not silent:
                messagebox.showerror(t("dialog.point"), t("dialog.need_name"))
            return False
        if self.object_title.get() == t("object.custom") and not self.model_path.get().strip():
            if not silent:
                messagebox.showerror(t("dialog.point"), t("dialog.need_model"))
            return False
        self.points[self.selected] = {
            "id": self.points[self.selected].get("id") or f"point_{self.selected + 1}",
            "marker_id": marker,
            "title": title,
            "task": self.task.get("1.0", "end").strip(),
            "object": self.current_object(),
            "color": COLOR_VALUES.get(self.color_name.get(), COLOR_VALUES["green"]),
        }
        self.refresh_list()
        self.update_marker_preview()
        return True

    def load_form(self, point):
        self.point_title.set(point["title"])
        self.marker_id.set(str(point["marker_id"]))
        object_name = point.get("object", "cube")
        if is_builtin(object_name):
            self.object_title.set(t(f"object.{object_name}"))
            self.model_path.set("")
        else:
            self.object_title.set(t("object.custom"))
            self.model_path.set(object_name)
        self.color_name.set(self.color_id(point.get("color")))
        self.task.delete("1.0", "end")
        self.task.insert("1.0", point.get("task", ""))
        self.update_marker_preview()

    def clear_form(self):
        self.point_title.set("")
        self.marker_id.set("0")
        self.object_title.set(t("object.owl"))
        self.model_path.set("")
        self.color_name.set("green")
        if getattr(self, "task", None):
            self.task.delete("1.0", "end")
        self.marker_photo = None
        self.draw_viewport()
        if getattr(self, "status", None):
            self._set_status(self.status.cget("text"))

    def update_marker_preview(self):
        try:
            marker = int(self.marker_id.get())
        except ValueError:
            return
        if marker < 0 or marker > 49:
            return
        sheet = marker_sheet(marker, side=220, border=18)
        image = Image.fromarray(cv2.cvtColor(sheet, cv2.COLOR_GRAY2RGB))
        self.marker_photo = ImageTk.PhotoImage(image)
        self.draw_viewport()

    def draw_viewport(self):
        canvas = getattr(self, "view", None)
        if canvas is None:
            return
        w = canvas.winfo_width()
        h = canvas.winfo_height()
        if w < 40 or h < 40:
            return
        colors = self.C
        canvas.delete("all")
        horizon = int(h * 0.38)
        for band, color in enumerate(("#1c222c", "#1a1f27", "#181c23", "#16181e")):
            y0 = int(horizon * band / 4)
            y1 = int(horizon * (band + 1) / 4)
            canvas.create_rectangle(0, y0, w, y1, fill=color, outline="")
        canvas.create_rectangle(0, horizon, w, h, fill="#141414", outline="")
        vp_x = w / 2
        for index in range(1, 16):
            y = horizon + (h - horizon) * ((index / 16) ** 1.4)
            canvas.create_line(0, y, w, y, fill="#242424")
        for index in range(-12, 13):
            canvas.create_line(vp_x + index * 52, h, vp_x, horizon, fill="#202020")
        canvas.create_line(0, horizon, w, horizon, fill="#2e2e2e")
        floor_y = horizon + (h - horizon) * 0.72
        canvas.create_oval(vp_x - 130, floor_y - 18, vp_x + 130, floor_y + 18, fill="#1b1b1b", outline="#2c2c2c")

        ax, ay = 34, h - 26
        canvas.create_line(ax, ay, ax + 40, ay, fill="#d15c5c", width=2)
        canvas.create_text(ax + 46, ay, text="X", fill="#d15c5c", font=(FONT, 8, "bold"), anchor="w")
        canvas.create_line(ax, ay, ax, ay - 40, fill="#6db35a", width=2)
        canvas.create_text(ax, ay - 46, text="Y", fill="#6db35a", font=(FONT, 8, "bold"), anchor="s")
        canvas.create_line(ax, ay, ax + 16, ay - 16, fill="#5b8fd4", width=2)
        canvas.create_text(ax + 22, ay - 20, text="Z", fill="#5b8fd4", font=(FONT, 8, "bold"))

        self._chip(canvas, 10, 10, t("viewport.perspective"))
        self._chip(canvas, 10 + 8 * len(t("viewport.perspective")) + 24, 10, t("viewport.shaded"))
        canvas.create_text(w / 2, 19, text=self.title_var.get() or t("hierarchy.scene"), fill="#e8e8e8", font=(FONT, 9, "bold"))
        ar = t("viewport.ar")
        self._chip(canvas, w - (8 * len(ar) + 26), 10, ar)

        if self.marker_photo and self.selected is not None:
            canvas.create_image(vp_x, horizon + (h - horizon) * 0.48, image=self.marker_photo)
            canvas.create_rectangle(0, h - 28, w, h, fill="#101010", outline="")
            canvas.create_text(
                w / 2,
                h - 14,
                text=t("viewport.marker", id=self.marker_id.get(), object=object_label(self.current_object())),
                fill="#d4d4d4",
                font=(FONT, 9),
            )
        else:
            canvas.create_text(w / 2, (horizon + h) / 2, text=t("viewport.empty"), fill=colors["muted"], font=(FONT, 11))

    def refresh_list(self):
        tree = getattr(self, "tree", None)
        if tree is None:
            return
        colors = self.C
        tree.delete("all")
        width = max(tree.winfo_width(), 200)
        if not self.points:
            tree.create_text(12, 16, text=t("hierarchy.empty"), fill=colors["muted"], font=(FONT, 9), anchor="w")
        for index, point in enumerate(self.points):
            y = index * ROW_H
            active = index == self.selected
            tree.create_rectangle(0, y, width, y + ROW_H, fill=colors["select"] if active else colors["field"], outline="")
            if active:
                tree.create_rectangle(0, y, 3, y + ROW_H, fill=colors["accent"], outline="")
            badge_x, badge_y = 12, y + 6
            tree.create_rectangle(badge_x, badge_y, badge_x + 28, badge_y + 18, fill=colors["toolbar"], outline=colors["line"])
            tree.create_text(badge_x + 14, badge_y + 9, text=f"{point['marker_id']:02d}", fill=colors["accent"], font=(FONT, 8, "bold"))
            tree.create_text(48, y + ROW_H / 2, text=point["title"], fill=colors["text"], font=(FONT, 10), anchor="w")
            tree.create_text(
                width - 10,
                y + ROW_H / 2,
                text=object_label(point["object"]),
                fill=colors["text"] if active else colors["muted"],
                font=(FONT, 8),
                anchor="e",
            )
        tree.config(scrollregion=(0, 0, width, max(len(self.points), 1) * ROW_H))
        self._set_status(self.status.cget("text") if getattr(self, "status", None) else "")

    def _refresh_swatches(self):
        for name, chip in self.color_swatches.items():
            chip.delete("all")
            outline = self.C["text"] if name == self.color_name.get() else "#888888"
            chip.create_rectangle(3, 3, 21, 21, fill=COLOR_HEX[name], outline=outline, width=2)

    def _set_status(self, text):
        if getattr(self, "status", None):
            self.status.config(text=text)
        if getattr(self, "stats", None):
            marker = self.marker_id.get() if self.selected is not None else "—"
            self.stats.config(text=t("status.stats", count=len(self.points), marker=marker))

    def current_object(self) -> str:
        title = self.object_title.get()
        if title == t("object.custom"):
            return self.model_path.get().strip()
        for key in OBJECT_KEYS:
            if title == t(f"object.{key}"):
                return key
        return "owl"

    def _on_object_changed(self):
        if self.object_title.get() != t("object.custom"):
            self.model_path.set("")
        self.draw_viewport()

    def import_model_file(self):
        if self.selected is None:
            messagebox.showerror(t("dialog.model_title"), t("dialog.pick_point"))
            return
        source = filedialog.askopenfilename(
            filetypes=[(t("dialog.model"), "*.obj;*.ply"), ("OBJ", "*.obj"), ("PLY", "*.ply")],
        )
        if not source:
            return
        root = Path(self.project_path).parent if self.project_path else None
        try:
            relative = import_model(source, root) if root else str(Path(source).resolve())
        except Exception as error:
            messagebox.showerror(t("dialog.model_title"), str(error))
            return
        self.object_title.set(t("object.custom"))
        self.model_path.set(relative)
        self.commit_current(silent=False)
        self._set_status(t("status.model", path=relative))

    def export_playable(self):
        if not self.save_project():
            return
        (ROOT / "exports").mkdir(exist_ok=True)
        destination = filedialog.askdirectory(
            title=t("dialog.package_dir"),
            initialdir=ROOT / "exports",
        )
        if not destination:
            return
        try:
            folder = export_package(
                self.project_path,
                destination,
                sys.executable,
                ROOT / "player.py",
            )
        except Exception as error:
            messagebox.showerror(t("dialog.package"), str(error))
            return
        self._set_status(t("status.package", path=folder))
        messagebox.showinfo(t("dialog.package"), t("dialog.package_info", path=folder))

    def _embed_models(self, root: Path):
        for point in self.points:
            kind = point.get("object", "cube")
            if is_builtin(kind):
                continue
            path = Path(kind)
            if not path.is_absolute():
                local = root / path
                if local.is_file():
                    point["object"] = Path(kind).as_posix()
                    continue
            if path.is_file():
                point["object"] = import_model(path, root)

    def next_marker(self) -> int:
        used = {point["marker_id"] for point in self.points}
        for marker in range(50):
            if marker not in used:
                return marker
        return 0

    def color_id(self, color) -> str:
        for name, value in COLOR_VALUES.items():
            if list(color or []) == value:
                return name
        return "green"


def main():
    Editor().mainloop()


if __name__ == "__main__":
    main()
