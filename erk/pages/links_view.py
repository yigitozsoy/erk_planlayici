"""Kütüphane > Sonra izle / oku ve Yer imleri (links koleksiyonu, erk/links.py).

Sonra: kart vitrini (16:9 görsel, başlık, site · tür · dakika, Tamam düğmesi); tıkla = tarayıcıda aç.
Yer imleri: klasör klasör satırlar. Ekle = bağlantı penceresi (panodaki adres hazır gelir); sayfada Ctrl+V da ekler.
Başlık / görsel arka planda bir kez çekilir (Fetcher, win'e bağlı: sayfa yenilense de iş sürer).
"""
import os
from datetime import datetime

from PyQt6.QtCore import Qt, QObject, QRectF, QPointF, QUrl, pyqtSignal
from PyQt6.QtGui import QPainter, QPainterPath, QPixmap, QDesktopServices, QGuiApplication
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton

from .. import icons, links as lk
from ..components import Card, ChipBar, Row, clear_layout, sub_label, button
from ..config import IMAGES_DIR, day_today
from ..forms import edit_item, item_menu
from ..i18n import t
from ..theme import color, qcolor
from ..widgets import ThemedDialog
from .wishlist import WishGrid

_cache = {}


def open_url(url):
    if url:
        QDesktopServices.openUrl(QUrl(url))


def meta_text(x):
    parts = [x.get("site") or lk.host_of(x.get("url")), t("lk_kind_" + (x.get("kind") or "site"))]
    if x.get("minutes"):
        parts.append(t("dur_m", m=int(x["minutes"])))
    return " · ".join(p for p in parts if p)


def thumb(x, wd, ht, radius=10):
    """Görsel kırpılarak doldurur; yoksa tür ikonu gri zeminde."""
    path = os.path.join(IMAGES_DIR, x["image"]) if x.get("image") else None
    has = bool(path and os.path.exists(path))
    key = (path if has else None, x.get("kind"), int(wd), int(ht), color("surface_hover"), color("text3"))
    if key in _cache:
        return _cache[key]
    dpr = 2
    pm = QPixmap(int(wd * dpr), int(ht * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    clip = QPainterPath()
    clip.addRoundedRect(QRectF(0, 0, wd, ht), radius, radius)
    p.setClipPath(clip)
    img = QPixmap(path) if has else QPixmap()
    if not img.isNull():
        sc = img.scaled(int(wd * dpr), int(ht * dpr), Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                        Qt.TransformationMode.SmoothTransformation)
        sc.setDevicePixelRatio(dpr)
        p.drawPixmap(QPointF((wd - sc.width() / dpr) / 2, (ht - sc.height() / dpr) / 2), sc)
    else:
        p.fillRect(QRectF(0, 0, wd, ht), qcolor("surface_hover"))
        isz = int(ht * 0.3)
        p.drawPixmap(QPointF((wd - isz) / 2, (ht - isz) / 2),
                     icons.pixmap(lk.KIND_ICON.get(x.get("kind"), "link"), color("text3"), isz))
    p.end()
    if len(_cache) > 300:
        _cache.clear()
    _cache[key] = pm
    return pm


# ============================================================ arka planda başlık / görsel
class Fetcher(QObject):
    """Kaydın başlığını / görselini bir kez çeker; bitince store'a yazar (sayfa store.changed ile yenilenir)."""

    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self.busy = set()

    def want(self, items):
        from .assets import offline
        if offline():
            return
        from .. import library
        for x in items:
            if x.get("img_tried") or x["id"] in self.busy or not x.get("url"):
                continue
            self.busy.add(x["id"])
            j = library.Job(lk.fetch_and_cover, x["url"], parent=self)
            j.done.connect(lambda f, i=x["id"]: self._done(i, f))
            j.failed.connect(lambda _e, i=x["id"]: self._done(i, {}))
            j.start()

    def _done(self, iid, fields):
        self.busy.discard(iid)
        cur = self.win.store.get("links", iid)
        if not cur:
            return
        f = {"img_tried": datetime.now().isoformat(timespec="seconds")}
        for k, v in (fields or {}).items():
            # elle değiştirilen başlık / tür korunur: yalnızca otomatik (adres) başlığın üstüne yaz
            if k == "title" and cur.get("title") not in (None, "", cur.get("url"), lk.host_of(cur.get("url"))):
                continue
            if k == "image" and cur.get("image"):
                continue
            f[k] = v
        self.win.store.update("links", iid, **f)


def fetcher(win):
    f = getattr(win, "_link_fetcher", None)
    if f is None:
        f = win._link_fetcher = Fetcher(win)
    return f


# ============================================================ ekleme
class AddLinkDialog(ThemedDialog):
    def __init__(self, win, lst="later", text=""):
        super().__init__(win, t("lk_add"))
        self.url = None
        self.resize(520, 10)
        v = QVBoxLayout(self)
        v.setContentsMargins(24, 20, 24, 16)
        v.setSpacing(10)
        h = QLabel(t("lk_add"))
        h.setStyleSheet("font-size: 17px; font-weight: 700;")
        v.addWidget(h)
        self.lists = ChipBar([(k, t("lk_list_" + k)) for k in lk.LISTS], lst)
        v.addWidget(self.lists)
        self.ed = QLineEdit(text)
        self.ed.setPlaceholderText(t("lk_url_ph"))
        self.ed.returnPressed.connect(self._ok)
        v.addWidget(self.ed)
        self.folder = QLineEdit()
        self.folder.setPlaceholderText(t("lk_folder_ph"))
        v.addWidget(self.folder)
        self.lists.changed.connect(lambda k: self.folder.setVisible(k == "bookmark"))
        self.folder.setVisible(lst == "bookmark")
        self.err = sub_label("")
        self.err.hide()
        v.addWidget(self.err)
        foot = QHBoxLayout()
        foot.addStretch(1)
        c = button(t("cancel"), kind="Flat")
        c.clicked.connect(self.reject)
        foot.addWidget(c)
        ok = button(t("lk_add_btn"), kind="Primary")
        ok.clicked.connect(self._ok)
        foot.addWidget(ok)
        v.addLayout(foot)
        self.ed.setFocus()
        self.ed.selectAll()

    def _ok(self):
        u = lk.norm_url(self.ed.text())
        if not u:
            self.err.setText(t("lk_bad_url"))
            self.err.show()
            return
        self.url = u
        self.accept()


def clipboard_url():
    try:
        return lk.norm_url(QGuiApplication.clipboard().text())
    except Exception:
        return None


def add_link(win, lst="later", url=None, ask=True):
    """Pencere (ask) ya da doğrudan ekler; kaydı döndürür."""
    folder = ""
    if ask or not url:
        d = AddLinkDialog(win, lst, url or clipboard_url() or "")
        if not d.exec() or not d.url:
            return None
        url, lst, folder = d.url, d.lists.current, d.folder.text().strip()
    x = lk.add(win.store, url, lst, **({"folder": folder} if folder else {}))
    fetcher(win).want([x])
    win.toast(t("lk_added_" + lst))
    return x


def link_menu(win, x, pos):
    s = win.store
    extra = [(t("lk_open"), lambda: open_url(x.get("url")))]
    if (x.get("list") or "later") == "later":
        extra.append((t("lk_undone") if x.get("done") else t("lk_done"), lambda: set_done(win, x, not x.get("done"))))
        extra.append((t("lk_to_bookmark"), lambda: s.update("links", x["id"], list="bookmark")))
    else:
        extra.append((t("lk_to_later"), lambda: s.update("links", x["id"], list="later", done=False)))
    extra.append((t("lk_copy"), lambda: QGuiApplication.clipboard().setText(x.get("url") or "")))
    item_menu(win, "links", x, pos, extra)


def set_done(win, x, on):
    win.store.update("links", x["id"], done=bool(on), done_at=day_today().isoformat() if on else None)


# ============================================================ Sonra: kartlar
class LinkCard(QWidget):
    clicked = pyqtSignal()
    menu = pyqtSignal(object)
    done = pyqtSignal(bool)

    def __init__(self, x, parent=None):
        super().__init__(parent)
        self.x = x
        self.setObjectName("WishCard")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(x.get("url") or "")
        fin = bool(x.get("done"))
        v = QVBoxLayout(self)
        v.setContentsMargins(8, 8, 8, 10)
        v.setSpacing(6)
        self.img = QLabel()
        if fin:
            from PyQt6.QtWidgets import QGraphicsOpacityEffect
            ef = QGraphicsOpacityEffect(self.img)
            ef.setOpacity(0.35)
            self.img.setGraphicsEffect(ef)
        v.addWidget(self.img)
        name = QLabel(x.get("title") or x.get("url") or "")
        name.setObjectName("WishName")
        name.setWordWrap(True)
        name.setMaximumHeight(40)
        v.addWidget(name)
        h = QHBoxLayout()
        h.setSpacing(4)
        from ..components import ElideLabel
        meta = ElideLabel(meta_text(x))
        meta.setObjectName("RowSub")
        h.addWidget(meta, 1)
        self.btn = QPushButton(t("lk_done_short") if fin else t("lk_mark"))
        self.btn.setObjectName("WishBtnOn" if fin else "WishBtn")
        self.btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn.clicked.connect(lambda: self.done.emit(not fin))
        h.addWidget(self.btn)
        v.addLayout(h)
        self.set_width(196)

    def set_width(self, wd):
        wd = int(wd)
        if getattr(self, "_wd", None) == wd:
            return
        self._wd = wd
        self.setFixedWidth(wd)
        iw = wd - 16
        ih = int(iw * 9 / 16)
        self.img.setFixedSize(iw, ih)
        self.img.setPixmap(thumb(self.x, iw, ih))

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()

    def contextMenuEvent(self, e):
        self.menu.emit(e.globalPos())


class LaterCard(Card):
    FILTERS = ("all", "video", "article", "site", "done")

    def __init__(self, win):
        super().__init__(t("lk_later"), add_tip=t("lk_add"))
        self.win, self.store = win, win.store
        self.add_clicked.connect(lambda: add_link(win, "later"))
        self.filter = "all"
        self.chips_host = QWidget()
        self.chips_lay = QHBoxLayout(self.chips_host)
        self.chips_lay.setContentsMargins(0, 0, 0, 4)
        self.grid = WishGrid()
        self.layout().addWidget(self.chips_host)
        self.layout().addWidget(self.grid)
        self.empty_lbl = sub_label(t("lk_empty_later"))
        self.empty_lbl.setWordWrap(True)
        self.layout().addWidget(self.empty_lbl)

    def _set_filter(self, k):
        self.filter = k
        self.refresh()

    def refresh(self):
        todo, fin = lk.later(self.store), lk.later(self.store, done=True)
        clear_layout(self.chips_lay)
        opts = [("all", t("all"))] + [(k, t("lk_kind_" + k + "_pl")) for k in lk.KINDS
                                      if any(x.get("kind") == k for x in todo)]
        if fin:
            opts.append(("done", t("lk_finished_tab", n=len(fin))))
        if self.filter not in [k for k, _ in opts]:
            self.filter = "all"
        bar = ChipBar(opts, self.filter)
        bar.changed.connect(self._set_filter)
        self.chips_lay.addWidget(bar)
        self.chips_host.setVisible(len(opts) > 1)
        show = fin if self.filter == "done" else [x for x in todo if self.filter in ("all", x.get("kind"))]
        cards = []
        for x in show:
            c = LinkCard(x)
            c.clicked.connect(lambda x=x: open_url(x.get("url")))
            c.menu.connect(lambda pos, x=x: link_menu(self.win, x, pos))
            c.done.connect(lambda on, x=x: set_done(self.win, x, on))
            cards.append(c)
        self.grid.set_cards(cards)
        self.grid.setVisible(bool(show))
        self.empty_lbl.setVisible(not show)
        mins = sum(int(x.get("minutes") or 0) for x in todo)
        sub = t("lk_sub", n=len(todo)) if todo else ""
        if mins:
            sub += " · " + t("lk_sub_min", m=mins)
        self.set_sub(sub)
        fetcher(self.win).want(todo)


# ============================================================ Yer imleri
class BookmarksCard(Card):
    def __init__(self, win):
        super().__init__(t("lk_bookmarks"), add_tip=t("lk_add"))
        self.win, self.store = win, win.store
        self.add_clicked.connect(lambda: add_link(win, "bookmark"))

    def refresh(self):
        self.clear()
        groups = lk.bookmarks(self.store)
        n = sum(len(v) for v in groups.values())
        self.set_sub(t("lk_sub_bm", n=n) if n else "")
        if not groups:
            self.empty(t("lk_empty_bm"))
            return
        for folder, items in groups.items():
            if len(groups) > 1 or folder:
                hd = QLabel(folder or t("lk_no_folder"))
                hd.setObjectName("FieldLabel")
                hd.setContentsMargins(4, 8, 0, 2)
                self.add(hd)
            for x in items:
                title = x.get("title") or x.get("url") or ""
                site = x.get("site") or lk.host_of(x.get("url"))
                r = Row(title, "" if site == title else site, icon=lk.KIND_ICON.get(x.get("kind"), "link"))
                r.setToolTip(x.get("url") or "")
                r.clicked.connect(lambda x=x: open_url(x.get("url")))
                r.menu_requested.connect(lambda pos, x=x: link_menu(self.win, x, pos))
                self.add(r)
        fetcher(self.win).want([x for v in groups.values() for x in v])


def edit_link(win, x):
    return edit_item(win, "links", x)
