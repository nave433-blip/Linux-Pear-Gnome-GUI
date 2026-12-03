#!/usr/bin/env python3
"""Pear Shell telemetry: live system stats, read-only, stdlib only.

Every probe is fail-soft with honest "unavailable" states; nothing is
faked. No secrets are read. An optional local service health check can
be pointed at your own endpoint via the PEAR_SHELL_HEALTH_URL
environment variable (unset = not configured, reported as such).
"""
import os, json, shutil, subprocess, urllib.request


def _run(cmd, timeout=3):
    try:
        return subprocess.check_output(cmd, text=True, timeout=timeout).strip()
    except Exception:
        return ""


def cpu_ram():
    ram = 0
    try:
        mem = {}
        for line in open("/proc/meminfo"):
            k, v = line.split(":", 1)
            mem[k] = int(v.split()[0])
        ram = int(100 * (1 - mem["MemAvailable"] / mem["MemTotal"]))
    except Exception:
        pass
    cpu = 0
    try:
        load = float(open("/proc/loadavg").read().split()[0])
        cpu = min(100, int(100 * load / max(1, os.cpu_count() or 1)))
    except Exception:
        pass
    return cpu, ram


def gpu():
    out = _run(["nvidia-smi",
                "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu",
                "--format=csv,noheader,nounits"])
    if not out:
        return None
    p = [x.strip() for x in out.splitlines()[0].split(",")]
    if len(p) < 5:
        return None
    return {"name": p[0], "util": p[1], "vram_used": p[2],
            "vram_total": p[3], "temp": p[4]}


def disk(path):
    try:
        u = shutil.disk_usage(path)
        return {"total_gb": round(u.total / 1e9), "free_gb": round(u.free / 1e9),
                "pct": int(100 * u.used / u.total)}
    except Exception:
        return None


def service_health():
    """Optional user-configured local health endpoint (env var only)."""
    url = os.environ.get("PEAR_SHELL_HEALTH_URL", "").strip()
    if not url:
        return {"ok": False, "configured": False}
    try:
        with urllib.request.urlopen(url, timeout=2) as r:
            d = json.loads(r.read().decode() or "{}")
            return {"ok": True, "configured": True,
                    "version": d.get("version") or d.get("status") or "ok"}
    except Exception:
        return {"ok": False, "configured": True}


def ollama():
    """Local Ollama model count, if a local Ollama is running."""
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=2) as r:
            models = [m.get("name", "") for m in json.loads(r.read().decode()).get("models", [])]
            return {"ok": True, "count": len(models)}
    except Exception:
        return {"ok": False, "count": 0}


def collect():
    cpu, ram = cpu_ram()
    return {"cpu": cpu, "ram": ram, "gpu": gpu(),
            "disk_root": disk("/"),
            "disk_home": disk(os.path.expanduser("~")),
            "service": service_health(), "ollama": ollama()}


def hud_lines(t):
    """Plain-text HUD lines from a collect() dict (testable, no GTK)."""
    lines = [f"CPU {t['cpu']}%   RAM {t['ram']}%"]
    g = t.get("gpu")
    lines.append(f"GPU {g['util']}%  VRAM {g['vram_used']}/{g['vram_total']} MiB  {g['temp']}°C"
                 if g else "GPU unavailable")
    if t.get("disk_root"):
        d = t["disk_root"]; lines.append(f"Disk {d['pct']}%  {d['free_gb']} GB free")
    if t.get("disk_home"):
        d = t["disk_home"]; lines.append(f"Home {d['pct']}%  {d['free_gb']} GB free")
    svc = t.get("service") or {}
    if svc.get("configured"):
        lines.append("Service " + ("healthy " + str(svc.get("version", ""))
                                    if svc.get("ok") else "unreachable"))
    ol = t.get("ollama") or {}
    lines.append(f"Ollama {ol.get('count', 0)} models" if ol.get("ok")
                 else "Ollama unreachable")
    return lines


if __name__ == "__main__":
    print("\n".join(hud_lines(collect())))
