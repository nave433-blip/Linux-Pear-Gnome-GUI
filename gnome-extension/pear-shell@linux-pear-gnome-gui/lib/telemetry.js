// PULSE telemetry for the Pear GNOME backend.
//
// Read-only, honest states: every metric is either a measured value or
// null (rendered "unavailable" by callers) — never a fabricated zero.
// Sources: /proc/stat (CPU delta), /proc/meminfo, /proc/net/dev (rates),
// /sys/class/thermal (temperature), nvidia-smi when present (GPU/VRAM).
// No shell strings: subprocesses are fixed argv arrays.

import Gio from 'gi://Gio';
import GLib from 'gi://GLib';

function readFile(path) {
    return new Promise(resolve => {
        try {
            Gio.File.new_for_path(path).load_contents_async(null, (file, res) => {
                try {
                    const [, contents] = file.load_contents_finish(res);
                    resolve(new TextDecoder().decode(contents));
                } catch (e) {
                    resolve(null);
                }
            });
        } catch (e) {
            resolve(null);
        }
    });
}

export function runArgv(argv, timeoutMs = 3000) {
    return new Promise(resolve => {
        let proc;
        try {
            proc = Gio.Subprocess.new(argv,
                Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE);
        } catch (e) {
            resolve(null); // tool not installed: unavailable, not an error
            return;
        }
        const killer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, timeoutMs, () => {
            try { proc.force_exit(); } catch (e) { /* already gone */ }
            return GLib.SOURCE_REMOVE;
        });
        proc.communicate_utf8_async(null, null, (p, res) => {
            GLib.source_remove(killer);
            try {
                const [, stdout] = p.communicate_utf8_finish(res);
                resolve(p.get_successful() ? stdout : null);
            } catch (e) {
                resolve(null);
            }
        });
    });
}

export class Pulse {
    constructor() {
        this._prevCpu = null;
        this._prevNet = null;
        this._prevNetTime = 0;
    }

    async _cpu() {
        const text = await readFile('/proc/stat');
        const line = text?.split('\n').find(l => l.startsWith('cpu '));
        if (!line)
            return null;
        const fields = line.trim().split(/\s+/).slice(1).map(Number);
        const idle = fields[3] + (fields[4] || 0);
        const total = fields.reduce((a, b) => a + b, 0);
        const prev = this._prevCpu;
        this._prevCpu = {idle, total};
        if (!prev || total <= prev.total)
            return null; // first sample primes the delta
        return Math.round(100 * (1 - (idle - prev.idle) / (total - prev.total)));
    }

    async _ram() {
        const text = await readFile('/proc/meminfo');
        if (!text)
            return null;
        const get = key => {
            const m = text.match(new RegExp(`^${key}:\\s+(\\d+)`, 'm'));
            return m ? Number(m[1]) : null;
        };
        const total = get('MemTotal');
        const avail = get('MemAvailable');
        if (!total || avail === null)
            return null;
        return Math.round(100 * (1 - avail / total));
    }

    async _net() {
        const text = await readFile('/proc/net/dev');
        if (!text)
            return null;
        let rx = 0, tx = 0;
        for (const line of text.split('\n').slice(2)) {
            const [iface, rest] = line.split(':');
            if (!rest || iface.trim() === 'lo')
                continue;
            const f = rest.trim().split(/\s+/).map(Number);
            rx += f[0] || 0;
            tx += f[8] || 0;
        }
        const now = GLib.get_monotonic_time() / 1e6;
        const prev = this._prevNet;
        const prevTime = this._prevNetTime;
        this._prevNet = {rx, tx};
        this._prevNetTime = now;
        if (!prev || now <= prevTime)
            return null;
        const dt = now - prevTime;
        return {
            downMBs: Math.max(0, (rx - prev.rx) / dt / 1e6),
            upMBs: Math.max(0, (tx - prev.tx) / dt / 1e6),
        };
    }

    async _temp() {
        // First readable thermal zone; many desktops expose none.
        for (let i = 0; i < 8; i++) {
            const text = await readFile(`/sys/class/thermal/thermal_zone${i}/temp`);
            const milli = text ? Number(text.trim()) : NaN;
            if (Number.isFinite(milli) && milli > 0)
                return Math.round(milli / 1000);
        }
        return null;
    }

    async _gpu() {
        const out = await runArgv(['nvidia-smi',
            '--query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu',
            '--format=csv,noheader,nounits']);
        if (!out)
            return null;
        const p = out.trim().split(',').map(s => Number(s.trim()));
        if (p.length < 4 || p.some(Number.isNaN))
            return null;
        return {util: p[0], vramUsed: p[1], vramTotal: p[2], temp: p[3]};
    }

    async sample() {
        const [cpu, ram, net, temp, gpu] = await Promise.all(
            [this._cpu(), this._ram(), this._net(), this._temp(), this._gpu()]);
        return {cpu, ram, net, temp, gpu, at: new Date()};
    }

    static format(s) {
        const pct = v => v === null || v === undefined ? 'unavailable' : `${v}%`;
        const lines = [`CPU ${pct(s.cpu)}   RAM ${pct(s.ram)}`];
        lines.push(s.gpu
            ? `GPU ${s.gpu.util}%  VRAM ${s.gpu.vramUsed}/${s.gpu.vramTotal} MiB  ${s.gpu.temp}°C`
            : 'GPU unavailable');
        lines.push(s.net
            ? `Net ↓ ${s.net.downMBs.toFixed(1)}  ↑ ${s.net.upMBs.toFixed(1)} MB/s`
            : 'Net unavailable');
        lines.push(s.temp !== null && s.temp !== undefined
            ? `Temp ${s.temp}°C` : 'Temp unavailable');
        return lines;
    }
}
