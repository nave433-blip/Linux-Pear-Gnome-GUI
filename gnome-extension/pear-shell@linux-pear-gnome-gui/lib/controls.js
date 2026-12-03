// System-control adapters for the Pear GNOME backend.
//
// Each adapter reports {available, state} honestly: a missing tool or a
// failed probe is "unavailable", never a guessed on/off. Commands are
// fixed argv arrays (no shell). These complement — not replace —
// GNOME's own Quick Settings, which the extension opens natively.

import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import {runArgv} from './telemetry.js';

export async function networkState() {
    // NetworkManager via nmcli.
    const out = await runArgv(['nmcli', '-t', '-f', 'STATE', 'general']);
    if (out === null)
        return {available: false, state: 'unavailable'};
    return {available: true, state: out.trim() || 'unknown'};
}

export async function wifiToggle() {
    const out = await runArgv(['nmcli', 'radio', 'wifi']);
    if (out === null)
        return false;
    const next = out.trim() === 'enabled' ? 'off' : 'on';
    return (await runArgv(['nmcli', 'radio', 'wifi', next])) !== null;
}

export async function bluetoothState() {
    // BlueZ via bluetoothctl.
    const out = await runArgv(['bluetoothctl', 'show']);
    if (out === null)
        return {available: false, state: 'unavailable'};
    const m = out.match(/Powered:\s*(yes|no)/);
    return {available: true, state: m ? (m[1] === 'yes' ? 'on' : 'off') : 'unknown'};
}

export async function bluetoothToggle() {
    const s = await bluetoothState();
    if (!s.available)
        return false;
    const next = s.state === 'on' ? 'off' : 'on';
    return (await runArgv(['bluetoothctl', 'power', next])) !== null;
}

export async function volumeState() {
    // PipeWire/PulseAudio via pactl.
    const out = await runArgv(['pactl', 'get-sink-volume', '@DEFAULT_SINK@']);
    if (out === null)
        return {available: false, state: 'unavailable'};
    const m = out.match(/(\d+)%/);
    return {available: true, state: m ? `${m[1]}%` : 'unknown'};
}

export async function volumeStep(deltaPercent) {
    const sign = deltaPercent >= 0 ? '+' : '-';
    const arg = `${sign}${Math.abs(deltaPercent)}%`;
    return (await runArgv(['pactl', 'set-sink-volume', '@DEFAULT_SINK@', arg])) !== null;
}

export async function brightnessState() {
    // /sys/class/backlight is absent on most TV/desktop displays; that
    // is reported unavailable (display-controlled), never faked.
    const dir = Gio.File.new_for_path('/sys/class/backlight');
    let names = [];
    try {
        const en = dir.enumerate_children('standard::name',
            Gio.FileQueryInfoFlags.NONE, null);
        let info;
        while ((info = en.next_file(null)) !== null)
            names.push(info.get_name());
    } catch (e) {
        return {available: false, state: 'unavailable (display-controlled)'};
    }
    if (!names.length)
        return {available: false, state: 'unavailable (display-controlled)'};
    const base = `/sys/class/backlight/${names[0]}`;
    const read = path => new Promise(resolve => {
        Gio.File.new_for_path(path).load_contents_async(null, (f, res) => {
            try {
                const [, c] = f.load_contents_finish(res);
                resolve(Number(new TextDecoder().decode(c).trim()));
            } catch (e) {
                resolve(null);
            }
        });
    });
    const [cur, max] = await Promise.all(
        [read(`${base}/brightness`), read(`${base}/max_brightness`)]);
    if (!cur && cur !== 0 || !max)
        return {available: false, state: 'unavailable'};
    return {available: true, state: `${Math.round(100 * cur / max)}%`};
}

export function powerState() {
    // UPower DisplayDevice over the system bus.
    return new Promise(resolve => {
        try {
            Gio.DBus.system.call(
                'org.freedesktop.UPower',
                '/org/freedesktop/UPower/devices/DisplayDevice',
                'org.freedesktop.DBus.Properties', 'Get',
                new GLib.Variant('(ss)', ['org.freedesktop.UPower.Device', 'Percentage']),
                null, Gio.DBusCallFlags.NONE, 3000, null,
                (conn, res) => {
                    try {
                        const reply = conn.call_finish(res);
                        const pct = reply.deepUnpack()[0].deepUnpack();
                        resolve({available: true, state: `${Math.round(pct)}%`});
                    } catch (e) {
                        resolve({available: false, state: 'unavailable'});
                    }
                });
        } catch (e) {
            resolve({available: false, state: 'unavailable'});
        }
    });
}

