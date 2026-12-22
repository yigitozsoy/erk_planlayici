"""Sistem tepsisi simgesi: pencere kapanınca uygulama arka planda yaşar (hatırlatıcılar + telefon eşitlemesi sürer)."""
import os

from PyQt6.QtCore import QObject
from PyQt6.QtGui import QIcon, QAction
from PyQt6.QtWidgets import QApplication, QSystemTrayIcon

from .glass import Menu
from .config import asset
from .i18n import t


def _app_icon() -> QIcon:
    app = QApplication.instance()
    if app is not None and not app.windowIcon().isNull():
        return app.windowIcon()
    ico = asset("logo.ico") if os.path.exists(asset("logo.ico")) else asset("logo.png")
    return QIcon(ico)


class TrayIcon(QObject):
    """Windows sistem tepsisi simgesi ve sağ tık menüsü. Tepsi yoksa (offscreen test) sessizce devre dışı kalır."""

    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self.menu = Menu(win)
        self.menu.aboutToShow.connect(self._fill_menu)
        self.icon = None
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.icon = QSystemTrayIcon(_app_icon(), self)
            self.icon.setToolTip("erk")
            self.icon.setContextMenu(self.menu)
            self.icon.activated.connect(self._activated)
        self._fill_menu()

    def _fill_menu(self):
        m = self.menu
        m.clear()
        w = self.win
        a_open = QAction(t("tray_open"), m)
        a_open.triggered.connect(w.bring_front)
        m.addAction(a_open)
        m.addSeparator()
        for label, cb in (
            (t("qc_title") + "\tCtrl+N", lambda: (w.bring_front(), w.quick_command())),
            (t("pal_title") + "\tCtrl+K", lambda: (w.bring_front(), w.open_palette())),
            (t("plan_day"), w.open_plan),
            (t("sd_open"), w.open_shutdown),
        ):
            a = QAction(label, m)
            a.triggered.connect(cb)
            m.addAction(a)
        m.addSeparator()
        a_desk = QAction(t("tray_widget"), m)
        a_desk.setCheckable(True)
        a_desk.setChecked(bool(w.desk is not None and w.desk.isVisible()))
        a_desk.triggered.connect(lambda checked: w.set_desk(bool(checked)))
        m.addAction(a_desk)
        a_prefs = QAction(t("preferences"), m)
        a_prefs.triggered.connect(lambda: (w.bring_front(), w.show_prefs()))
        m.addAction(a_prefs)
        m.addSeparator()
        a_quit = QAction(t("tray_quit"), m)
        a_quit.triggered.connect(w.quit_app)
        m.addAction(a_quit)

    def _activated(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.win.bring_front()

    def set_visible(self, on: bool):
        if self.icon is not None:
            self.icon.setVisible(bool(on))

    def hide(self):
        if self.icon is not None:
            self.icon.hide()

    def is_active(self) -> bool:
        return bool(self.icon is not None and self.icon.isVisible())
