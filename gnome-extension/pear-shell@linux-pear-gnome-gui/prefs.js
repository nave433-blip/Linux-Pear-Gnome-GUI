// Pear Shell preferences (GNOME 45+ Adw).

import Adw from 'gi://Adw';
import Gio from 'gi://Gio';
import Gtk from 'gi://Gtk';

import {ExtensionPreferences} from 'resource:///org/gnome/shell/extensions/prefs.js';

export default class PearShellPreferences extends ExtensionPreferences {
    fillPreferencesWindow(window) {
        const settings = this.getSettings();
        const page = new Adw.PreferencesPage({title: 'Pear Shell'});
        const group = new Adw.PreferencesGroup({title: 'Dock & PULSE'});
        page.add(group);

        const spin = (title, key, lower, upper) => {
            const row = new Adw.SpinRow({
                title,
                adjustment: new Gtk.Adjustment({
                    lower, upper, step_increment: 1,
                    value: settings.get_int(key),
                }),
            });
            settings.bind(key, row, 'value', Gio.SettingsBindFlags.DEFAULT);
            group.add(row);
        };
        const toggle = (title, key) => {
            const row = new Adw.SwitchRow({title});
            settings.bind(key, row, 'active', Gio.SettingsBindFlags.DEFAULT);
            group.add(row);
        };

        spin('Dock icon size (px)', 'dock-icon-size', 28, 72);
        toggle('Dock magnification', 'dock-magnification');
        spin('Dock monitor (-1 = primary)', 'dock-monitor', -1, 15);
        toggle('Show PULSE telemetry', 'show-pulse');
        spin('Telemetry interval (s)', 'telemetry-interval', 2, 60);

        window.add(page);
    }
}
