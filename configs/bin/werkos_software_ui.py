#!/usr/bin/env python3
import locale
import subprocess
import sys
import threading

from werkos_software import (
    AppEntry,
    FLATSEAL_APP_ID,
    application_is_installed,
    installed_applications,
    install_application,
    launch_flatseal,
    load_catalog,
    remove_optional_applications,
)


TEXT = {
    "en": {
        "title": "WerkOS Software",
        "heading": "Find and install applications",
        "intro": (
            "Flatpak apps install for your user from Flathub. System packages use XBPS "
            "and request administrator authentication."
        ),
        "search": "Search apps...",
        "refresh": "Refresh",
        "checking": "Checking installed applications...",
        "ready": "Choose an application to install.",
        "refresh_failed": "Could not check installed applications",
        "install": "Install",
        "installed": "Installed",
        "installing": "Installing...",
        "install_failed": "Could not install application",
        "installed_ok": "Installation completed.",
        "recommended": "Recommended",
        "flatpak": "Flatpak · Flathub",
        "xbps": "System package · XBPS",
        "empty": "No matching applications.",
        "install_tab": "Install",
        "remove_tab": "Remove",
        "permissions_tab": "Permissions",
        "remove_optional": "Remove optional applications",
        "remove_optional_confirm": "Remove all user Flatpak apps and installed optional catalog packages?",
        "remove_optional_warning": "WerkOS critical system packages are protected.",
        "permissions_intro": "Manage sandbox permissions for Flatpak applications.",
        "open_flatseal": "Open Flatseal",
        "install_flatseal": "Install Flatseal",
        "launch_failed": "Could not open Flatseal",
        "no_optional": "No optional applications are installed.",
    },
    "uk": {
        "title": "Програми WerkOS",
        "heading": "Знайдіть і встановіть програми",
        "intro": (
            "Flatpak-програми встановлюються для вашого користувача з Flathub. "
            "Системні пакети встановлюються через XBPS із запитом пароля адміністратора."
        ),
        "search": "Пошук програм...",
        "refresh": "Оновити список",
        "checking": "Перевіряю встановлені програми...",
        "ready": "Виберіть програму для встановлення.",
        "refresh_failed": "Не вдалося перевірити встановлені програми",
        "install": "Встановити",
        "installed": "Встановлено",
        "installing": "Встановлення...",
        "install_failed": "Не вдалося встановити програму",
        "installed_ok": "Встановлення завершено.",
        "recommended": "Рекомендовано",
        "flatpak": "Flatpak · Flathub",
        "xbps": "Системний пакет · XBPS",
        "empty": "Програм за цим запитом не знайдено.",
        "install_tab": "Встановити",
        "remove_tab": "Видалити",
        "permissions_tab": "Дозволи",
        "remove_optional": "Видалити необов'язкові програми",
        "remove_optional_confirm": "Видалити всі Flatpak-програми поточного користувача та необов'язкові пакети з каталогу?",
        "remove_optional_warning": "Критичні системні пакети WerkOS захищені.",
        "permissions_intro": "Керуйте дозволами sandbox-програм Flatpak.",
        "open_flatseal": "Відкрити Flatseal",
        "install_flatseal": "Встановити Flatseal",
        "launch_failed": "Не вдалося відкриття Flatseal",
        "no_optional": "Необов'язкових встановлених програм немає.",
    },
}


def current_language():
    language = locale.getlocale()[0] or ""
    return "uk" if language.lower().startswith("uk") else "en"


def main():
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import GLib, Gtk
    except (ImportError, ValueError) as error:
        print(f"WerkOS Software requires GTK 3 and PyGObject: {error}", file=sys.stderr)
        return 1

    try:
        apps = load_catalog()
    except ValueError as error:
        print(f"WerkOS Software: {error}", file=sys.stderr)
        return 1

    language = current_language()
    text = TEXT[language]

    class SoftwareWindow(Gtk.Window):
        def __init__(self):
            super().__init__(title=text["title"])
            self.set_default_size(760, 640)
            self.set_border_width(18)
            self.apps = sorted(apps, key=lambda app: not app.get("featured", False))
            self.text = text
            self.language = language
            self.installed = {}
            self.states_known = False
            self.busy = False
            self.pending_app_id = None
            self.rows = {}

            root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
            self.add(root)

            heading = Gtk.Label()
            heading.set_markup(f"<big><b>{text['heading']}</b></big>")
            heading.set_xalign(0)
            root.pack_start(heading, False, False, 0)

            intro = Gtk.Label(label=text["intro"])
            intro.set_xalign(0)
            intro.set_line_wrap(True)
            root.pack_start(intro, False, False, 0)

            notebook = Gtk.Notebook()
            notebook.set_tab_pos(Gtk.PositionType.TOP)
            root.pack_start(notebook, True, True, 0)

            install_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            toolbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            self.search = Gtk.SearchEntry()
            self.search.set_placeholder_text(text["search"])
            self.search.set_hexpand(True)
            self.search.connect("search-changed", self.filter_apps)
            toolbar.pack_start(self.search, True, True, 0)

            self.refresh_button = Gtk.Button(label=text["refresh"])
            self.refresh_button.connect("clicked", self.refresh)
            toolbar.pack_end(self.refresh_button, False, False, 0)
            install_page.pack_start(toolbar, False, False, 0)

            scroll = Gtk.ScrolledWindow()
            scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
            self.app_list = Gtk.ListBox()
            self.app_list.set_selection_mode(Gtk.SelectionMode.NONE)
            scroll.add(self.app_list)
            install_page.pack_start(scroll, True, True, 0)

            self.status = Gtk.Label(label=text["checking"])
            self.status.set_xalign(0)
            install_page.pack_start(self.status, False, False, 0)
            notebook.append_page(install_page, Gtk.Label(label=text["install_tab"]))

            remove_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
            remove_page.set_border_width(12)
            remove_warning = Gtk.Label(label=text["remove_optional_warning"])
            remove_warning.set_xalign(0)
            remove_warning.set_line_wrap(True)
            remove_page.pack_start(remove_warning, False, False, 0)
            self.remove_optional_button = Gtk.Button(label=text["remove_optional"])
            self.remove_optional_button.set_sensitive(False)
            self.remove_optional_button.connect("clicked", self.remove_optional_clicked)
            remove_page.pack_start(self.remove_optional_button, False, False, 0)
            notebook.append_page(remove_page, Gtk.Label(label=text["remove_tab"]))

            permissions_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
            permissions_page.set_border_width(12)
            permissions_intro = Gtk.Label(label=text["permissions_intro"])
            permissions_intro.set_xalign(0)
            permissions_intro.set_line_wrap(True)
            permissions_page.pack_start(permissions_intro, False, False, 0)
            self.flatseal_button = Gtk.Button(label=text["checking"])
            self.flatseal_button.set_sensitive(False)
            self.flatseal_button.connect("clicked", self.flatseal_clicked)
            permissions_page.pack_start(self.flatseal_button, False, False, 0)
            notebook.append_page(
                permissions_page,
                Gtk.Label(label=text["permissions_tab"]),
            )

            for app in self.apps:
                self.add_app_row(app)
            self.show_all()
            self.refresh(None)

        def add_app_row(self, app: AppEntry):
            row = Gtk.ListBoxRow()
            row.set_selectable(False)
            row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            row_box.set_border_width(10)
            row.add(row_box)

            icon = Gtk.Image.new_from_icon_name("applications-other", Gtk.IconSize.DIALOG)
            row_box.pack_start(icon, False, False, 0)

            details = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            details.set_hexpand(True)
            name = Gtk.Label(label=app["name"][self.language])
            name.set_xalign(0)
            name.set_line_wrap(True)
            details.pack_start(name, False, False, 0)

            category = app["category"][self.language]
            if app.get("featured", False):
                category = f"{self.text['recommended']} · {category}"
            description = Gtk.Label(
                label=(
                    f"{app['summary'][self.language]}\n"
                    f"{category} · {app['publisher']} · "
                    f"{self.text[app['source']]} · {app['id']}"
                )
            )
            description.set_xalign(0)
            description.set_line_wrap(True)
            details.pack_start(description, False, False, 0)
            row_box.pack_start(details, True, True, 0)

            button = Gtk.Button(label=self.text["checking"])
            button.set_sensitive(False)
            button.connect("clicked", self.install_clicked, app)
            row_box.pack_end(button, False, False, 0)
            self.app_list.add(row)
            self.rows[app["id"]] = (row, button)

        def filter_apps(self, _entry):
            query = self.search.get_text().strip().casefold()
            for app in self.apps:
                row, _button = self.rows[app["id"]]
                searchable = " ".join(
                    (
                        app["id"],
                        app["name"]["en"],
                        app["name"]["uk"],
                        app["summary"]["en"],
                        app["summary"]["uk"],
                        app["category"]["en"],
                        app["category"]["uk"],
                    )
                ).casefold()
                row.set_visible(query in searchable)
            if query and not any(row.get_visible() for row, _button in self.rows.values()):
                self.status.set_text(self.text["empty"])
            elif self.states_known and not self.busy:
                self.status.set_text(self.text["ready"])

        def refresh(self, _button):
            if self.busy:
                return
            self.busy = True
            self.states_known = False
            self.status.set_text(self.text["checking"])
            self.update_buttons()
            threading.Thread(target=self.refresh_worker, daemon=True).start()

        def refresh_worker(self):
            try:
                installed = installed_applications(self.apps)
            except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
                GLib.idle_add(self.refresh_finished, None, str(error))
                return
            GLib.idle_add(self.refresh_finished, installed, "")

        def refresh_finished(self, installed, error):
            self.busy = False
            self.states_known = not error
            if error:
                self.status.set_text(f"{self.text['refresh_failed']}: {error}")
                self.show_error(self.text["refresh_failed"], error)
            else:
                self.installed = installed
                self.status.set_text(self.text["ready"])
            self.update_buttons()
            self.update_secondary_buttons()
            return GLib.SOURCE_REMOVE

        def install_clicked(self, _button, app: AppEntry):
            if self.busy or not self.states_known:
                return
            if application_is_installed(app, self.installed):
                return
            self.busy = True
            self.pending_app_id = app["id"]
            self.status.set_text(f"{self.text['installing']} {app['name'][self.language]}")
            self.update_buttons()
            threading.Thread(target=self.install_worker, args=(app,), daemon=True).start()

        def install_worker(self, app: AppEntry):
            try:
                install_application(app)
            except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
                GLib.idle_add(self.install_finished, app, str(error))
                return
            GLib.idle_add(self.install_finished, app, "")

        def install_finished(self, app: AppEntry, error: str):
            self.busy = False
            self.pending_app_id = None
            if error:
                self.status.set_text(f"{self.text['install_failed']}: {app['name'][self.language]}")
                self.show_error(self.text["install_failed"], error)
            else:
                self.installed.setdefault(app["source"], set()).update(
                    app.get("packages", [app["id"]])
                )
                self.status.set_text(
                    f"{self.text['installed_ok']} {app['name'][self.language]}"
                )
            self.update_buttons()
            return GLib.SOURCE_REMOVE

        def update_buttons(self):
            self.refresh_button.set_sensitive(not self.busy)
            for app in self.apps:
                _row, button = self.rows[app["id"]]
                is_installed = application_is_installed(app, self.installed)
                if self.pending_app_id == app["id"]:
                    button.set_label(self.text["installing"])
                else:
                    button.set_label(self.text["installed"] if is_installed else self.text["install"])
                button.set_sensitive(self.states_known and not self.busy and not is_installed)

        def update_secondary_buttons(self):
            optional_xbps = any(
                app["source"] == "xbps"
                and application_is_installed(app, self.installed)
                and app["id"] not in {"werkos-control", "werkos-software"}
                for app in self.apps
            )
            optional_flatpak = bool(self.installed.get("flatpak", set()))
            self.remove_optional_button.set_sensitive(
                self.states_known
                and not self.busy
                and (optional_xbps or optional_flatpak)
            )
            flatseal_installed = FLATSEAL_APP_ID in self.installed.get("flatpak", set())
            self.flatseal_button.set_label(
                self.text["open_flatseal"]
                if flatseal_installed
                else self.text["install_flatseal"]
            )
            self.flatseal_button.set_sensitive(self.states_known and not self.busy)

        def remove_optional_clicked(self, _button):
            if self.busy or not self.states_known:
                return
            dialog = Gtk.MessageDialog(
                transient_for=self,
                modal=True,
                message_type=Gtk.MessageType.WARNING,
                buttons=Gtk.ButtonsType.OK_CANCEL,
                text=self.text["remove_optional_confirm"],
            )
            dialog.format_secondary_text(self.text["remove_optional_warning"])
            response = dialog.run()
            dialog.destroy()
            if response != Gtk.ResponseType.OK:
                return
            self.busy = True
            self.status.set_text(self.text["remove_optional"])
            self.update_buttons()
            self.update_secondary_buttons()
            threading.Thread(target=self.remove_optional_worker, daemon=True).start()

        def remove_optional_worker(self):
            try:
                remove_optional_applications(self.apps, self.installed)
            except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
                GLib.idle_add(self.remove_optional_finished, str(error))
                return
            GLib.idle_add(self.remove_optional_finished, "")

        def remove_optional_finished(self, error):
            self.busy = False
            if error:
                self.status.set_text(self.text["refresh_failed"])
                self.show_error(self.text["remove_optional"], error)
            else:
                self.status.set_text(self.text["ready"])
            self.refresh(None)
            return GLib.SOURCE_REMOVE

        def flatseal_clicked(self, _button):
            if self.busy or not self.states_known:
                return
            flatseal_installed = FLATSEAL_APP_ID in self.installed.get("flatpak", set())
            if flatseal_installed:
                self.busy = True
                self.update_secondary_buttons()
                threading.Thread(target=self.launch_flatseal_worker, daemon=True).start()
                return
            flatseal = next(
                app for app in self.apps if app["id"] == FLATSEAL_APP_ID
            )
            self.busy = True
            self.pending_app_id = flatseal["id"]
            self.update_buttons()
            self.update_secondary_buttons()
            threading.Thread(
                target=self.install_worker,
                args=(flatseal,),
                daemon=True,
            ).start()

        def launch_flatseal_worker(self):
            try:
                launch_flatseal()
            except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
                GLib.idle_add(self.launch_flatseal_finished, str(error))
                return
            GLib.idle_add(self.launch_flatseal_finished, "")

        def launch_flatseal_finished(self, error):
            self.busy = False
            self.update_secondary_buttons()
            if error:
                self.status.set_text(self.text["launch_failed"])
                self.show_error(self.text["launch_failed"], error)
            return GLib.SOURCE_REMOVE

        def show_error(self, title: str, message: str):
            dialog = Gtk.MessageDialog(
                transient_for=self,
                modal=True,
                message_type=Gtk.MessageType.ERROR,
                buttons=Gtk.ButtonsType.CLOSE,
                text=title,
            )
            dialog.format_secondary_text(message)
            dialog.run()
            dialog.destroy()

    window = SoftwareWindow()
    window.connect("destroy", Gtk.main_quit)
    Gtk.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
