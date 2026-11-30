"""Üst çubuk (gamma ile aynı düzen): solda menü + logo + erk + •••, sağda hızlı ekle / tema / pencere düğmeleri."""
from PyQt6.QtCore import Qt, pyqtSignal, QPointF, QRectF
from PyQt6.QtGui import QPainter, QColor, QPen
from PyQt6.QtWidgets import QWidget, QHBoxLayout, QLabel, QToolButton

from .i18n import t
from .theme import theme, tinted_logo, current_name, is_mac
from .widgets import IconButton


class TrafficLight(QToolButton):
    """macOS pencere düğmesi: renkli daire, pencere çubuğunun üzerine gelince içinde ×, −, + belirir."""
    COLORS = {"close": ("#ff5f57", "#e0443e"), "min": ("#febc2e", "#dea123"), "max": ("#28c840", "#1aab29")}
    SIZE = 12

    def __init__(self, kind, parent=None):
        super().__init__(parent)
        self.kind = kind
        self.setFixedSize(self.SIZE + 2, self.SIZE + 2)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setToolTip(t({"close": "win_close", "min": "win_minimize", "max": "win_maximize"}[kind]))
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)

    def _group_hover(self):
        p = self.parentWidget()
        return p is not None and p.underMouse()

    def enterEvent(self, e):
        for b in self.parentWidget().findChildren(TrafficLight):
            b.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        for b in self.parentWidget().findChildren(TrafficLight):
            b.update()
        super().leaveEvent(e)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        fill, edge = self.COLORS[self.kind]
        r = QRectF(1, 1, self.SIZE, self.SIZE)
        p.setPen(QPen(QColor(edge), 0.6))
        p.setBrush(QColor(fill).darker(115) if self.isDown() else QColor(fill))
        p.drawEllipse(r)
        if self._group_hover():
            p.setPen(QPen(QColor(0, 0, 0, 150), 1.2, cap=Qt.PenCapStyle.RoundCap))
            c, d = r.center(), 2.6
            if self.kind == "close":
                p.drawLine(c + QPointF(-d, -d), c + QPointF(d, d))
                p.drawLine(c + QPointF(-d, d), c + QPointF(d, -d))
            else:
                p.drawLine(c + QPointF(-d - .4, 0), c + QPointF(d + .4, 0))
                if self.kind == "max":
                    p.drawLine(c + QPointF(0, -d - .4), c + QPointF(0, d + .4))
        p.end()


class TitleBar(QWidget):
    prefs_clicked = pyqtSignal()
    menu_clicked = pyqtSignal()
    search_clicked = pyqtSignal()
    quick_add = pyqtSignal()
    theme_clicked = pyqtSignal()
    desk_clicked = pyqtSignal()
    minimize = pyqtSignal()
    maximize = pyqtSignal()
    close = pyqtSignal()

    HEIGHT = 56

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("TitleBar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedHeight(self.HEIGHT)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 0, 0, 0)
        lay.setSpacing(4)
        self._lay = lay

        # macOS görünümünde pencere düğmeleri solda (trafik ışıkları); erk görünümünde sağda
        self.lights = QWidget(self)
        ll = QHBoxLayout(self.lights)
        ll.setContentsMargins(4, 0, 10, 0)
        ll.setSpacing(8)
        for kind, sig in (("close", self.close), ("min", self.minimize), ("max", self.maximize)):
            b = TrafficLight(kind, self.lights)
            b.clicked.connect(sig.emit)
            ll.addWidget(b)
        lay.addWidget(self.lights)

        self.btn_menu = IconButton("menu", t("toggle_nav"), 40, 24)
        self.btn_menu.clicked.connect(self.menu_clicked.emit)
        lay.addWidget(self.btn_menu)

        brand = QWidget(self)
        bl = QHBoxLayout(brand)
        bl.setContentsMargins(8, 0, 4, 0)
        bl.setSpacing(5)
        self.logo = QLabel()
        theme.bind(self.logo, lambda l: l.setPixmap(tinted_logo(24, l.devicePixelRatioF())))
        bl.addWidget(self.logo)
        self.wordmark = QLabel("erk")
        self.wordmark.setObjectName("Wordmark")
        bl.addWidget(self.wordmark)
        lay.addWidget(brand)
        self.btn_prefs = IconButton("more_horiz", t("preferences"), 36, 24)
        self.btn_prefs.clicked.connect(self.prefs_clicked.emit)
        box = QHBoxLayout()
        box.setContentsMargins(0, 6, 0, 0)  # "erk" küçük harflerinin görsel ortasıyla hizalı
        box.addWidget(self.btn_prefs)
        lay.addLayout(box)

        lay.addStretch(1)
        self.btn_search = IconButton("search", t("pal_tip"), 40, 22)
        self.btn_search.clicked.connect(self.search_clicked.emit)
        self.btn_add = IconButton("add", t("quick_add"), 40, 24)
        self.btn_add.clicked.connect(self.quick_add.emit)
        self.btn_desk = IconButton("widgets", t("desk_tip"), 40, 22, checkable=True)
        self.btn_desk.clicked.connect(self.desk_clicked.emit)
        self.btn_theme = IconButton("moon", t("theme"), 40, 22)
        self.btn_theme.clicked.connect(self.theme_clicked.emit)
        for b in (self.btn_search, self.btn_add, self.btn_desk, self.btn_theme):
            lay.addWidget(b)
        lay.addSpacing(10)
        self.btn_min = self._win_btn("win_min", "WinBtn", self.minimize)
        self.btn_max = self._win_btn("win_max", "WinBtn", self.maximize)
        self.btn_close = self._win_btn("close", "WinClose", self.close)
        for b in (self.btn_min, self.btn_max, self.btn_close):
            lay.addWidget(b, 0, Qt.AlignmentFlag.AlignTop)
        self.update_theme_icon()
        theme.changed.connect(lambda _: self.update_theme_icon())

    def _apply_style(self):
        mac = is_mac()
        self.lights.setVisible(mac)
        for b in (self.btn_min, self.btn_max, self.btn_close):
            b.setVisible(not mac)
        self.setFixedHeight(46 if mac else self.HEIGHT)
        self._lay.setContentsMargins(14 if mac else 12, 0, 8 if mac else 0, 0)

    def is_drag_area(self, widget):
        return widget is self or widget is None or widget is self.wordmark or widget is self.logo

    def _win_btn(self, icon_name, obj, sig):
        b = QToolButton(self)
        b.setObjectName(obj)
        b.setFixedSize(46, 34)
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        theme.icon(b, icon_name, "text", 16)
        b.clicked.connect(sig.emit)
        return b

    def update_theme_icon(self):
        self._apply_style()
        dark = current_name() == "dark"
        self.btn_theme.set_icon_name("sun" if dark else "moon")
        self.btn_theme.setToolTip(t("light_mode") if dark else t("dark_mode"))

    def set_desk(self, on):
        self.btn_desk.setChecked(on)
        self.btn_desk.setToolTip(t("desk_tip_on") if on else t("desk_tip"))

    def set_maximized(self, on):
        theme.icon(self.btn_max, "win_restore" if on else "win_max", "text", 16)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and not self.window().isFullScreen():
            h = self.window().windowHandle()
            if h:
                h.startSystemMove()
                return
        super().mousePressEvent(e)

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.maximize.emit()
            return
        super().mouseDoubleClickEvent(e)
