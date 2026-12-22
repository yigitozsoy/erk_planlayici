"""Geliştirici konsolu: erk.cli komutlarını uygulamanın içinden yazmak için (Claude'un kullandığı kapının aynısı).

Kısayol Esc'nin altındaki, 1'in solundaki tuş (Türkçe Q klavyede "). Klavye düzeninden bağımsız olsun diye fiziksel
tuş (Windows tarama kodu 41) yakalanır:
  Shift + "   geliştirici modunu açar / kapatır (prefs dev_mode; açılınca konsol da gelir)
  "           geliştirici modu açıkken konsolu açar / kapatır (yazı alanındayken " normal yazılır; konsolun satırı
              boşken " konsolu kapatır)
Esc kapatır. ↑ / ↓ geçmiş (prefs console_history), Tab komut / koleksiyon / sayfa adını tamamlar.
Konsolun kendi komutları: help, clear (cls), go <sayfa>, exit. Geri kalan her şey cli.run'a gider; açık depoda
çalıştığı için ekran hemen yenilenir.
"""
import shlex

from PyQt6.QtCore import Qt, QEvent, QObject, QPropertyAnimation, QEasingCurve, QRect, QTimer
from PyQt6.QtGui import QFont, QPainter, QTextCharFormat, QTextCursor, QColor
from PyQt6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QPlainTextEdit, QLineEdit, QLabel,
                             QAbstractSpinBox, QTextEdit)

from . import cli, glass
from .config import prefs
from .i18n import t
from .theme import theme, color, RADIUS

SCAN_CODE = 41                          # Esc'nin altındaki tuş (US ` / TR-Q ")
_FALLBACK_KEYS = (Qt.Key.Key_QuoteDbl, Qt.Key.Key_QuoteLeft, Qt.Key.Key_Eacute, Qt.Key.Key_AsciiTilde)
BUILTINS = ("help", "clear", "cls", "go", "exit")
HISTORY_MAX = 100


def is_console_key(e):
    """Esc'nin altındaki tuş mu (tarama kodu; yapay olaylarda tarama kodu 0 → tuş koduna bakılır)."""
    sc = e.nativeScanCode()
    if sc:
        return (sc & 0xFF) == SCAN_CODE
    return e.key() in _FALLBACK_KEYS


def _is_text_input(w):
    return isinstance(w, (QLineEdit, QPlainTextEdit, QTextEdit, QAbstractSpinBox)) and not getattr(w, "isReadOnly", lambda: False)()


class Console(QWidget):
    """Pencerenin üstünden aşağı inen panel (başlık çubuğunun altında, sayfaların üstünde)."""

    def __init__(self, win):
        super().__init__(win.centralWidget())
        self.win = win
        self.setObjectName("Console")
        self._glass = None
        self.hide()
        v = QVBoxLayout(self)
        v.setContentsMargins(14, 10, 14, 10)
        v.setSpacing(6)
        head = QHBoxLayout()
        self.title = QLabel(t("con_title"))
        self.title.setObjectName("ConsoleTitle")
        head.addWidget(self.title)
        head.addStretch(1)
        self.hint = QLabel(t("con_hint"))
        self.hint.setObjectName("ConsoleHint")
        head.addWidget(self.hint)
        v.addLayout(head)
        mono = QFont("Cascadia Mono")
        mono.setStyleHint(QFont.StyleHint.Monospace)
        mono.setFamilies(["Cascadia Mono", "Consolas", "Courier New"])
        mono.setPointSizeF(10)
        self.out = QPlainTextEdit()
        self.out.setObjectName("ConsoleOut")
        self.out.setReadOnly(True)
        self.out.setFont(mono)
        self.out.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.out.setMaximumBlockCount(4000)
        v.addWidget(self.out, 1)
        row = QHBoxLayout()
        row.setSpacing(8)
        self.prompt = QLabel("›")
        self.prompt.setObjectName("ConsolePrompt")
        self.prompt.setFont(mono)
        row.addWidget(self.prompt)
        self.edit = QLineEdit()
        self.edit.setObjectName("ConsoleIn")
        self.edit.setFont(mono)
        self.edit.setPlaceholderText(t("con_ph"))
        self.edit.returnPressed.connect(self._submit)
        self.edit.installEventFilter(self)
        row.addWidget(self.edit, 1)
        v.addLayout(row)
        self.history = list(prefs.get("console_history") or [])[-HISTORY_MAX:]
        self._hpos = len(self.history)
        self._anim = None
        self._greeted = False
        theme.bind(self, Console._restyle)
        win.stack.currentChanged.connect(lambda _i: QTimer.singleShot(0, self._refresh_glass))

    # ------------------------------------------------------------ görünüm
    def _shoot(self):
        """Cam zemin panelin SON yerine göre bir kez hesaplanır; açılırken üstten kayarak görünür."""
        r, now = self._target_rect(), self.geometry()
        self.setGeometry(r)
        self._glass = glass.render(glass.under(self), radius=0, dense=True)
        self.setGeometry(now)
        self.update()

    def _refresh_glass(self, *_):
        if self.isVisible():
            self._shoot()

    def paintEvent(self, _e):
        if self._glass is not None:
            p = QPainter(self)
            p.drawImage(0, 0, self._glass)

    def _restyle(self):
        self._refresh_glass()
        self.setStyleSheet(f"""
            #ConsoleTitle {{ color: {color('text')}; font-weight: 600; }}
            #ConsoleHint {{ color: {color('text3')}; }}
            #ConsoleOut, #ConsoleIn, #ConsolePrompt {{ font-family: "Cascadia Mono", Consolas, "Courier New", monospace;
                                                       font-size: 13px; }}
            #ConsoleOut {{ background: transparent; color: {color('text')}; border: none; }}
            #ConsolePrompt {{ color: {color('text2')}; font-size: 15px; }}
            #ConsoleIn {{ background: {color('ctrl')}; color: {color('text')}; border: 1px solid {color('ctrl_border')};
                          border-radius: {RADIUS}px; padding: 6px 8px; }}
        """)

    def _target_rect(self):
        root = self.win.centralWidget()
        top = self.win.titlebar.geometry().bottom() + 1
        h = max(220, int((root.height() - top) * 0.45))
        return QRect(0, top, root.width(), h)

    def reposition(self):
        if self.isVisible() and (self._anim is None or self._anim.state() != QPropertyAnimation.State.Running):
            self.setGeometry(self._target_rect())
            self._shoot()

    def is_open(self):
        return self.isVisible()

    def open(self):
        if not self._greeted:
            self._greeted = True
            self._write(t("con_welcome"), "text3")
        r = self._target_rect()
        self.setGeometry(QRect(r.x(), r.y(), r.width(), 0))
        self.raise_()
        self._shoot()
        self.show()
        self._animate(r)
        self.edit.setFocus()

    def close_panel(self):
        if not self.isVisible():
            return
        r = self.geometry()
        a = self._animate(QRect(r.x(), r.y(), r.width(), 0))
        a.finished.connect(self.hide)
        self.win.stack.setFocus()

    def toggle(self):
        self.close_panel() if self.isVisible() else self.open()

    def _animate(self, end):
        if self._anim is not None:
            self._anim.stop()
        a = QPropertyAnimation(self, b"geometry", self)
        a.setDuration(140)
        a.setEasingCurve(QEasingCurve.Type.OutCubic)
        a.setStartValue(self.geometry())
        a.setEndValue(end)
        a.start()
        self._anim = a
        return a

    # ------------------------------------------------------------ yazma
    def _write(self, text, role="text"):
        fmt = QTextCharFormat()
        fmt.setForeground(QColor(color(role)))
        cur = self.out.textCursor()
        cur.movePosition(QTextCursor.MoveOperation.End)
        if not self.out.document().isEmpty():
            cur.insertText("\n")
        cur.insertText(text, fmt)
        self.out.setTextCursor(cur)
        self.out.ensureCursorVisible()

    def output_text(self):
        return self.out.toPlainText()

    # ------------------------------------------------------------ çalıştırma
    def _submit(self):
        line = self.edit.text().strip()
        self.edit.clear()
        if not line:
            return
        if not self.history or self.history[-1] != line:
            self.history.append(line)
            self.history = self.history[-HISTORY_MAX:]
            prefs.set("console_history", self.history)
        self._hpos = len(self.history)
        self.execute(line)

    def execute(self, line):
        """Bir satırı çalıştırır → (kod, çıktı). Testler de bunu çağırır."""
        self._write("› " + line, "text2")
        try:
            argv = shlex.split(line, posix=True)
        except ValueError as e:
            self._write(t("con_parse_err", e=str(e)), "bad")
            return 1, str(e)
        if not argv:
            return 0, ""
        cmd = argv[0].lower()
        if cmd in ("clear", "cls"):
            self.out.clear()
            return 0, ""
        if cmd == "exit":
            self.close_panel()
            return 0, ""
        if cmd == "go":
            return self._go(argv[1:])
        if cmd in ("help", "-h", "--help") and len(argv) == 1:
            code, text = cli.run(self.win.store, ["help"])
            text = t("con_help") + "\n\n" + text
        else:
            code, text = cli.run(self.win.store, argv)
        if text:
            self._write(text, "bad" if code else "text")
        return code, text

    def _page_names(self):
        keys = list(self.win.nav.keys()) + ["plan", "shutdown"]
        out = {}
        for k in keys:
            if not k or k == "-":
                continue
            out[k.lower()] = k
            name = t("nav_" + k)
            if name and not name.startswith("nav_"):
                out[name.lower()] = k
        return out

    def _go(self, args):
        names = self._page_names()
        q = " ".join(args).strip().lower()
        if not q:
            text = t("con_pages") + " " + ", ".join(sorted(set(names.values())))
            self._write(text, "text")
            return 0, text
        key = names.get(q) or next((v for n, v in names.items() if n.startswith(q)), None)
        if key is None:
            text = t("con_no_page", p=q)
            self._write(text, "bad")
            return 1, text
        if key == "plan":
            self.win.open_plan()
        elif key == "shutdown":
            self.win.open_shutdown()
        else:
            self.win.show_page(key)
        return 0, key

    # ------------------------------------------------------------ satır: geçmiş, tamamlama, kapatma
    def _complete(self):
        text = self.edit.text()
        parts = text.split(" ")
        word = parts[-1].lower()
        if len(parts) == 1:
            pool = sorted(set(cli.COMMANDS) | set(BUILTINS))
        elif parts[0].lower() == "go":
            pool = sorted(self._page_names())
        elif parts[0].lower() in ("list", "get", "add", "set", "del") and len(parts) == 2:
            from .store import COLLECTIONS
            pool = list(COLLECTIONS)
        else:
            return
        hits = [p for p in pool if p.startswith(word)]
        if len(hits) == 1:
            parts[-1] = hits[0]
            self.edit.setText(" ".join(parts) + " ")
        elif hits:
            common = hits[0]
            for h in hits[1:]:
                while not h.startswith(common):
                    common = common[:-1]
            if len(common) > len(word):
                parts[-1] = common
                self.edit.setText(" ".join(parts))
            else:
                self._write("  ".join(hits), "text3")

    def eventFilter(self, obj, e):
        if obj is self.edit and e.type() == QEvent.Type.KeyPress:
            k = e.key()
            if k == Qt.Key.Key_Escape:
                self.close_panel()
                return True
            if k == Qt.Key.Key_Tab:
                self._complete()
                return True
            if k in (Qt.Key.Key_Up, Qt.Key.Key_Down) and self.history:
                self._hpos = max(0, min(len(self.history), self._hpos + (-1 if k == Qt.Key.Key_Up else 1)))
                self.edit.setText(self.history[self._hpos] if self._hpos < len(self.history) else "")
                return True
        return super().eventFilter(obj, e)


class ConsoleKeys(QObject):
    """Uygulama düzeyinde tuş süzgeci: Shift+" geliştirici modu, " konsol."""

    def __init__(self, win, console):
        super().__init__(win)
        self.win = win
        self.console = console

    def handle(self, e):
        """Tuş olayını işler; işlediyse True (olay yutulur)."""
        if e.isAutoRepeat() or not is_console_key(e):
            return False
        mods = e.modifiers() & ~Qt.KeyboardModifier.KeypadModifier
        active = QApplication.activeWindow()
        if active is not None and active is not self.win:
            return False                        # açık bir iletişim kutusu varken dokunma
        if mods == Qt.KeyboardModifier.ShiftModifier:
            on = not prefs.get("dev_mode", False)
            prefs.set("dev_mode", on)
            self.win.toast(t("con_dev_on") if on else t("con_dev_off"))
            if on:
                self.console.open()
            else:
                self.console.close_panel()
            return True
        if mods != Qt.KeyboardModifier.NoModifier or not prefs.get("dev_mode", False):
            return False
        focus = QApplication.focusWidget()
        if focus is self.console.edit:
            if self.console.edit.text():
                return False                    # komutun içinde " yazılır (meal "pirinç:200")
            self.console.close_panel()
            return True
        if _is_text_input(focus):
            return False
        self.console.toggle()
        return True

    def eventFilter(self, obj, e):
        if e.type() == QEvent.Type.KeyPress and obj.isWidgetType() and obj.window() is self.win:
            try:
                return self.handle(e)
            except Exception:  # noqa: BLE001  (süzgeçte hata uygulamayı düşürmesin)
                import traceback
                traceback.print_exc()
                return False
        return False


def install(win):
    con = Console(win)
    keys = ConsoleKeys(win, con)
    QApplication.instance().installEventFilter(keys)
    win.console = con
    win.console_keys = keys
    return con

