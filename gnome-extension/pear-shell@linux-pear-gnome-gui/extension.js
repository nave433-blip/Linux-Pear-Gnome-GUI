// Pear Shell — native GNOME Shell backend (GNOME 45–49, ESM).
//
// GNOME does not expose layer-shell to third-party clients, so this
// backend lives inside gnome-shell as an extension and uses native
// surfaces: panel indicators, the overview, Quick Settings, the
// notification/date menu, Shell.AppSystem and the workspace manager.
// The GTK3 layer-shell backend (pear_shell.py) is unchanged and stays
// the COSMIC/Sway/Hyprland path.
//
// Honest limits: styling is translucency, not blur-behind (GNOME has
// no public blur API for extensions); any feature whose native API or
// tool is missing degrades to an "unavailable" state instead of a
// fake control. Every actor/signal/timer created in enable() is torn
// down in disable().

import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';

import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';

import {Pulse} from './lib/telemetry.js';
import * as Controls from './lib/controls.js';

const PEAR_GLYPH = '🍐'; // placeholder mark; original SVG ships in assets/

function launchArgv(argv) {
    try {
        Gio.Subprocess.new(argv, Gio.SubprocessFlags.NONE);
        return true;
    } catch (e) {
        return false;
    }
}

export default class PearShellExtension extends Extension {
    enable() {
        this._settings = this.getSettings();
        this._pulse = new Pulse();
        this._signals = [];   // [object, id]
        this._timers = [];
        this._actors = [];
        // Feature isolation: one broken surface must not kill the rest.
        for (const step of [this._buildPearMenu, this._buildWorkspaces,
                            this._buildWindowsButton, this._buildDock,
                            this._startTelemetry]) {
            try {
                step.call(this);
            } catch (e) {
                console.error(`Pear Shell: ${step.name} failed: ${e}`);
            }
        }
    }

    disable() {
        for (const id of this._timers ?? [])
            GLib.source_remove(id);
        for (const [obj, id] of this._signals ?? []) {
            try { obj.disconnect(id); } catch (e) { /* already gone */ }
        }
        for (const actor of this._actors ?? []) {
            try { Main.layoutManager.removeChrome(actor); } catch (e) { /* not chrome */ }
            actor.destroy();
        }
        for (const btn of [this._pearButton, this._wsButton, this._winButton]) {
            try { btn?.destroy(); } catch (e) { /* already gone */ }
        }
        this._timers = this._signals = this._actors = null;
        this._pearButton = this._wsButton = this._winButton = null;
        this._dock = this._tooltip = null;
        this._settings = this._pulse = null;
    }

    _connect(obj, signal, fn) {
        this._signals.push([obj, obj.connect(signal, fn)]);
    }

    // ---------- Pear menu (panel, left) ----------
    _buildPearMenu() {
        const button = new PanelMenu.Button(0.0, 'Pear Menu', false);
        button.add_child(new St.Label({
            text: PEAR_GLYPH, style_class: 'pear-glyph',
            y_align: Clutter.ActorAlign.CENTER,
        }));
        const menu = button.menu;

        const header = new PopupMenu.PopupMenuItem('Pear Shell — GNOME backend',
            {reactive: false});
        header.label.style_class = 'pear-menu-header';
        menu.addMenuItem(header);
        menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());

        this._addSearch(menu);
        this._addItem(menu, 'All Applications', () => Main.overview.showApps());
        this._addItem(menu, 'Overview', () => Main.overview.toggle());
        this._addItem(menu, 'Files', () => launchArgv(['nautilus']));
        this._addItem(menu, 'Terminal', () => launchArgv(['gnome-terminal']));
        this._addItem(menu, 'Settings', () => launchArgv(['gnome-control-center']));
        menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());

        // Native Quick Settings + notifications/calendar integration.
        this._addItem(menu, 'Quick Settings', () => this._openStatusArea('quickSettings'));
        this._addItem(menu, 'Notifications & Calendar', () => this._openStatusArea('dateMenu'));
        this._addControls(menu);
        menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());

        this._pulseItem = new PopupMenu.PopupMenuItem('PULSE …', {reactive: false});
        this._pulseItem.label.style_class = 'pear-pulse';
        menu.addMenuItem(this._pulseItem);
        menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());

        this._addItem(menu, 'Lock', () => Main.screenShield?.lock(true));
        this._addItem(menu, 'About Pear Shell', () => this._about());
        this._connect(menu, 'open-state-changed', (_m, open) => {
            if (open)
                this._refreshPulse();
        });

        Main.panel.addToStatusArea(`${this.uuid}-pear`, button, 0, 'left');
        this._pearButton = button;
    }

    _addItem(menu, label, action) {
        const item = new PopupMenu.PopupMenuItem(label);
        item.connect('activate', action);
        menu.addMenuItem(item);
        return item;
    }

    _openStatusArea(name) {
        const area = Main.panel.statusArea?.[name];
        if (area?.menu)
            area.menu.open();
        else
            Main.notify('Pear Shell', `${name} unavailable on this GNOME version`);
    }

    _about() {
        Main.notify('Pear Shell',
            'Linux Pear GNOME GUI — native GNOME backend. ' +
            'Translucent glass (no blur-behind API in GNOME).');
    }

    // Searchable launcher over the GNOME app registry.
    _addSearch(menu) {
        const entry = new St.Entry({
            style_class: 'pear-search', hint_text: 'Search applications…',
            can_focus: true, x_expand: true,
        });
        const holder = new PopupMenu.PopupBaseMenuItem({reactive: false});
        holder.add_child(entry);
        menu.addMenuItem(holder);
        this._searchResults = new PopupMenu.PopupMenuSection();
        menu.addMenuItem(this._searchResults);
        entry.clutter_text.connect('text-changed', () => {
            const query = entry.get_text().trim().toLowerCase();
            this._searchResults.removeAll();
            if (!query)
                return;
            const apps = Shell.AppSystem.get_default().get_installed()
                .filter(app => app.get_name().toLowerCase().includes(query) ||
                               (app.get_description() ?? '').toLowerCase().includes(query))
                .slice(0, 8);
            if (!apps.length) {
                this._searchResults.addMenuItem(
                    new PopupMenu.PopupMenuItem('No matches', {reactive: false}));
                return;
            }
            for (const app of apps) {
                const item = new PopupMenu.PopupImageMenuItem(
                    app.get_name(), app.get_icon());
                item.connect('activate', () => app.activate());
                this._searchResults.addMenuItem(item);
            }
        });
    }

    // Wi-Fi/Bluetooth/volume adapters; states refreshed on menu open.
    _addControls(menu) {
        const section = new PopupMenu.PopupSubMenuMenuItem('System Controls');
        menu.addMenuItem(section);
        const rows = {};
        const defs = [
            ['Wi-Fi', Controls.networkState, Controls.wifiToggle],
            ['Bluetooth', Controls.bluetoothState, Controls.bluetoothToggle],
            ['Volume', Controls.volumeState, () => Controls.volumeStep(5)],
            ['Brightness', Controls.brightnessState, null],
            ['Battery', Controls.powerState, null],
        ];
        for (const [label, probe, action] of defs) {
            const item = new PopupMenu.PopupMenuItem(`${label}: …`,
                {reactive: !!action});
            if (action) {
                item.connect('activate', async () => {
                    await action();
                    this._refreshControls(rows, defs);
                });
            }
            section.menu.addMenuItem(item);
            rows[label] = item;
        }
        this._connect(menu, 'open-state-changed', (_m, open) => {
            if (open)
                this._refreshControls(rows, defs);
        });
    }

    async _refreshControls(rows, defs) {
        for (const [label, probe] of defs) {
            try {
                const {state} = await probe();
                rows[label].label.text = `${label}: ${state}`;
            } catch (e) {
                rows[label].label.text = `${label}: unavailable`;
            }
        }
    }

    // ---------- Workspace indicators (panel, left) ----------
    _buildWorkspaces() {
        const button = new PanelMenu.Button(0.0, 'Pear Workspaces', true);
        this._wsBox = new St.BoxLayout({style_class: 'pear-workspaces'});
        button.add_child(this._wsBox);
        button.menu.addMenuItem(new PopupMenu.PopupMenuItem(
            'Workspaces (click a number to switch)', {reactive: false}));
        Main.panel.addToStatusArea(`${this.uuid}-workspaces`, button, 1, 'left');
        this._wsButton = button;
        const wm = global.workspace_manager;
        this._connect(wm, 'notify::n-workspaces', () => this._refreshWorkspaces());
        this._connect(wm, 'active-workspace-changed', () => this._refreshWorkspaces());
        this._refreshWorkspaces();
    }

    _refreshWorkspaces() {
        if (!this._wsBox)
            return;
        this._wsBox.destroy_all_children();
        const wm = global.workspace_manager;
        const active = wm.get_active_workspace_index();
        for (let i = 0; i < wm.get_n_workspaces(); i++) {
            const btn = new St.Button({
                label: `${i + 1}`,
                style_class: i === active ? 'pear-ws pear-ws-active' : 'pear-ws',
            });
            btn.connect('clicked', () =>
                wm.get_workspace_by_index(i)?.activate(global.get_current_time()));
            this._wsBox.add_child(btn);
        }
    }

    // ---------- Open windows: enumeration, previews, activation ----------
    _buildWindowsButton() {
        const button = new PanelMenu.Button(0.0, 'Pear Windows', false);
        button.add_child(new St.Label({
            text: 'Windows', style_class: 'pear-panel-label',
            y_align: Clutter.ActorAlign.CENTER,
        }));
        this._connect(button.menu, 'open-state-changed', (_m, open) => {
            if (open)
                this._refreshWindows(button.menu);
        });
        Main.panel.addToStatusArea(`${this.uuid}-windows`, button, 2, 'left');
        this._winButton = button;
    }

    _windows() {
        try {
            return global.display.get_tab_list(Meta.TabList.NORMAL, null)
                .filter(w => !w.is_skip_taskbar());
        } catch (e) {
            return global.get_window_actors()
                .map(a => a.meta_window)
                .filter(w => w && !w.is_skip_taskbar());
        }
    }

    _refreshWindows(menu) {
        menu.removeAll();
        const windows = this._windows();
        if (!windows.length) {
            menu.addMenuItem(new PopupMenu.PopupMenuItem(
                'No open windows', {reactive: false}));
            return;
        }
        for (const win of windows) {
            const item = new PopupMenu.PopupBaseMenuItem();
            const box = new St.BoxLayout({vertical: true, style_class: 'pear-win'});
            // Live preview via Clutter.Clone of the window actor; fall
            // back to title-only if cloning is unavailable.
            try {
                const actor = win.get_compositor_private();
                if (actor) {
                    const clone = new Clutter.Clone({source: actor});
                    const [w, h] = actor.get_size();
                    const scale = Math.min(220 / Math.max(w, 1), 130 / Math.max(h, 1), 1);
                    clone.set_size(Math.round(w * scale), Math.round(h * scale));
                    box.add_child(clone);
                }
            } catch (e) { /* title-only fallback */ }
            box.add_child(new St.Label({
                text: win.get_title() ?? '(untitled)',
                style_class: 'pear-win-title',
            }));
            item.add_child(box);
            item.connect('activate', () => Main.activateWindow(win));
            menu.addMenuItem(item);
        }
    }

    // ---------- Dock: favorites + running, magnification, tooltip ----------
    _buildDock() {
        this._dock = new St.BoxLayout({style_class: 'pear-dock'});
        this._tooltip = new St.Label({style_class: 'pear-tooltip', visible: false});
        Main.layoutManager.addChrome(this._dock,
            {affectsStruts: true, trackFullscreen: true});
        Main.layoutManager.addChrome(this._tooltip, {trackFullscreen: true});
        this._actors.push(this._dock, this._tooltip);
        this._connect(Main.layoutManager, 'monitors-changed',
            () => this._positionDock());
        const appSystem = Shell.AppSystem.get_default();
        this._connect(appSystem, 'app-state-changed', () => this._refreshDock());
        this._connect(new Gio.Settings({schema_id: 'org.gnome.shell'}),
            'changed::favorite-apps', () => this._refreshDock());
        this._connect(this._settings, 'changed', () => {
            this._refreshDock();
            this._positionDock();
        });
        this._refreshDock();
        this._positionDock();
    }

    _dockApps() {
        const appSystem = Shell.AppSystem.get_default();
        const favorites = new Gio.Settings({schema_id: 'org.gnome.shell'})
            .get_strv('favorite-apps');
        const seen = new Set();
        const apps = [];
        for (const id of favorites) {
            const app = appSystem.lookup_app(id);
            if (app && !seen.has(id)) {
                seen.add(id);
                apps.push(app);
            }
        }
        for (const app of appSystem.get_running()) {
            if (!seen.has(app.get_id())) {
                seen.add(app.get_id());
                apps.push(app);
            }
        }
        return apps;
    }

    _refreshDock() {
        if (!this._dock)
            return;
        this._dock.destroy_all_children();
        const size = this._settings.get_int('dock-icon-size');
        const magnify = this._settings.get_boolean('dock-magnification');
        const buttons = [];
        for (const app of this._dockApps()) {
            const running = app.get_state() === Shell.AppState.RUNNING;
            const cell = new St.BoxLayout({vertical: true, style_class: 'pear-dock-cell'});
            const icon = new St.Icon({gicon: app.get_icon(), icon_size: size});
            const btn = new St.Button({style_class: 'pear-dock-btn', child: icon});
            btn.connect('clicked', () => {
                if (running && app.get_windows().length)
                    Main.activateWindow(app.get_windows()[0]);
                else
                    app.activate();
            });
            cell.add_child(btn);
            cell.add_child(new St.Label({
                text: running ? '●' : ' ',
                style_class: 'pear-rundot',
                x_align: Clutter.ActorAlign.CENTER,
            }));
            const index = buttons.length;
            btn.connect('notify::hover', () => {
                const hover = btn.hover;
                if (magnify) {
                    buttons.forEach((b, i) => {
                        const d = Math.abs(i - index);
                        const s = !hover ? 1 : d === 0 ? 1.35 : d === 1 ? 1.15 : 1;
                        b.set_scale(s, s);
                    });
                }
                this._showTooltip(hover ? app.get_name() : null, btn);
            });
            buttons.push(btn);
            this._dock.add_child(cell);
        }
        this._positionDock();
    }

    _showTooltip(text, anchor) {
        if (!this._tooltip)
            return;
        if (!text) {
            this._tooltip.hide();
            return;
        }
        this._tooltip.text = text;
        this._tooltip.show();
        const [ax, ay] = anchor.get_transformed_position();
        const [, tw] = this._tooltip.get_preferred_width(-1);
        this._tooltip.set_position(
            Math.round(ax + anchor.width / 2 - tw / 2), Math.round(ay - 34));
    }

    _positionDock() {
        if (!this._dock)
            return;
        const monitors = Main.layoutManager.monitors;
        const wanted = this._settings.get_int('dock-monitor');
        const monitor = (wanted >= 0 && monitors[wanted]) ||
            Main.layoutManager.primaryMonitor;
        if (!monitor)
            return;
        const [, natW] = this._dock.get_preferred_width(-1);
        const [, natH] = this._dock.get_preferred_height(-1);
        this._dock.set_position(
            Math.round(monitor.x + (monitor.width - natW) / 2),
            Math.round(monitor.y + monitor.height - natH - 10));
    }

    // ---------- PULSE telemetry + fullscreen/game awareness ----------
    _fullscreenActive() {
        try {
            if (global.display.focus_window?.is_fullscreen())
                return true;
            return Main.layoutManager.monitors.some(m => m.inFullscreen);
        } catch (e) {
            return false;
        }
    }

    _startTelemetry() {
        const tick = async () => {
            await this._refreshPulse();
            // Reduced polling while a fullscreen window/game is active.
            const base = this._settings.get_int('telemetry-interval');
            const interval = this._fullscreenActive()
                ? Math.max(30, base * 6) : base;
            this._telemetryTimer = GLib.timeout_add_seconds(
                GLib.PRIORITY_DEFAULT, interval, () => {
                    tick();
                    return GLib.SOURCE_REMOVE;
                });
            this._timers.push(this._telemetryTimer);
        };
        tick();
    }

    async _refreshPulse() {
        if (!this._pulseItem || !this._settings?.get_boolean('show-pulse'))
            return;
        try {
            const sample = await this._pulse.sample();
            this._pulseItem.label.text =
                `PULSE\n${Pulse.format(sample).join('\n')}`;
        } catch (e) {
            this._pulseItem.label.text = 'PULSE unavailable';
        }
    }
}
