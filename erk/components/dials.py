"""Bugün sayfasının göstergeleri: SegmentRing (beslenme makroları / bütçe grupları, dolulukla dolan renkli parçalar),
Barbell (haftanın PLANLI antrenmanları bir halterin plakaları) ve MacroBars (makro çubukları). Değer değişince kısa
bir animasyonla ilerler (QVariantAnimation, OutCubic); aynı değerle yenilemede yeniden oynamaz."""

from PyQt6.QtCore import Qt, pyqtSignal, QRectF, QPointF, QVariantAnimation, QEasingCurve
from PyQt6.QtGui import QPainter, QPen, QFont, QColor
from PyQt6.QtWidgets import QWidget

from ..theme import theme, qcolor

# makro renkleri (mor yok): protein kırmızı, karbonhidrat yeşil, yağ sarı
MACRO_COLORS = {"protein": "#ef5350", "carbs": "#4caf72", "fat": "#f2c14e"}
# bütçe grupları için sıralı renkler
SERIES = ("#4f86e0", "#e8873a", "#4caf72", "#f2c14e", "#1fc7b6", "#ef5350", "#ff4fa3", "#9aa0a6", "#8d6e63")


def _anim(owner, ms, cb):
    a = QVariantAnimation(owner)
    a.setDuration(ms)
    a.setStartValue(0.0)
    a.setEndValue(1.0)
    a.setEasingCurve(QEasingCurve.Type.OutCubic)
    a.valueChanged.connect(cb)
    return a


def _center_text(p, w, h, text, sub, big_div=6.2):
    f = QFont(p.font())
    big = max(10.0, min(24.0, w / big_div))
    f.setPointSizeF(big)
    f.setWeight(QFont.Weight.DemiBold)
    p.setFont(f)
    p.setPen(qcolor("text"))
    hh = big * 1.6
    p.drawText(QRectF(0, h / 2 - hh * (0.66 if sub else 0.5), w, hh), Qt.AlignmentFlag.AlignCenter, text)
    if sub:
        f.setPointSizeF(max(7.0, big * 0.48))
        f.setWeight(QFont.Weight.Normal)
        p.setFont(f)
        p.setPen(qcolor("text2"))
        p.drawText(QRectF(0, h / 2 + hh * 0.30, w, hh * 0.7), Qt.AlignmentFlag.AlignCenter, sub)


class SegmentRing(QWidget):
    """Tek halka, renkli parçalar art arda dizilir: parts = [(oran, renk)], oranlar toplamı = doluluk (1 = tam tur).
    Tam turu aşarsa halka dolu kalır, aşan kısım dışta ince bir çizgiyle gösterilir. Tıkla → clicked."""
    clicked = pyqtSignal()

    def __init__(self, size=118, thick=11, pad=3, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.thick = thick
        self.pad = pad
        self.parts, self.text, self.sub = [], "", ""
        self.text_div = 6.2
        self._key = None
        self._k = 1.0
        self._a = _anim(self, 900, self._step)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        theme.bind(self, lambda w: w.update())

    def _step(self, v):
        self._k = float(v)
        self.update()

    def set(self, parts, text, sub=""):
        key = (tuple((round(f, 4), c) for f, c in parts), text, sub)
        self.parts, self.text, self.sub = list(parts), text, sub
        if key != self._key:
            self._key = key
            self._a.stop()
            self._k = 0.0
            if self.isVisible():
                self._a.start()
            else:
                self._k = 1.0
        self.update()

    def replay(self):
        self._a.stop()
        self._k = 0.0
        self._a.start()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.replay()
            self.clicked.emit()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = self.thick
        m = w / 2 + self.pad
        r = QRectF(m, m, self.width() - 2 * m, self.height() - 2 * m)
        p.setPen(QPen(qcolor("track"), w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
        p.drawArc(r, 0, 360 * 16)
        total = sum(max(0.0, f) for f, _c in self.parts)
        shown = min(1.0, total) * self._k          # animasyonla ilerleyen doluluk
        scale = (1.0 / total) if total > 1 else 1.0
        pos = 0.0
        for f, col in self.parts:
            f = max(0.0, f) * scale
            seg = min(f, shown - pos)
            if seg <= 0:
                break
            p.setPen(QPen(QColor(col), w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
            p.drawArc(r, int((90 - pos * 360) * 16), -int(seg * 360 * 16))
            pos += seg
        if total > 1 and self._k >= 1:            # hedef aşıldı: dışta ince kırmızı çizgi
            over = min(1.0, total - 1)
            ro = r.adjusted(-w / 2 - 1.5, -w / 2 - 1.5, w / 2 + 1.5, w / 2 + 1.5)
            p.setPen(QPen(qcolor("bad"), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawArc(ro, 90 * 16, -int(over * 360 * 16))
        _center_text(p, self.width(), self.height(), self.text, self.sub, self.text_div)


class Barbell(QWidget):
    """Haftanın planlı antrenmanları bir halter: her seans bir plaka çifti, haftanın sırasıyla içten dışa (ilk seans
    en içte ve en büyük). sessions = [{label, tip, value 0/0.5/1, state}] — state: done / half / next / missed / future.
    Yapılan plaka dolu yeşil (yarım = alt yarısı dolu), sıradaki beyaz kesikli çerçeve, kaçırılan soluk kırmızı
    çerçeve, ileridekiler soluk kesikli. extra > 0: plan dışı antrenman en uçta ince yarı saydam plaka.
    Ortada büyük "2/3" (barın üstünde), altında sub / sub2 (ör. bu hafta kaldırılan toplam ağırlık).
    Yeni dolan plakalar kolun ucundan kayarak yerine takılır. Plakaya tıkla → session_clicked(i); boş yere → clicked."""
    session_clicked = pyqtSignal(int)
    clicked = pyqtSignal()

    H = 150          # yükseklik
    GAP = 104        # iki yaka arasındaki boşluk (ortadaki yazı)
    HMAX, HMIN = 100, 46

    def __init__(self, color="#45b36b", parent=None):
        super().__init__(parent)
        self.setFixedHeight(self.H)
        self.setMinimumWidth(260)
        self.color = color
        self.sessions = []
        self.text, self.sub, self.sub2, self.extra = "", "", "", 0
        self._tip = ""
        self._key = None
        self._prev = None        # önceki değerler (yeni dolan plakayı bulmak için)
        self._fresh = set()      # kayarak takılacak plakalar
        self._k = 1.0
        self._hover = -1
        self._a = _anim(self, 650, self._step)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        theme.bind(self, lambda w: w.update())

    # -------------------------------------------------- veri
    @property
    def values(self):
        return [float(s.get("value") or 0) for s in self.sessions]

    def set(self, sessions, text, sub="", sub2="", extra=0):
        self.sessions = list(sessions)
        self.text, self.sub, self.sub2, self.extra = text, sub, sub2, extra
        vals = self.values
        key = (tuple(vals), tuple(s.get("state") for s in self.sessions), text, extra)
        if key != self._key:
            self._key = key
            prev = self._prev
            self._fresh = {i for i, v in enumerate(vals)
                           if v > 0 and (prev is None or i >= len(prev) or prev[i] < v)}
            self._prev = vals
            self._a.stop()
            if self._fresh and self.isVisible():
                self._k = 0.0
                self._a.start()
            else:
                self._k = 1.0
        self.update()

    def set_tip(self, text):
        self._tip = text
        self.setToolTip(text)

    def showEvent(self, e):
        super().showEvent(e)
        if self._fresh and self._k < 1.0 and self._a.state() != QVariantAnimation.State.Running:
            self._a.start()

    def _step(self, v):
        self._k = float(v)
        self.update()

    # -------------------------------------------------- geometri
    def _plates(self):
        """[(i, QRectF sol, QRectF sağ)] + ek plaka (sol, sağ) ya da None."""
        n = len(self.sessions)
        cx, cy = self.width() / 2, 78.0
        g = self.GAP / 2 + 8          # yakanın dış yüzü
        w = 18.0 if n <= 3 else max(9.0, 18.0 - (n - 3) * 2.2)
        step = min(16.0, (self.HMAX - self.HMIN) / max(1, n - 1)) if n > 1 else 0.0
        out, x = [], g + 2
        for i in range(n):
            h = self.HMAX - i * step
            out.append((i, QRectF(cx - x - w, cy - h / 2, w, h), QRectF(cx + x, cy - h / 2, w, h)))
            x += w + 3
        ext = None
        if self.extra:
            ext = (QRectF(cx - x - 8, cy - 20, 8, 40), QRectF(cx + x, cy - 20, 8, 40))
            x += 11
        return out, ext, x

    def _index_at(self, pt):
        plates, _e, _x = self._plates()
        for i, a, b in plates:
            if a.adjusted(-2, -2, 2, 2).contains(pt) or b.adjusted(-2, -2, 2, 2).contains(pt):
                return i
        return -1

    # -------------------------------------------------- fare
    def mouseMoveEvent(self, e):
        i = self._index_at(e.position())
        if i != self._hover:
            self._hover = i
            self.setToolTip(self.sessions[i].get("tip", "") if i >= 0 else self._tip)
            self.update()

    def leaveEvent(self, e):
        self._hover = -1
        self.update()

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton:
            return
        i = self._index_at(e.position())
        if i >= 0:
            self.session_clicked.emit(i)
        elif self.rect().contains(e.position().toPoint()):
            self.clicked.emit()

    # -------------------------------------------------- çizim
    def _plate(self, p, r, s, hov, slide):
        st = s.get("state")
        v = float(s.get("value") or 0)
        col = QColor(self.color)
        if hov:
            col = col.lighter(118)
        if slide:
            r = r.translated(slide, 0)
        p.setPen(Qt.PenStyle.NoPen)
        if v >= 1:
            p.setBrush(col)
            p.drawRoundedRect(r, 3, 3)
        elif v > 0:                              # yarım: alt yarısı dolu
            p.setBrush(col)
            p.save()
            p.setClipRect(QRectF(r.left() - 1, r.center().y(), r.width() + 2, r.height()))
            p.drawRoundedRect(r, 3, 3)
            p.restore()
            pen = QPen(col, 1.5)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r.adjusted(0.75, 0.75, -0.75, -0.75), 3, 3)
        else:
            if st == "next":
                pen = QPen(qcolor("text"), 1.5, Qt.PenStyle.DashLine)
            elif st == "missed":
                c = qcolor("bad")
                c.setAlpha(150)
                pen = QPen(c, 1.5)
            else:
                pen = QPen(qcolor("text3"), 1.2, Qt.PenStyle.DashLine)
            if hov:
                pen.setColor(qcolor("text"))
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r.adjusted(0.75, 0.75, -0.75, -0.75), 3, 3)
            return
        hub = QColor(0, 0, 0, 56)                # ortadaki delik çizgisi
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(hub)
        p.drawRect(QRectF(r.center().x() - 1, r.top(), 2, r.height()))

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        W = self.width()
        cx, cy = W / 2, 78.0
        plates, ext, reach = self._plates()
        steel, sleeve, collar = qcolor("surface_hover"), qcolor("text3"), qcolor("text2")
        g = self.GAP / 2
        sl = max(reach + 16, g + 60)              # kolun dış ucu (merkezden)
        sl = min(sl, W / 2 - 4)
        p.setPen(Qt.PenStyle.NoPen)
        # bar (ortası ince, tırtıllı) + kollar + yakalar
        p.setBrush(steel)
        p.drawRoundedRect(QRectF(cx - g, cy - 3, 2 * g, 6), 2, 2)
        k = QColor(steel).darker(130)
        p.setBrush(k)
        for dx in (-34, -28, 27, 33):
            p.drawRect(QRectF(cx + dx, cy - 3, 1, 6))
        c = QColor(sleeve)
        c.setAlpha(150)
        p.setBrush(c)
        p.drawRoundedRect(QRectF(cx - sl, cy - 6, sl - g, 12), 2, 2)
        p.drawRoundedRect(QRectF(cx + g, cy - 6, sl - g, 12), 2, 2)
        p.setBrush(collar)
        p.drawRoundedRect(QRectF(cx - g - 6, cy - 14, 6, 28), 1.5, 1.5)
        p.drawRoundedRect(QRectF(cx + g, cy - 14, 6, 28), 1.5, 1.5)
        # plakalar (yeni dolanlar dıştan kayarak gelir)
        for i, a, b in plates:
            s = self.sessions[i]
            slide = (1.0 - self._k) * 46 if i in self._fresh else 0.0
            self._plate(p, a, s, i == self._hover, -slide)
            self._plate(p, b, s, i == self._hover, slide)
        if ext:
            col = QColor(self.color)
            col.setAlpha(115)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(col)
            for r in ext:
                p.drawRoundedRect(r, 2, 2)
        # yazılar
        f = QFont(p.font())
        f.setPixelSize(28)
        f.setWeight(QFont.Weight.DemiBold)
        p.setFont(f)
        p.setPen(qcolor("text"))
        p.drawText(QRectF(cx - g, 22, 2 * g, 44), Qt.AlignmentFlag.AlignCenter, self.text)
        f.setPixelSize(11)
        f.setWeight(QFont.Weight.Normal)
        p.setFont(f)
        if self.sub:
            p.setPen(qcolor("text2"))
            p.drawText(QRectF(cx - g - 30, 92, 2 * g + 60, 16), Qt.AlignmentFlag.AlignCenter, self.sub)
        if self.sub2:
            p.setPen(qcolor("text3"))
            p.drawText(QRectF(cx - g - 30, 108, 2 * g + 60, 16), Qt.AlignmentFlag.AlignCenter, self.sub2)
        p.end()


class MacroBars(QWidget):
    """Makro satırları: ad · "142 / 160 g" ve altında ince renkli çubuk. rows = [(ad, değer, hedef, renk)]."""

    ROW = 34

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows = []
        theme.bind(self, lambda w: w.update())

    def set(self, rows):
        self.rows = list(rows)
        self.setFixedHeight(self.ROW * len(self.rows))
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        f = QFont(p.font())
        f.setPixelSize(12)
        p.setFont(f)
        W = self.width()
        for k, (name, v, goal, col) in enumerate(self.rows):
            y = k * self.ROW
            p.setPen(qcolor("text"))
            p.drawText(QRectF(0, y, W, 18), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, name)
            p.setPen(qcolor("text2"))
            txt = f"{int(round(v))} / {int(round(goal))} g" if goal else f"{int(round(v))} g"
            p.drawText(QRectF(0, y, W, 18), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, txt)
            r = QRectF(0, y + 22, W, 4)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(qcolor("track"))
            p.drawRoundedRect(r, 2, 2)
            frac = min(1.0, v / goal) if goal else 0.0
            if frac > 0:
                p.setBrush(QColor(col))
                p.drawRoundedRect(QRectF(0, y + 22, max(4.0, W * frac), 4), 2, 2)
            if goal and v > goal * 1.05:           # hedef aşıldı: sağ uçta kırmızı nokta
                p.setBrush(qcolor("bad"))
                p.drawEllipse(QPointF(W - 2, y + 24), 2.5, 2.5)
        p.end()


