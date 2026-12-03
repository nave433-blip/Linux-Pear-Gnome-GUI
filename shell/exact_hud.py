#!/usr/bin/env python3
"""Exact-layout HUD backends for Pear Shell v5 (GPT Leo starter adapted).
Real telemetry only: /proc/stat CPU delta, /proc/meminfo, /proc/net/dev
rates, makoctl notifications/DND, nmcli/bluetoothctl/pactl state,
backlight/ddcutil brightness. Anything unavailable returns None/[]
with an honest label -- never fake defaults or fake notifications.
Stdlib only; GTK imported lazily for the sparkline widget.
"""
import os, re, shutil, subprocess, time

def _run(cmd, timeout=3):
    try:
        return subprocess.check_output(cmd, text=True, timeout=timeout).strip()
    except Exception:
        return None

# ---- CPU (real delta, not loadavg) ----
_prev_cpu = None
def cpu_pct():
    global _prev_cpu
    try:
        parts = [int(x) for x in open("/proc/stat").readline().split()[1:]]
    except Exception:
        return None
    idle, total = parts[3] + (parts[4] if len(parts) > 4 else 0), sum(parts)
    prev, _prev_cpu = _prev_cpu, (idle, total)
    if prev is None or total == prev[1]:
        return None
    return max(0, min(100, round(100 * (1 - (idle - prev[0]) / (total - prev[1])))))

def ram_pct():
    try:
        mem = {}
        for line in open("/proc/meminfo"):
            k, v = line.split(":", 1); mem[k] = int(v.split()[0])
        return round(100 * (1 - mem["MemAvailable"] / mem["MemTotal"]))
    except Exception:
        return None

# ---- network rates (real /proc/net/dev) ----
_prev_net = None
def net_counters(text=None):
    rx = tx = 0
    for line in (text if text is not None else open("/proc/net/dev").read()).splitlines()[2:]:
        if ":" not in line:
            continue
        iface, rest = line.split(":", 1)
        if iface.strip() == "lo":
            continue
        f = rest.split()
        rx += int(f[0]); tx += int(f[8])
    return rx, tx

def net_rates():
    """(down_MBps, up_MBps) or None on first sample."""
    global _prev_net
    try:
        now, (rx, tx) = time.monotonic(), net_counters()
    except Exception:
        return None
    prev, _prev_net = _prev_net, (now, rx, tx)
    if prev is None or now <= prev[0]:
        return None
    dt = now - prev[0]
    return ((rx - prev[1]) / dt / 1e6, (tx - prev[2]) / dt / 1e6)

# ---- sparkline ring buffer ----
class Spark:
    def __init__(self, n=40):
        self.data, self.n = [], n
    def push(self, v):
        if v is not None:
            self.data = (self.data + [float(v)])[-self.n:]
        return self.data

def sparkline_text(spark):
    """Unicode-block sparkline of real samples (no cairo on rig)."""
    blocks = " \u2581\u2582\u2583\u2584\u2585\u2586\u2587\u2588"
    return "".join(blocks[min(8, int(v / 12.5))] for v in spark.data) or "\u2026"

def sparkline_widget(spark, color=None):
    import gi; gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk
    lbl = Gtk.Label(label="\u2026"); lbl.set_xalign(0)
    lbl.get_style_context().add_class("sysmon-line")
    lbl._spark = spark
    return lbl

# ---- notifications / DND (mako, honest unavailable) ----
def parse_mako_list(text):
    """makoctl list output -> [(app, summary, body)] best-effort."""
    out, cur = [], {}
    for line in (text or "").splitlines():
        line = line.strip()
        m = re.match(r"(?:Notification \d+:?\s*)?(.*)", line)
        if line.startswith("Notification"):
            if cur: out.append(cur)
            cur = {"app": m.group(1) or "Notification", "summary": "", "body": ""}
        elif cur and not cur["summary"]:
            cur["summary"] = line
        elif cur:
            cur["body"] = (cur["body"] + " " + line).strip()
    if cur: out.append(cur)
    return [(c["app"], c["summary"], c["body"]) for c in out if c["summary"] or c["app"]]

def notifications():
    """(list, available). Empty+True = genuinely none; False = daemon down."""
    out = _run(["makoctl", "list"]) if shutil.which("makoctl") else None
    if out is None:
        return [], False
    return parse_mako_list(out), True

def dnd_on():
    out = _run(["makoctl", "mode"]) if shutil.which("makoctl") else None
    return None if out is None else "do-not-disturb" in out

# ---- toggles / sliders (real state or None) ----
def wifi_on():
    out = _run(["nmcli", "radio", "wifi"]) if shutil.which("nmcli") else None
    return None if out is None else out == "enabled"

def bt_on():
    out = _run(["bluetoothctl", "show"]) if shutil.which("bluetoothctl") else None
    return None if out is None else "Powered: yes" in out

def volume_pct():
    out = _run(["pactl", "get-sink-volume", "@DEFAULT_SINK@"]) if shutil.which("pactl") else None
    m = re.search(r"/\s*(\d+)%", out or "")
    return min(100, int(m.group(1))) if m else None

def brightness_pct():
    """Real backlight or ddcutil value, else None (TV-controlled)."""
    import glob
    for base in glob.glob("/sys/class/backlight/*"):
        try:
            cur = int(open(base + "/brightness").read())
            mx = int(open(base + "/max_brightness").read())
            return round(100 * cur / mx)
        except Exception:
            pass
    if shutil.which("ddcutil"):
        m = re.search(r"current value =\s*(\d+)", _run(["ddcutil", "getvcp", "10"], timeout=6) or "")
        if m:
            return int(m.group(1))
    return None
