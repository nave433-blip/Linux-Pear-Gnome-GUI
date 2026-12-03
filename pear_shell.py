#!/usr/bin/env python3
"""Pear Shell v6 - Linux Pear GNOME GUI.

A liquid-glass desktop shell for Wayland compositors with layer-shell
support (developed on Pop!_OS / COSMIC, usable on GNOME-style setups
where gtk-layer-shell is available): pear menu panel, Finder-style
menus, workspace numbers, control-center + notifications panel,
Open Windows panel, Applications grid, magnifying glass dock.
Original implementation; the pear mark is original artwork, not an
Apple logo. GTK3 + gtk-layer-shell, user-level install.
"""
import os, subprocess, datetime, glob, configparser, re, shutil, sys, threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# Backend selection runs before any GTK import so GNOME users get the
# native-extension path instead of a layer-shell import crash. The
# layer-shell backend below is unchanged for COSMIC/Sway/Hyprland.
try:
    import pear_backends
    _backend = pear_backends.detect()
except Exception:
    _backend = {"backend": "layer-shell", "reason": "detection unavailable"}
if "--detect-backend" in sys.argv:
    import json as _json
    print(_json.dumps(_backend, indent=2))
    sys.exit(0 if _backend["backend"] != "unsupported" else 1)
if _backend["backend"] == "gnome-extension":
    print("Pear Shell: GNOME desktop detected — use the native GNOME "
          "Shell extension backend (gnome-extension/), installed by "
          "./install.sh --backend gnome and enabled with:\n"
          "  gnome-extensions enable pear-shell@linux-pear-gnome-gui\n"
          "GNOME does not expose layer-shell to third-party clients, "
          "so this GTK3 shell cannot draw there. Set "
          "PEAR_SHELL_BACKEND=layer-shell to force it anyway.")
    sys.exit(0)
if _backend["backend"] == "unsupported":
    print(f"Pear Shell: unsupported session — {_backend['reason']}")
    sys.exit(1)
try:
    import pear_telemetry
except Exception:
    pear_telemetry = None
try:
    from shell import exact_hud
except Exception:
    exact_hud = None
os.environ.setdefault("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
os.environ.setdefault("WAYLAND_DISPLAY", "wayland-1")
os.environ.setdefault("DBUS_SESSION_BUS_ADDRESS",
                      f"unix:path=/run/user/{os.getuid()}/bus")
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gtk, GtkLayerShell, GLib, Gdk

CSS = b"""
* { font-family: 'Inter','Ubuntu',sans-serif; }
window { background: transparent; }
.glass { background: rgba(40,26,59,0.72); border: 1px solid rgba(167,123,234,0.50);
  border-radius: 20px; box-shadow: 0 10px 36px rgba(0,0,0,0.55), inset 0 1px 0 rgba(255,255,255,0.20); }
.topbar { background: rgba(22,15,36,0.68); border-bottom: 1px solid rgba(167,123,234,0.42);
  box-shadow: inset 0 1px 0 rgba(255,255,255,0.14); padding: 2px 10px; }
button { background: transparent; border: none; color: #f3f4f6; padding: 4px 8px; border-radius: 10px; }
button:hover { background: rgba(167,123,234,0.30); }
.dockbtn { padding: 6px; border-radius: 16px; }
.dockbtn:hover { background: rgba(255,154,69,0.28); }
.task { background: rgba(255,255,255,0.08); border: 1px solid rgba(255,255,255,0.14);
  border-radius: 8px; padding: 3px 10px; font-size: 12px; }
.ws { border-radius: 999px; padding: 2px 9px; font-weight: bold; color:#cfc9ee; }
.wsactive { background: #A77BEA; box-shadow: inset 0 -3px 0 #FF9A45; color: #ffffff; border-radius: 999px; padding: 2px 9px; font-weight: bold; }
.clock { font-weight: bold; color: #FF9A45; }
.pear { font-size: 20px; color: #a3e635; padding: 2px 8px; }
menu { background: rgba(22,15,36,0.94); border: 1px solid rgba(167,123,234,0.55); border-radius: 14px; padding: 6px; }
menuitem { color: #f3f4f6; padding: 6px 14px; border-radius: 8px; }
menuitem:hover { background: rgba(255,154,69,0.38); }
.panel { background: rgba(40,26,59,0.78); border: 1px solid rgba(167,123,234,0.50);
  border-radius: 22px; padding: 16px; box-shadow: 0 12px 40px rgba(0,0,0,0.6), inset 0 1px 0 rgba(255,255,255,0.18); }
.card { background: rgba(255,255,255,0.09); border-radius: 16px; padding: 10px 14px; margin: 4px 0; }
.toggle { background: rgba(255,255,255,0.10); border-radius: 999px; padding: 12px; }
.toggleon { background: #2f7bff; box-shadow: 0 4px 14px rgba(47,123,255,0.45); border-radius: 999px; padding: 12px; color: #ffffff; }
.menurow { padding: 7px 10px; border-radius: 10px; }
.menurow:hover { background: rgba(255,154,69,0.32); }
label { color: #f3f4f6; }
.dim { color: #b8b3d9; font-size: 12px; }
.bigclock { font-size: 34px; font-weight: bold; color: #ffffff; }
.title { font-size: 18px; font-weight: bold; color: #ffffff; }
scale trough { background: rgba(255,255,255,0.18); border-radius: 999px; min-height: 6px; }
scale highlight { background: #ffffff; border-radius: 999px; }
scale slider { background: #ffffff; border-radius: 999px; min-width: 18px; min-height: 18px; }
entry { background: rgba(255,255,255,0.10); color: #ffffff; border-radius: 12px; padding: 6px 10px; }
.dockglass { background: rgba(22,15,36,0.78); border: 1px solid rgba(167,123,234,0.55);
  border-radius: 26px; padding: 6px 10px; box-shadow: 0 14px 44px rgba(0,0,0,0.6), inset 0 1px 0 rgba(255,255,255,0.22); }
.rundot { color: #FF9A45; font-size: 10px; }
.sep { background: rgba(255,255,255,0.22); min-width: 1px; margin: 8px 4px; }
button:focus { outline: 2px solid #A77BEA; outline-offset: 1px; }
levelbar trough { background: rgba(255,255,255,0.14); border-radius: 999px; min-height: 8px; }
levelbar block.filled { background: #A77BEA; border-radius: 999px; }
.hud { background: rgba(22,15,36,0.66); border: 1px solid rgba(255,154,69,0.45); border-radius: 16px; padding: 10px 14px; }
.hudline { color:#e9e4ff; font-size:12px; font-family: monospace; }
.telemetry { color:#a3e635; font-size:11px; font-family: monospace; }
.preview { background: rgba(22,15,36,0.85); border: 1px solid rgba(167,123,234,0.4); border-radius: 14px; padding: 18px; }
"""

PEAR_SVG = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "assets", "pear-mark.svg")
def pear_image(px):
    if os.path.exists(PEAR_SVG):
        try:
            from gi.repository import GdkPixbuf
            pb = GdkPixbuf.Pixbuf.new_from_file_at_size(PEAR_SVG, px, px)
            return Gtk.Image.new_from_pixbuf(pb)
        except Exception:
            pass
    lbl = Gtk.Label(label="\U0001F350"); return lbl

def battery_pct():
    for f in glob.glob("/sys/class/power_supply/BAT*/capacity"):
        try: return open(f).read().strip() + "%"
        except Exception: pass
    return ""

def launch(cmd):
    try:
        subprocess.Popen(cmd, shell=True, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, env={**os.environ})
    except Exception:
        pass

def run_out(cmd):
    try:
        return subprocess.check_output(cmd, shell=True, text=True, timeout=4,
                                       env={**os.environ}).strip()
    except Exception:
        return ""

def run_argv(argv, timeout=3):
    """Safe subprocess: argv list, hard timeout, fail-soft (Leo salvage)."""
    try:
        return subprocess.check_output(argv, text=True, timeout=timeout,
                                       stderr=subprocess.DEVNULL).strip()
    except Exception:
        return ""

def media_state():
    """Real MPRIS state via playerctl; None = no player (labeled, never faked)."""
    if not shutil.which("playerctl"):
        return None
    status = run_argv(["playerctl", "status"], timeout=2)
    if status not in ("Playing", "Paused", "Stopped"):
        return None
    title = run_argv(["playerctl", "metadata", "title"], timeout=2)
    artist = run_argv(["playerctl", "metadata", "artist"], timeout=2)
    return {"status": status, "title": title or "Unknown title", "artist": artist}

def layer(win, anchors, exclusive=True, margins=None):
    GtkLayerShell.init_for_window(win)
    GtkLayerShell.set_layer(win, GtkLayerShell.Layer.TOP)
    for a in anchors:
        GtkLayerShell.set_anchor(win, a, True)
    if exclusive:
        GtkLayerShell.auto_exclusive_zone_enable(win)
    for edge, val in (margins or {}).items():
        GtkLayerShell.set_margin(win, edge, val)

def apps_list():
    out, seen = [], set()
    for f in sorted(glob.glob("/usr/share/applications/*.desktop") +
                    glob.glob(os.path.expanduser("~/.local/share/applications/*.desktop"))):
        c = configparser.ConfigParser(interpolation=None)
        try:
            c.read(f)
        except Exception:
            continue
        if "Desktop Entry" not in c:
            continue
        d = c["Desktop Entry"]
        if d.get("NoDisplay", "false").lower() == "true":
            continue
        if d.get("Type", "Application") != "Application":
            continue
        name = d.get("Name", ""); exe = d.get("Exec", "")
        icon = d.get("Icon", "application-x-executable")
        if name and exe and name not in seen:
            seen.add(name)
            out.append((name, exe.split("%")[0].strip(), icon, d.get("Categories","")))
    return sorted(out)

# ---- real system state ----
def wifi_on():
    return exact_hud.wifi_on() if exact_hud else None

def bt_on():
    return exact_hud.bt_on() if exact_hud else None

def volume_pct():
    return exact_hud.volume_pct() if exact_hud else None

def cpu_ram():
    try:
        mem = {}
        for line in open("/proc/meminfo"):
            k, v = line.split(":", 1)
            mem[k] = int(v.split()[0])
        ram = int(100 * (1 - mem["MemAvailable"] / mem["MemTotal"]))
    except Exception:
        ram = 0
    try:
        load = float(open("/proc/loadavg").read().split()[0])
        cpu = min(100, int(100 * load / max(1, os.cpu_count() or 1)))
    except Exception:
        cpu = 0
    return cpu, ram

class Shell:
    def __init__(self):
        prov = Gtk.CssProvider(); prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), prov, 800)
        for _css in (os.path.expanduser("~/.local/pear-shell/theme/pear-exact-layout.css"),
                     os.path.join(os.path.dirname(os.path.abspath(__file__)), "theme/pear-exact-layout.css")):
            if os.path.exists(_css):
                _p = Gtk.CssProvider(); _p.load_from_path(_css)
                Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), _p, 900)
                break
        self.panels = {}          # name -> window (toggle panels)
        self.ws_active = 1
        self.dnd = bool(exact_hud.dnd_on()) if exact_hud else False
        self.topbar(); self.dock(); self.sysmon()

    def toggle_panel(self, name, builder):
        if name in self.panels:
            self.panels.pop(name).destroy(); return
        for n in list(self.panels):       # one panel at a time, like target
            self.panels.pop(n).destroy()
        self.panels[name] = builder()

    # ---------- top bar ----------
    def topbar(self):
        w = Gtk.Window(); w.set_decorated(False)
        layer(w, [GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT])
        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        bar.get_style_context().add_class("topbar")
        pear = Gtk.Button(); pear.set_image(pear_image(26))
        pear.get_style_context().add_class("pear"); pear.set_tooltip_text("POS - Pop!_OS")
        pear.connect("clicked", lambda *_: self.toggle_panel("pear", self.pear_panel))
        bar.pack_start(pear, False, False, 0)
        arrow = Gtk.Button(label="\u25BC"); arrow.set_tooltip_text("Notification Center")
        arrow.connect("clicked", lambda *_: self.toggle_panel("cc", self.control_center))
        bar.pack_start(arrow, False, False, 0)
        for name in ["Finder", "File", "Edit", "View", "Go", "Window", "Help"]:
            b = Gtk.Button(label=name)
            m = Gtk.Menu()
            items = {"Finder": [("All Applications", None), ("Open Windows", "win"), ("File Explorer", "nemo")],
                     "File": [("New Window", "nemo"), ("Terminal", "cosmic-term")],
                     "Edit": [("Settings", "cosmic-settings")],
                     "View": [("All Applications", None), ("Open Windows", "win")],
                     "Go": [("Home", "nemo ~"), ("Downloads", "nemo ~/Downloads")],
                     "Window": [("Open Windows", "win")],
                     "Help": [("About This Pop!_OS", "cosmic-settings about")]}[name]
            for label, cmd in items:
                mi = Gtk.MenuItem(label=label)
                if cmd is None:
                    mi.connect("activate", lambda *_: self.toggle_panel("apps", self.applications))
                elif cmd == "win":
                    mi.connect("activate", lambda *_: self.toggle_panel("win", self.open_windows))
                else:
                    mi.connect("activate", lambda *_, c=cmd: launch(c))
                m.append(mi)
            m.show_all()
            b.connect("clicked", lambda btn, mm=m: mm.popup_at_widget(
                btn, Gdk.Gravity.SOUTH, Gdk.Gravity.NORTH, None))
            bar.pack_start(b, False, False, 0)
        # workspace numbers (target: 1 2 3 4 center)
        self.ws_box = Gtk.Box(spacing=2)
        bar.pack_start(self.ws_box, False, False, 16)
        self.refresh_ws()
        # middle Windows taskbar squares
        self.tasks = Gtk.Box(spacing=6)
        bar.pack_start(self.tasks, True, True, 8)
        self.refresh_tasks(); GLib.timeout_add_seconds(5, self.refresh_tasks)
        self.telemetry = Gtk.Label(label=""); self.telemetry.get_style_context().add_class("telemetry")
        bar.pack_start(self.telemetry, False, False, 6)
        self.refresh_telemetry(); GLib.timeout_add_seconds(10, self.refresh_telemetry)
        # right tray -> control center
        for icon, tip in [("network-wireless-symbolic", "Wi-Fi"),
                          ("bluetooth-symbolic", "Bluetooth"),
                          ("audio-volume-high-symbolic", "Sound"),
                          ("battery-good-symbolic", "Power")]:
            b = Gtk.Button(); b.set_image(Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.MENU))
            b.set_tooltip_text(tip)
            b.connect("clicked", lambda *_: self.toggle_panel("cc", self.control_center))
            bar.pack_start(b, False, False, 0)
        self.clock = Gtk.Label(); self.clock.get_style_context().add_class("clock")
        cc_btn = Gtk.Button(); cc_btn.add(self.clock)
        cc_btn.connect("clicked", lambda *_: self.toggle_panel("cc", self.control_center))
        bar.pack_start(cc_btn, False, False, 4)
        self.tick(); GLib.timeout_add_seconds(10, self.tick)
        w.add(bar); w.show_all(); self.top_win = w

    def refresh_ws(self):
        for c in self.ws_box.get_children():
            self.ws_box.remove(c)
        for i in range(1, 5):
            b = Gtk.Button(label=str(i))
            b.get_style_context().add_class("ws")
            b.set_tooltip_text("Workspaces (COSMIC overview; switching is compositor-owned)")
            b.connect("clicked", lambda *_, n=i: self.switch_ws(n))
            self.ws_box.pack_start(b, False, False, 0)
        self.ws_box.show_all()

    def switch_ws(self, n):
        launch("cosmic-workspaces")  # overview only; no fake active-workspace state

    def tick(self):
        self.clock.set_text((battery_pct()+"  " if battery_pct() else "")+datetime.datetime.now().strftime("%a, %b %d  %I:%M %p"))
        return True

    def refresh_telemetry(self):
        if pear_telemetry is None:
            return True
        def work():
            try:
                t = pear_telemetry.collect()
                g = t.get("gpu")
                txt = f"CPU {t['cpu']}% RAM {t['ram']}%" + (f" GPU {g['util']}%" if g else "") + (" service ok" if (t.get("service") or {}).get("ok") else "")
                GLib.idle_add(self.telemetry.set_text, txt)
            except Exception:
                pass
        threading.Thread(target=work, daemon=True).start()
        return True

    def running_apps(self):
        try:
            ps = run_argv(["ps", "-u", os.environ.get("USER", ""), "-o", "comm="], timeout=3)
            names = []
            for n in ps.splitlines():
                n = n.strip()
                if n and n not in names and not n.startswith(
                        ("cosmic-", "dbus", "pipewire", "wireplumber", "systemd", "pear", "gnome-keyring")):
                    names.append(n)
            return names
        except Exception:
            return []

    def refresh_tasks(self):
        for c in self.tasks.get_children():
            self.tasks.remove(c)
        for n in self.running_apps()[:6]:
            b = Gtk.Button(label="\u25A3 " + n[:16]); b.get_style_context().add_class("task")
            b.connect("clicked", lambda *_: self.toggle_panel("win", self.open_windows))
            self.tasks.pack_start(b, False, False, 0)
        self.tasks.show_all(); return True

    # ---------- dock ----------
    def dock(self):
        w = Gtk.Window(); w.set_decorated(False)
        layer(w, [GtkLayerShell.Edge.BOTTOM], exclusive=False,
              margins={GtkLayerShell.Edge.BOTTOM: 10})
        box = Gtk.Box(spacing=4); box.get_style_context().add_class("dockglass")
        items = [("POS", "start-here", "pear"), ("Finder", "system-file-manager", "nemo"),
                 ("Files", "folder", "nemo"), ("Chrome", "google-chrome", "google-chrome"),
                 ("Spotify", "spotify", "spotify"), ("Steam", "steam", "steam"),
                 ("Discord", "discord", "discord"), ("YouTube", "youtube", "google-chrome https://youtube.com"),
                 ("PULSE", "utilities-system-monitor", "pulse"),
                 ("Settings", "preferences-system", "cosmic-settings"),
                 ("Terminal", "utilities-terminal", "cosmic-term"),
                 ("Trash", "user-trash", "nemo trash://")]
        imgs = []
        running = " ".join(self.running_apps()).lower()
        for idx, (name, icon, cmd) in enumerate(items):
            if name == "Trash":
                sep = Gtk.Box(); sep.get_style_context().add_class("sep")
                box.pack_start(sep, False, False, 2)
            b = Gtk.Button(); b.get_style_context().add_class("dockbtn"); b.set_tooltip_text(name)
            if name == "POS":
                img = pear_image(44)
            else:
                img = Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.DIALOG); img.set_pixel_size(44)
            imgs.append(img); b.set_image(img)
            def magnify(btn, e, i=idx):
                for j, im in enumerate(imgs):
                    try: im.set_pixel_size(62 if j == i else 52 if abs(j-i) == 1 else 44)
                    except Exception: pass
            def shrink(btn, e):
                for im in imgs:
                    try: im.set_pixel_size(44)
                    except Exception: pass
            b.connect("enter-notify-event", magnify)
            b.connect("leave-notify-event", shrink)
            if cmd == "pear":
                b.connect("clicked", lambda *_: self.toggle_panel("pear", self.pear_panel))
            elif cmd == "pulse":
                b.connect("clicked", lambda *_: self.toggle_panel("pulse", self.pulse_panel))
            elif name == "Finder":
                b.connect("clicked", lambda *_: self.toggle_panel("finder", self.finder_panel))
            else:
                b.connect("clicked", lambda *_, c=cmd: launch(c))
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            v.pack_start(b, False, False, 0)
            is_run = name.lower() in running or (name == "Terminal" and "cosmic-term" in running) or name == "POS"
            dot = Gtk.Label(label="\u2022" if is_run else " ")
            dot.get_style_context().add_class("rundot")
            v.pack_start(dot, False, False, 0)
            box.pack_start(v, False, False, 2)
        w.add(box); w.show_all(); self.dock_win = w

    # ---------- pear menu panel (target left panel) ----------
    def pear_panel(self):
        w = Gtk.Window(); w.set_decorated(False); w.set_default_size(320, 520)
        layer(w, [GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.LEFT], exclusive=False,
              margins={GtkLayerShell.Edge.TOP: 44, GtkLayerShell.Edge.LEFT: 12})
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        box.get_style_context().add_class("pos-drawer")
        head = Gtk.Box(spacing=10)
        head.pack_start(pear_image(56), False, False, 0)
        titles = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        t = Gtk.Label(label="Pear Shell"); t.set_xalign(0)
        t.get_style_context().add_class("title")
        s = Gtk.Label(label="Linux \u2022 Pear Glass"); s.set_xalign(0)
        s.get_style_context().add_class("dim")
        titles.pack_start(t, False, False, 0); titles.pack_start(s, False, False, 0)
        head.pack_start(titles, False, False, 0)
        box.pack_start(head, False, False, 8)
        rows = [("view-app-grid-symbolic", "All Applications", "apps", "\u203A"),
                ("folder-symbolic", "Files", "nemo", "\u2318O"),
                ("preferences-system-symbolic", "Settings", "cosmic-settings", "\u2318,"),
                ("utilities-system-monitor-symbolic", "System Monitor", "cosmic-monitor || gnome-system-monitor", ""),
                ("utilities-terminal-symbolic", "Terminal", "cosmic-term", ""),
                ("system-lock-screen-symbolic", "Lock Screen", "loginctl lock-session", "\u2318L"),
                ("weather-clear-night-symbolic", "Sleep", "systemctl suspend", ""),
                ("system-reboot-symbolic", "Restart\u2026", "systemctl reboot", ""),
                ("system-shutdown-symbolic", "Shut Down\u2026", "systemctl poweroff", "")]
        for icon, label, cmd, hint in rows:
            b = Gtk.Button(); b.get_style_context().add_class("menurow")
            row = Gtk.Box(spacing=10)
            row.pack_start(Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.MENU), False, False, 0)
            lbl = Gtk.Label(label=label); lbl.set_xalign(0)
            row.pack_start(lbl, True, True, 0)
            h = Gtk.Label(label=hint); h.get_style_context().add_class("dim")
            row.pack_start(h, False, False, 0)
            b.add(row)
            if cmd == "apps":
                b.connect("clicked", lambda *_: self.toggle_panel("apps", self.applications))
            else:
                b.connect("clicked", lambda *_, c=cmd: (launch(c), self.toggle_panel("pear", self.pear_panel)))
            box.pack_start(b, False, False, 0)
        w.add(box); w.show_all(); return w

    # ---------- control center + notifications (target right panel) ----------
    def control_center(self):
        w = Gtk.Window(); w.set_decorated(False); w.set_default_size(380, 640)
        layer(w, [GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.RIGHT], exclusive=False,
              margins={GtkLayerShell.Edge.TOP: 44, GtkLayerShell.Edge.RIGHT: 12})
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.get_style_context().add_class("panel")
        now = datetime.datetime.now()
        big = Gtk.Label(label=now.strftime("%I:%M %p")); big.set_xalign(0)
        big.get_style_context().add_class("bigclock")
        box.pack_start(big, False, False, 0)
        d = Gtk.Label(label=now.strftime("%a, %b %d, %Y")); d.set_xalign(0)
        d.get_style_context().add_class("dim"); box.pack_start(d, False, False, 4)
        cal = Gtk.Calendar(); cal.get_style_context().add_class("card")
        box.pack_start(cal, False, False, 4)
        # toggles wired to real tools
        grid = Gtk.Grid(column_spacing=14, row_spacing=4)
        toggles = [
            ("network-wireless-symbolic", "Wi-Fi", wifi_on(),
             lambda on: launch(f"nmcli radio wifi {'on' if on else 'off'}")),
            ("bluetooth-symbolic", "Bluetooth", bt_on(),
             lambda on: launch(f"bluetoothctl power {'on' if on else 'off'}")),
            ("weather-clear-night-symbolic", "Do Not Disturb", self.dnd,
             lambda on: self.set_dnd(on)),
            ("folder-remote-symbolic", "Share", None,
             lambda on: launch("nemo ~/Downloads")),
        ]
        for i, (icon, label, state, fn) in enumerate(toggles):
            cell = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            b = Gtk.Button(); b.set_image(Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.DIALOG))
            b.get_style_context().add_class("toggleon" if state else "toggle")
            if state is None and label != "Share":
                b.set_sensitive(False); b.set_tooltip_text(label + " unavailable")
            b.set_tooltip_text(label)
            def on_click(btn, st=[state], f=fn):
                st[0] = not st[0]; f(st[0])
                btn.get_style_context().remove_class("toggleon" if not st[0] else "toggle")
                btn.get_style_context().add_class("toggleon" if st[0] else "toggle")
            b.connect("clicked", on_click)
            cell.pack_start(b, False, False, 0)
            lbl = Gtk.Label(label=label); lbl.get_style_context().add_class("dim")
            cell.pack_start(lbl, False, False, 0)
            grid.attach(cell, i, 0, 1, 1)
        box.pack_start(grid, False, False, 4)
        # sliders: volume real (pactl); brightness via ddcutil if present
        vol = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        _v = volume_pct()
        vol.set_value(_v if _v is not None else 0); vol.set_draw_value(False)
        if _v is None: vol.set_sensitive(False)
        vol.connect("value-changed", lambda s: launch(
            f"pactl set-sink-volume @DEFAULT_SINK@ {int(s.get_value())}%"))
        box.pack_start(self.slider_row("audio-volume-high-symbolic", vol), False, False, 2)
        bri = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        _b = exact_hud.brightness_pct() if exact_hud else None
        if _b is not None:
            bri.set_value(_b)
            bri.connect("value-changed", lambda s: launch(
                f"ddcutil setvcp 10 {int(s.get_value())}"))
            note = None
        else:
            bri.set_value(0); bri.set_sensitive(False)
            note = "Brightness unavailable: TV-controlled (no backlight/ddcutil)"
        box.pack_start(self.slider_row("display-brightness-symbolic", bri), False, False, 2)
        if note:
            n = Gtk.Label(label=note); n.set_xalign(0); n.get_style_context().add_class("dim")
            box.pack_start(n, False, False, 0)
        # media controls (real MPRIS via playerctl; unavailable labeled)
        mcard = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        mcard.get_style_context().add_class("card")
        ms = media_state()
        mt = Gtk.Label(label=(ms["title"] + (f" \u2014 {ms['artist']}" if ms and ms["artist"] else ""))
                       if ms else "Media unavailable: no player running")
        mt.set_xalign(0); mt.set_line_wrap(True)
        mcard.pack_start(mt, False, False, 0)
        mrow = Gtk.Box(spacing=8)
        for icon, cmd in [("media-skip-backward-symbolic", "previous"),
                          ("media-playback-pause-symbolic" if ms and ms["status"] == "Playing"
                           else "media-playback-start-symbolic", "play-pause"),
                          ("media-skip-forward-symbolic", "next")]:
            mb = Gtk.Button(); mb.set_image(Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.DIALOG))
            mb.set_sensitive(bool(ms))
            mb.connect("clicked", lambda *_, c=cmd: run_argv(["playerctl", c], timeout=2))
            mrow.pack_start(mb, True, True, 0)
        mcard.pack_start(mrow, False, False, 0)
        box.pack_start(mcard, False, False, 4)
        # notifications
        head = Gtk.Box()
        t = Gtk.Label(label="Notifications"); t.set_xalign(0)
        t.get_style_context().add_class("title")
        head.pack_start(t, True, True, 0)
        clear = Gtk.Button(label="Clear All")
        clear.connect("clicked", lambda *_: (launch("makoctl dismiss --all"),
                                             self.toggle_panel("cc", self.control_center),
                                             self.toggle_panel("cc", self.control_center)))
        head.pack_start(clear, False, False, 0)
        box.pack_start(head, False, False, 4)
        _notifs, _navail = exact_hud.notifications() if exact_hud else ([], False)
        if not _notifs:
            _notifs = [("No notifications" if _navail else "Notifications unavailable",
                        "mako has nothing queued" if _navail else "notification daemon not running", "")]
        for title, body, when in [(a, (s + " " + b).strip(), "") for a, s, b in _notifs]:
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            card.get_style_context().add_class("notif-card")
            row = Gtk.Box()
            tt = Gtk.Label(label=title); tt.set_xalign(0)
            row.pack_start(tt, True, True, 0)
            ww = Gtk.Label(label=when); ww.get_style_context().add_class("dim")
            row.pack_start(ww, False, False, 0)
            card.pack_start(row, False, False, 0)
            b = Gtk.Label(label=body); b.set_xalign(0); b.set_line_wrap(True)
            b.get_style_context().add_class("dim")
            card.pack_start(b, False, False, 0)
            box.pack_start(card, False, False, 0)
        hud = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        hud.get_style_context().add_class("hud")
        ht = Gtk.Label(label="System Telemetry"); ht.set_xalign(0)
        ht.get_style_context().add_class("title"); hud.pack_start(ht, False, False, 2)
        self.hud_labels = []
        for _ in range(7):
            lb2 = Gtk.Label(label="\u2026"); lb2.set_xalign(0); lb2.set_line_wrap(True)
            lb2.get_style_context().add_class("hudline")
            hud.pack_start(lb2, False, False, 0); self.hud_labels.append(lb2)
        box.pack_start(hud, False, False, 6)
        cpu, ram = cpu_ram()
        for val in (cpu, ram):
            lb = Gtk.LevelBar(); lb.set_min_value(0); lb.set_max_value(100); lb.set_value(val)
            box.pack_start(lb, False, False, 1)
        def fill_hud():
            if pear_telemetry is None:
                lines = ["telemetry module unavailable"]
            else:
                try: lines = pear_telemetry.hud_lines(pear_telemetry.collect())
                except Exception as e: lines = [f"telemetry error: {e}"]
            def apply():
                for i, lab in enumerate(self.hud_labels):
                    lab.set_text(lines[i] if i < len(lines) else "")
                return False
            GLib.idle_add(apply)
        threading.Thread(target=fill_hud, daemon=True).start()
        w.add(box); w.show_all(); return w

    def slider_row(self, icon, scale):
        row = Gtk.Box(spacing=10)
        row.pack_start(Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.MENU), False, False, 0)
        row.pack_start(scale, True, True, 0)
        return row

    def set_dnd(self, on):
        self.dnd = on
        launch(f"makoctl mode -s {'do-not-disturb' if on else 'default'}")

    # ---------- open windows panel (target center card) ----------
    def open_windows(self):
        w = Gtk.Window(); w.set_decorated(False); w.set_default_size(760, 300)
        layer(w, [GtkLayerShell.Edge.TOP], exclusive=False,
              margins={GtkLayerShell.Edge.TOP: 90})
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.get_style_context().add_class("panel")
        head = Gtk.Box()
        t = Gtk.Label(label="\u25A3  Open Windows"); t.set_xalign(0)
        t.get_style_context().add_class("title")
        head.pack_start(t, True, True, 0)
        show = Gtk.Button(label="Show All \u203A")
        show.connect("clicked", lambda *_: launch("cosmic-workspaces"))
        head.pack_start(show, False, False, 0)
        box.pack_start(head, False, False, 4)
        wsrow = Gtk.Box(spacing=6)
        for i in range(1,5):
            wb = Gtk.Button(label=f"Desktop {i}")
            wb.get_style_context().add_class("ws")
            wb.connect("clicked", lambda *_, n=i: self.switch_ws(n))
            wsrow.pack_start(wb, False, False, 0)
        box.pack_start(wsrow, False, False, 4)
        flow = Gtk.FlowBox(); flow.set_max_children_per_line(4)
        flow.set_selection_mode(Gtk.SelectionMode.NONE)
        icon_map = {"nemo": "folder", "cosmic-term": "utilities-terminal",
                    "google-chrome": "google-chrome", "chrome": "google-chrome",
                    "spotify": "spotify", "steam": "steam", "discord": "discord"}
        for n in self.running_apps()[:8]:
            card = Gtk.Button(); card.get_style_context().add_class("preview")
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            img = Gtk.Image.new_from_icon_name(icon_map.get(n, "application-x-executable"),
                                               Gtk.IconSize.DIALOG)
            img.set_pixel_size(56)
            v.pack_start(img, False, False, 0)
            lbl = Gtk.Label(label=n[:20]); v.pack_start(lbl, False, False, 0)
            card.add(v)
            card.connect("clicked", lambda *_, name=n: launch(name))
            flow.add(card)
        box.pack_start(flow, True, True, 4)
        note = Gtk.Label(label="Running apps (Wayland: no live thumbnails; Show All = COSMIC overview)")
        note.get_style_context().add_class("dim"); box.pack_start(note, False, False, 0)
        w.add(box); w.show_all(); return w

    def finder_panel(self):
        w = Gtk.Window(); w.set_decorated(False); w.set_default_size(720, 460)
        layer(w, [GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.LEFT], exclusive=False,
              margins={GtkLayerShell.Edge.TOP: 52, GtkLayerShell.Edge.LEFT: 12})
        outer = Gtk.Box(spacing=10); outer.get_style_context().add_class("panel")
        side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        t = Gtk.Label(label="Finder"); t.set_xalign(0); t.get_style_context().add_class("title")
        side.pack_start(t, False, False, 6)
        places = [("Home","~"),("Desktop","~/Desktop"),("Documents","~/Documents"),
                  ("Downloads","~/Downloads"),("Music","~/Music"),("Pictures","~/Pictures"),
                  ("Videos","~/Videos"),("Trash","~/.local/share/Trash/files")]
        main = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self._finder_main = main
        for label, path in places:
            b = Gtk.Button(label=label); b.get_style_context().add_class("menurow")
            b.connect("clicked", lambda *_, p=path: self.finder_show(p))
            side.pack_start(b, False, False, 0)
        outer.pack_start(side, False, False, 4)
        outer.pack_start(main, True, True, 4)
        w.add(outer); w.show_all(); self.finder_show("~"); return w

    def finder_show(self, path):
        main = self._finder_main
        for c in main.get_children(): main.remove(c)
        full = os.path.expanduser(path)
        head = Gtk.Box(spacing=8)
        t = Gtk.Label(label=full); t.set_xalign(0); t.get_style_context().add_class("title")
        head.pack_start(t, True, True, 0)
        ob = Gtk.Button(label="Open in Explorer")
        ob.connect("clicked", lambda *_, p=full: launch(f"nemo '{p}'"))
        head.pack_start(ob, False, False, 0); main.pack_start(head, False, False, 4)
        scroll = Gtk.ScrolledWindow(); flow = Gtk.FlowBox()
        flow.set_max_children_per_line(5); flow.set_selection_mode(Gtk.SelectionMode.NONE)
        try: entries = sorted(os.listdir(full))[:60]
        except Exception: entries = []
        for e in entries:
            if e.startswith("."): continue
            isdir = os.path.isdir(os.path.join(full,e))
            b = Gtk.Button(); b.get_style_context().add_class("dockbtn"); b.set_tooltip_text(e)
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            img = Gtk.Image.new_from_icon_name("folder" if isdir else "text-x-generic", Gtk.IconSize.DIALOG)
            img.set_pixel_size(42); v.pack_start(img, False, False, 0)
            lbl = Gtk.Label(label=e[:16]); lbl.get_style_context().add_class("dim")
            v.pack_start(lbl, False, False, 0); b.add(v)
            if isdir: b.connect("clicked", lambda *_, p=os.path.join(full,e): self.finder_show(p))
            flow.add(b)
        scroll.add(flow); main.pack_start(scroll, True, True, 4); main.show_all()

    def pulse_panel(self):
        w = Gtk.Window(); w.set_decorated(False); w.set_default_size(420, 520)
        layer(w, [GtkLayerShell.Edge.BOTTOM, GtkLayerShell.Edge.RIGHT], exclusive=False,
              margins={GtkLayerShell.Edge.BOTTOM: 96, GtkLayerShell.Edge.RIGHT: 12})
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.get_style_context().add_class("panel")
        t = Gtk.Label(label="PULSE  \u2022  System Monitor"); t.set_xalign(0)
        t.get_style_context().add_class("title"); box.pack_start(t, False, False, 4)
        self._pulse_bars = {}
        for key in ["CPU","RAM","GPU","VRAM","Disk","Home"]:
            row = Gtk.Box(spacing=10)
            lbl = Gtk.Label(label=key); lbl.set_size_request(52,-1); lbl.set_xalign(0)
            bar = Gtk.LevelBar(); bar.set_min_value(0); bar.set_max_value(100)
            val = Gtk.Label(label="\u2026"); val.get_style_context().add_class("dim")
            row.pack_start(lbl, False, False, 0); row.pack_start(bar, True, True, 0)
            row.pack_start(val, False, False, 0); box.pack_start(row, False, False, 2)
            self._pulse_bars[key] = (bar, val)
        self._pulse_note = Gtk.Label(label="collecting\u2026"); self._pulse_note.set_xalign(0)
        self._pulse_note.get_style_context().add_class("dim")
        box.pack_start(self._pulse_note, False, False, 4)
        def fill():
            if pear_telemetry is None: return
            try: tdata = pear_telemetry.collect()
            except Exception: return
            g = tdata.get("gpu") or {}
            vals = {"CPU": tdata["cpu"], "RAM": tdata["ram"],
                    "GPU": int(g.get("util",0) or 0),
                    "VRAM": int(100*int(g.get("vram_used",0) or 0)/max(1,int(g.get("vram_total",1) or 1))),
                    "Disk": (tdata.get("disk_root") or {}).get("pct",0),
                    "Home": (tdata.get("disk_home") or {}).get("pct",0)}
            def apply():
                for k,v in vals.items():
                    bar,val = self._pulse_bars[k]; bar.set_value(v); val.set_text(f"{v}%")
                self._pulse_note.set_text("Service " + ("healthy" if (tdata.get("service") or {}).get("ok") else "not configured") +
                    (f"  \u2022  GPU {g.get('temp','?')}\u00b0C" if g else "  \u2022  GPU unavailable"))
                return False
            GLib.idle_add(apply)
        threading.Thread(target=fill, daemon=True).start()
        w.add(box); w.show_all(); return w

    # ---------- system monitor (target bottom-right, live sparkline) ----------
    def sysmon(self):
        if exact_hud is None:
            return
        w = Gtk.Window(); w.set_decorated(False)
        layer(w, [GtkLayerShell.Edge.BOTTOM, GtkLayerShell.Edge.RIGHT], exclusive=False,
              margins={GtkLayerShell.Edge.BOTTOM: 96, GtkLayerShell.Edge.RIGHT: 12})
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        box.get_style_context().add_class("sysmon")
        t = Gtk.Label(label="System Monitor"); t.set_xalign(0)
        t.get_style_context().add_class("dim"); box.pack_start(t, False, False, 0)
        self._spark = exact_hud.Spark()
        self._spark_area = exact_hud.sparkline_widget(self._spark)
        box.pack_start(self._spark_area, False, False, 0)
        self._sysmon_lbl = Gtk.Label(label="collecting\u2026"); self._sysmon_lbl.set_xalign(0)
        self._sysmon_lbl.get_style_context().add_class("sysmon-line")
        box.pack_start(self._sysmon_lbl, False, False, 0)
        w.add(box); w.show_all(); self.sysmon_win = w
        exact_hud.cpu_pct(); exact_hud.net_rates()  # prime deltas
        GLib.timeout_add_seconds(2, self.refresh_sysmon)

    def refresh_sysmon(self):
        cpu, ram, rates = exact_hud.cpu_pct(), exact_hud.ram_pct(), exact_hud.net_rates()
        self._spark.push(cpu); self._spark_area.set_text(exact_hud.sparkline_text(self._spark))
        net = f"Net \u2191 {rates[1]:.1f}  \u2193 {rates[0]:.1f} MB/s" if rates else "Net \u2026"
        self._sysmon_lbl.set_text(
            f"CPU {cpu if cpu is not None else '?'}%  RAM {ram if ram is not None else '?'}%\n{net}")
        return True

    # ---------- applications grid (target bottom-left / Launchpad) ----------
    def applications(self):
        w = Gtk.Window(); w.set_decorated(False); w.set_default_size(560, 560)
        layer(w, [GtkLayerShell.Edge.BOTTOM, GtkLayerShell.Edge.LEFT], exclusive=False,
              margins={GtkLayerShell.Edge.BOTTOM: 96, GtkLayerShell.Edge.LEFT: 12})
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.get_style_context().add_class("panel")
        head = Gtk.Box()
        t = Gtk.Label(label="\u25A6  Applications"); t.set_xalign(0)
        t.get_style_context().add_class("title")
        head.pack_start(t, True, True, 0)
        show = Gtk.Button(label="Show All \u203A")
        head.pack_start(show, False, False, 0)
        box.pack_start(head, False, False, 2)
        search = Gtk.Entry(); search.set_placeholder_text("Search applications")
        box.pack_start(search, False, False, 2)
        scroll = Gtk.ScrolledWindow(); flow = Gtk.FlowBox()
        flow.set_max_children_per_line(5); flow.set_selection_mode(Gtk.SelectionMode.NONE)
        buttons = []
        for name, exe, icon, cats in apps_list():
            b = Gtk.Button(); b.get_style_context().add_class("dockbtn"); b.set_tooltip_text(name)
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            img = Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.DIALOG); img.set_pixel_size(48)
            v.pack_start(img, False, False, 0)
            lbl = Gtk.Label(label=name[:14]); lbl.get_style_context().add_class("dim")
            v.pack_start(lbl, False, False, 0); b.add(v)
            b.connect("clicked", lambda *_, c=exe: (launch(c),
                                                    self.toggle_panel("apps", self.applications)))
            flow.add(b); buttons.append((name.lower(), b, cats))
        self._app_filter = ["All"]
        def apply_filter():
            q = search.get_text().lower(); cat = self._app_filter[0]
            for n, b, cats in buttons:
                b.set_visible(q in n and (cat == "All" or cat in cats))
        search.connect("changed", lambda e: apply_filter())
        catrow = Gtk.Box(spacing=4)
        for cat in ["All","AudioVideo","Development","Game","Graphics","Network","Office","Settings","System","Utility"]:
            cb = Gtk.Button(label=cat); cb.get_style_context().add_class("ws")
            cb.connect("clicked", lambda *_, c=cat: (self._app_filter.__setitem__(0,c), apply_filter()))
            catrow.pack_start(cb, False, False, 0)
        box.pack_start(catrow, False, False, 2)
        scroll.add(flow); box.pack_start(scroll, True, True, 4)
        w.add(box); w.show_all(); return w

if __name__ == "__main__":
    Shell(); Gtk.main()
