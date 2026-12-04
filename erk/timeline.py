"""Günün zaman şeridi (sabah planı, 2. adım): saatli program kutuları + aradaki boş zamanlar.
Boş bir aralığa tıklanınca gap_clicked(başlangıç dk, bitiş dk, ekran konumu) yayılır; kutuya tıklanınca item_clicked."""
from datetime import datetime

from PyQt6.QtCore import Qt, pyqtSignal, QRectF, QPointF
from PyQt6.QtGui import QPainter, QPen, QColor, QFont, QFontMetrics, QPainterPath
from PyQt6.QtWidgets import QWidget, QSizePolicy, QToolTip

from .i18n import t
from .theme import theme, qcolor, BAD, RADIUS

MIN_GAP = 30          # bundan kısa boşluklar gösterilmez (dk)


def to_min(hhmm):
    try:
        h, m = str(hhmm).split(":")[:2]
        return int(h) * 60 + int(m)
    except (ValueError, AttributeError):
        return None


def hhmm(m):
    m = max(0, min(24 * 60 - 1, int(m)))
    return f"{m // 60:02d}:{m % 60:02d}"


def fmt_dur(m):
    h, mm = divmod(int(m), 60)
    if h and mm:
        return t("dur_hm", h=h, m=mm)
    return t("dur_h", h=h) if h else t("dur_m", m=mm)


def find_gaps(blocks, start, end, min_gap=MIN_GAP):
    """blocks: (a, b) dakika aralıkları. [start, end] içindeki boşluklar."""
    out, cur = [], start
    for a, b in sorted(blocks):
        if b <= cur:
            continue
        if a > cur and a - cur >= min_gap:
            out.append((cur, min(a, end)))
        cur = max(cur, b)
        if cur >= end:
            break
    if end - cur >= min_gap:
        out.append((cur, end))
    return [(a, b) for a, b in out if b - a >= min_gap]


class DayTimeline(QWidget):
    item_clicked = pyqtSignal(object)            # öğe dict'i
    gap_clicked = pyqtSignal(int, int, object)   # başlangıç, bitiş (dk), QPoint

    TOP = 20
    BAR = 46

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setMinimumHeight(self.TOP + self.BAR + 8)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.items, self.gaps = [], []
        self.h0, self.h1 = 8, 22
        self.now = None
        self._hover = None
        theme.bind(self, lambda w: w.update())

    def sizeHint(self):
        from PyQt6.QtCore import QSize
        return QSize(600, self.TOP + self.BAR + 8)

    def set_items(self, items, now=None):
        """items: dict(start, end (dk), title, important, ...). now: dakika (bugün değilse None)."""
        self.items = sorted(items, key=lambda x: x["start"])
        self.now = now
        h0, h1 = 8, 22
        for x in self.items:
            h0 = min(h0, x["start"] // 60)
            h1 = max(h1, -(-x["end"] // 60))
        self.h0, self.h1 = h0, min(24, h1)
        free_from = self.h0 * 60
        if now is not None:
            free_from = max(free_from, -(-now // 15) * 15)   # şu andan (çeyreğe yuvarla) sonrası
        self.gaps = find_gaps([(x["start"], x["end"]) for x in self.items], free_from, self.h1 * 60)
        self.update()

    # ------------------------------------------------------------ geometri
    def _x(self, m):
        w = self.width() - 2
        return 1 + (m - self.h0 * 60) / max(1, (self.h1 - self.h0) * 60) * w

    def _rect(self, a, b):
        return QRectF(self._x(a), self.TOP, max(3.0, self._x(b) - self._x(a)), self.BAR)

    def _hit(self, pos):
        for x in reversed(self.items):
            if self._rect(x["start"], x["end"]).contains(QPointF(pos)):
                return ("item", x)
        for g in self.gaps:
            if self._rect(*g).contains(QPointF(pos)):
                return ("gap", g)
        return None

    # ------------------------------------------------------------ çizim
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        f = QFont(self.font())
        f.setPixelSize(11)
        p.setFont(f)
        fm = QFontMetrics(f)
        text2, text3, text = qcolor("text2"), qcolor("text3"), qcolor("text")
        # saat çizgileri
        step = 1 if self.width() / max(1, self.h1 - self.h0) > 44 else 2
        for h in range(self.h0, self.h1 + 1, step):
            x = self._x(h * 60)
            p.setPen(text3)
            label = f"{h:02d}"
            tx = min(max(0.0, x - fm.horizontalAdvance(label) / 2), self.width() - fm.horizontalAdvance(label))
            p.drawText(QPointF(tx, 12), label)
            c = QColor(text3)
            c.setAlpha(60)
            p.setPen(QPen(c, 1))
            p.drawLine(QPointF(x, self.TOP - 3), QPointF(x, self.TOP + self.BAR))
        # zemin
        track = qcolor("surface")
        track.setAlpha(110)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(track)
        p.drawRoundedRect(QRectF(self._x(self.h0 * 60), self.TOP, self._x(self.h1 * 60) - self._x(self.h0 * 60),
                                 self.BAR), RADIUS, RADIUS)
        # geçmiş saatler soluk
        if self.now is not None and self.now > self.h0 * 60:
            shade = QColor(qcolor("bg"))
            shade.setAlpha(120)
            p.setBrush(shade)
            p.drawRoundedRect(QRectF(self._x(self.h0 * 60), self.TOP,
                                     self._x(min(self.now, self.h1 * 60)) - self._x(self.h0 * 60), self.BAR),
                               RADIUS, RADIUS)
        # boşluklar
        for g in self.gaps:
            r = self._rect(*g).adjusted(2, 4, -2, -4)
            hov = self._hover == ("gap", g)
            pen = QPen(text2 if hov else text3, 1, Qt.PenStyle.DashLine)
            p.setPen(pen)
            hb = QColor(text)
            hb.setAlpha(22 if hov else 0)
            p.setBrush(hb)
            p.drawRoundedRect(r, RADIUS, RADIUS)
            label = t("tl_free", d=fmt_dur(g[1] - g[0]))
            if fm.horizontalAdvance(label) + 10 < r.width():
                p.setPen(text2 if hov else text3)
                p.drawText(r, Qt.AlignmentFlag.AlignCenter, label)
            elif fm.horizontalAdvance("+") + 6 < r.width():
                p.setPen(text3)
                p.drawText(r, Qt.AlignmentFlag.AlignCenter, "+")
        # kutular
        for x in self.items:
            r = self._rect(x["start"], x["end"]).adjusted(1, 2, -1, -2)
            imp = x.get("important")
            hov = self._hover == ("item", x)
            if imp:
                bg = QColor(BAD)
                bg.setAlpha(70 if hov else 48)
                border = QColor(BAD)
            else:
                bg = qcolor("surface_hover" if hov else "surface")
                border = None
            p.setPen(QPen(border, 1) if border else Qt.PenStyle.NoPen)
            p.setBrush(bg)
            p.drawRoundedRect(r, RADIUS, RADIUS)
            if r.width() > 26:
                tr = r.adjusted(6, 3, -4, -3)
                p.setPen(QColor(BAD) if imp else text)
                fb = QFont(f)
                fb.setWeight(QFont.Weight.DemiBold)
                p.setFont(fb)
                p.drawText(tr, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
                           QFontMetrics(fb).elidedText(x["title"], Qt.TextElideMode.ElideRight, int(tr.width())))
                p.setFont(f)
                p.setPen(text2)
                p.drawText(tr, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom,
                           fm.elidedText(hhmm(x["start"]), Qt.TextElideMode.ElideRight, int(tr.width())))
        # şimdi çizgisi
        if self.now is not None and self.h0 * 60 <= self.now <= self.h1 * 60:
            x = self._x(self.now)
            p.setPen(QPen(QColor(BAD), 2))
            p.drawLine(QPointF(x, self.TOP - 4), QPointF(x, self.TOP + self.BAR + 2))
            p.setBrush(QColor(BAD))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(x, self.TOP - 4), 3.5, 3.5)
        p.end()

    # ------------------------------------------------------------ fare
    def mouseMoveEvent(self, e):
        h = self._hit(e.position().toPoint())
        if h != self._hover:
            self._hover = h
            self.setCursor(Qt.CursorShape.PointingHandCursor if h else Qt.CursorShape.ArrowCursor)
            self.update()
            if h and h[0] == "item":
                x = h[1]
                QToolTip.showText(e.globalPosition().toPoint(),
                                  f"{hhmm(x['start'])}–{hhmm(x['end'])}  {x['title']}", self)
            elif h:
                QToolTip.showText(e.globalPosition().toPoint(),
                                  f"{hhmm(h[1][0])}–{hhmm(h[1][1])} · {t('tl_free_tip')}", self)
            else:
                QToolTip.hideText()

    def leaveEvent(self, e):
        self._hover = None
        self.update()

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton:
            return
        h = self._hit(e.position().toPoint())
        if not h:
            return
        if h[0] == "item":
            self.item_clicked.emit(h[1])
        else:
            self.gap_clicked.emit(h[1][0], h[1][1], e.globalPosition().toPoint())


class VTimeline(QWidget):
    """Bugün sayfasının dikey saat çizelgesi: solda saatler, kutular türüne göre renkli (theme.block_color; önemli =
    kırmızı, görev = kesikli), çakışanlar yan yana, geçmiş kutular soluk, şu an kırmızı çizgi.
    items: dict(start, end (dk), title, sub, kind, important, coll, item).
    Kutuya tıkla → item_clicked(dict); sağ tık → item_menu(dict, QPoint); boş saate tıkla → gap_clicked(a, b, QPoint)
    (fareyle gelince boşluk kesikli çizilir); bir görev satırı (DRAG_MIME "tasks:id") bırakılınca dropped(coll, id, dk)."""
    item_clicked = pyqtSignal(object)
    item_menu = pyqtSignal(object, object)
    gap_clicked = pyqtSignal(int, int, object)
    dropped = pyqtSignal(str, str, int)

    PPH = 40          # saat başına piksel
    LEFT = 46         # saat yazıları
    TOP = 8

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setAcceptDrops(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.items, self.gaps, self.cols = [], [], {}
        self.h0, self.h1 = 0, 24       # tüm gün (kullanıcı 0-24 istedi); Bugün'de kart içinde kayar
        self.now = None
        self._hover = None
        self._drop_m = None
        self.setFixedHeight(self._height())
        theme.bind(self, lambda w: w.update())

    def _height(self):
        return self.TOP * 2 + (self.h1 - self.h0) * self.PPH

    def set_items(self, items, now=None):
        self.items = sorted(items, key=lambda x: (x["start"], -x["end"]))
        self.now = now
        # çakışma sütunları: her kümedeki kutular yan yana
        self.cols, cluster, end = {}, [], -1
        for x in self.items + [None]:
            if x is None or x["start"] >= end:
                if cluster:
                    lanes = []
                    for y in cluster:
                        for k, last in enumerate(lanes):
                            if y["start"] >= last:
                                lanes[k] = y["end"]
                                self.cols[id(y)] = (k, 0)
                                break
                        else:
                            lanes.append(y["end"])
                            self.cols[id(y)] = (len(lanes) - 1, 0)
                    for y in cluster:
                        self.cols[id(y)] = (self.cols[id(y)][0], len(lanes))
                if x is None:
                    break
                cluster, end = [], -1
            cluster.append(x)
            end = max(end, x["end"])
        free_from = self.h0 * 60
        if now is not None:
            free_from = max(free_from, -(-now // 15) * 15)
        self.gaps = find_gaps([(x["start"], x["end"]) for x in self.items], free_from, self.h1 * 60)
        self.setFixedHeight(self._height())
        self.update()

    # ------------------------------------------------------------ geometri
    def _y(self, m):
        return self.TOP + (m - self.h0 * 60) / 60 * self.PPH

    def _m(self, y):
        return self.h0 * 60 + (y - self.TOP) / self.PPH * 60

    def _rect(self, x):
        k, n = self.cols.get(id(x), (0, 1))
        left, w = self.LEFT + 4, self.width() - self.LEFT - 6
        cw = w / max(1, n)
        y0, y1 = self._y(x["start"]), self._y(x["end"])
        return QRectF(left + k * cw + (2 if k else 0), y0 + 1, cw - (2 if n > 1 else 0), max(14.0, y1 - y0 - 2))

    def _gap_rect(self, g):
        return QRectF(self.LEFT + 4, self._y(g[0]) + 2, self.width() - self.LEFT - 6, self._y(g[1]) - self._y(g[0]) - 4)

    def _hit(self, pos):
        pt = QPointF(pos)
        for x in reversed(self.items):
            if self._rect(x).contains(pt):
                return ("item", x)
        for g in self.gaps:
            if self._gap_rect(g).contains(pt):
                return ("gap", g)
        return None

    # ------------------------------------------------------------ çizim
    def paintEvent(self, e):
        from .theme import block_color, is_dark
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        f = QFont(self.font())
        f.setPixelSize(11)
        p.setFont(f)
        fm = QFontMetrics(f)
        text, text2, text3 = qcolor("text"), qcolor("text2"), qcolor("text3")
        line = QColor(text)
        line.setAlpha(16)
        for h in range(self.h0, self.h1 + 1):
            y = self._y(h * 60)
            p.setPen(QPen(line, 1))
            p.drawLine(QPointF(self.LEFT - 4, y), QPointF(self.width(), y))
            if h < self.h1:
                p.setPen(text3)
                p.drawText(QRectF(0, y - 8, self.LEFT - 10, 16), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                           f"{h:02d}:00")
        # fareyle gelinen boşluk
        if self._hover and self._hover[0] == "gap":
            g = self._hover[1]
            r = self._gap_rect(g)
            p.setPen(QPen(text3, 1, Qt.PenStyle.DashLine))
            hb = QColor(text)
            hb.setAlpha(14)
            p.setBrush(hb)
            p.drawRoundedRect(r, RADIUS, RADIUS)
            p.setPen(text2)
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, t("tl_free", d=fmt_dur(g[1] - g[0])) + " · +")
        dark = is_dark()
        for x in self.items:
            r = self._rect(x)
            imp = x.get("important")
            kind = x.get("kind") or "task"
            col = QColor(BAD) if imp else QColor(block_color(kind))
            hov = self._hover == ("item", x)
            past = self.now is not None and x["end"] <= self.now
            p.setOpacity(0.45 if past and not hov else 1.0)
            if kind == "task" and not imp:
                c = QColor(col)
                c.setAlpha(150)
                p.setPen(QPen(c, 1, Qt.PenStyle.DashLine))
                bg = QColor(col)
                bg.setAlpha(26 if hov else 0)
                p.setBrush(bg)
                p.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), RADIUS, RADIUS)
            else:
                bg = QColor(col)
                bg.setAlpha((70 if hov else 52) if dark else (60 if hov else 40))
                path = QPainterPath()
                path.addRoundedRect(r, RADIUS, RADIUS)
                p.save()
                p.setClipPath(path)
                p.fillRect(r, bg)
                p.fillRect(QRectF(r.left(), r.top(), 3, r.height()), col)
                p.restore()
            tr = r.adjusted(9, 3, -6, -2)
            fb = QFont(f)
            fb.setPixelSize(12)
            fb.setWeight(QFont.Weight.DemiBold)
            p.setFont(fb)
            p.setPen(text)
            fmb = QFontMetrics(fb)
            p.drawText(QRectF(tr.left(), tr.top(), tr.width(), 16), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                       fmb.elidedText(x["title"], Qt.TextElideMode.ElideRight, int(tr.width())))
            if tr.height() >= 28:
                p.setFont(f)
                p.setPen(text2)
                sub = f"{hhmm(x['start'])}–{hhmm(x['end'])}" + (f" · {x['sub']}" if x.get("sub") else "")
                p.drawText(QRectF(tr.left(), tr.top() + 16, tr.width(), 14),
                           Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                           fm.elidedText(sub, Qt.TextElideMode.ElideRight, int(tr.width())))
            p.setFont(f)
        p.setOpacity(1.0)
        # şimdi çizgisi
        if self.now is not None and self.h0 * 60 <= self.now <= self.h1 * 60:
            y = self._y(self.now)
            p.setPen(QPen(QColor(BAD), 2))
            p.drawLine(QPointF(self.LEFT - 2, y), QPointF(self.width(), y))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(BAD))
            p.drawEllipse(QPointF(self.LEFT - 2, y), 4, 4)
        # bırakma göstergesi
        if self._drop_m is not None:
            y = self._y(self._drop_m)
            p.setPen(QPen(text, 1.5))
            p.drawLine(QPointF(self.LEFT + 4, y), QPointF(self.width(), y))
            lbl = hhmm(self._drop_m)
            bw = fm.horizontalAdvance(lbl) + 12
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(text)
            p.drawRoundedRect(QRectF(self.LEFT + 6, y - 9, bw, 18), 9, 9)
            p.setPen(qcolor("bg"))
            p.drawText(QRectF(self.LEFT + 6, y - 9, bw, 18), Qt.AlignmentFlag.AlignCenter, lbl)
        p.end()

    # ------------------------------------------------------------ fare
    def mouseMoveEvent(self, e):
        h = self._hit(e.position().toPoint())
        if h != self._hover:
            self._hover = h
            self.setCursor(Qt.CursorShape.PointingHandCursor if h else Qt.CursorShape.ArrowCursor)
            self.update()
            if h and h[0] == "item":
                x = h[1]
                tip = f"{hhmm(x['start'])}–{hhmm(x['end'])}  {x['title']}" + (chr(10) + x["sub"] if x.get("sub") else "")
                QToolTip.showText(e.globalPosition().toPoint(), tip, self)
            elif h:
                QToolTip.showText(e.globalPosition().toPoint(),
                                  f"{hhmm(h[1][0])}–{hhmm(h[1][1])} · {t('tl_free_tip')}", self)
            else:
                QToolTip.hideText()

    def leaveEvent(self, e):
        self._hover = None
        self.update()

    def mouseReleaseEvent(self, e):
        h = self._hit(e.position().toPoint())
        if not h:
            return
        pos = e.globalPosition().toPoint()
        if e.button() == Qt.MouseButton.RightButton:
            if h[0] == "item":
                self.item_menu.emit(h[1], pos)
            return
        if e.button() != Qt.MouseButton.LeftButton:
            return
        if h[0] == "item":
            self.item_clicked.emit(h[1])
        else:
            self.gap_clicked.emit(h[1][0], h[1][1], pos)

    # ------------------------------------------------------------ sürükle-bırak
    def _drop_data(self, e):
        from .components import DRAG_MIME
        md = e.mimeData()
        if not md.hasFormat(DRAG_MIME):
            return None
        coll, _, iid = bytes(md.data(DRAG_MIME)).decode("utf-8").partition(":")
        return (coll, iid) if coll == "tasks" and iid else None

    def _drop_min(self, y):
        m = int(round(self._m(y) / 15.0)) * 15
        return max(self.h0 * 60, min(self.h1 * 60 - 15, m))

    def dragEnterEvent(self, e):
        if self._drop_data(e):
            e.acceptProposedAction()

    def dragMoveEvent(self, e):
        if self._drop_data(e):
            self._drop_m = self._drop_min(e.position().y())
            self._edge_scroll(e.position().toPoint())
            self.update()
            e.acceptProposedAction()

    # ------------------------------------------------------------ kaydırma (kart içindeki QScrollArea)
    def _area(self):
        from PyQt6.QtWidgets import QScrollArea
        w = self.parentWidget()
        while w is not None and not isinstance(w, QScrollArea):
            w = w.parentWidget()
        return w

    def scroll_to(self, m):
        """m. dakika görünür alanın tepesinde olsun."""
        sa = self._area()
        if sa is not None:
            sa.verticalScrollBar().setValue(int(self._y(max(self.h0 * 60, m)) - self.TOP))

    def _edge_scroll(self, pos):
        """Sürüklerken görünür alanın üst / alt kenarına gelince çizelge kayar (gece saatine de bırakılabilsin)."""
        sa = self._area()
        if sa is None:
            return
        y = self.mapTo(sa.viewport(), pos).y()
        sb = sa.verticalScrollBar()
        if y < 32:
            sb.setValue(sb.value() - 16)
        elif y > sa.viewport().height() - 32:
            sb.setValue(sb.value() + 16)

    def dragLeaveEvent(self, e):
        self._drop_m = None
        self.update()

    def dropEvent(self, e):
        d = self._drop_data(e)
        m = self._drop_min(e.position().y())
        self._drop_m = None
        self.update()
        if d:
            e.acceptProposedAction()
            self.dropped.emit(d[0], d[1], m)


def now_minutes():
    n = datetime.now()
    return n.hour * 60 + n.minute
