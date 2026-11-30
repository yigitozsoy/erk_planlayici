"""Bugün sayfasının halkaları: SegmentRing (beslenme makroları / bütçe grupları, dolulukla dolan renkli parçalar) ve
WeekCycle (haftanın 7 günü halka parçası, işaretli günler dolar, tıkla = o günü işaretle). İkisi de değer değişince
kısa bir animasyonla ilerler (QVariantAnimation, OutCubic); aynı değerle yenilemede yeniden oynamaz."""
import math

from PyQt6.QtCore import Qt, pyqtSignal, QRectF, QPointF, QVariantAnimation, QEasingCurve
from PyQt6.QtGui import QPainter, QPen, QFont, QColor, QConicalGradient, QBrush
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


class WeekCycle(QWidget):
    """Haftanın 7 günü bir yörünge: Pazartesi tepede, saat yönünde 7 parça, dışta gün harfleri.
    values[i] = 0 / 0.5 / 1: dolu gün parlayan yeşil (degrade + hale), yarım gün kesikli. İçte ince halka = haftalık
    hedefe ilerleme (dolunca yeşil + tik). Açılışta bir "kuyruklu yıldız" tepeden bugüne döner, geçtiği günler yanar.
    Tıklanan gün kısa bir nabızla kalınlaşıp oturur. Parçaya tıkla → day_clicked(i)."""
    day_clicked = pyqtSignal(int)

    GAP = 10.0     # parçalar arası derece

    def __init__(self, letters, size=118, thick=11, color="#4f9d74", parent=None, names=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.letters = list(letters)[:7]
        self.names = list(names or letters)[:7]
        self.thick = thick
        self.color = color
        self.values = [0.0] * 7
        self.today = -1
        self.goal = 0
        self.text, self.sub = "", ""
        self._tip = ""
        self._key = None
        self._k = 1.0            # açılış: kuyruklu yıldızın yolu (0 → bugün)
        self._pulse = (-1, 1.0)  # tıklanan parça
        self._hover = -1
        self._a = _anim(self, 1300, self._step)
        self._b = _anim(self, 520, self._pstep)
        self._b.setEasingCurve(QEasingCurve.Type.Linear)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        theme.bind(self, lambda w: w.update())

    def _step(self, v):
        self._k = float(v)
        self.update()

    def _pstep(self, v):
        self._pulse = (self._pulse[0], float(v))
        self.update()

    def set(self, values, today, text, sub="", goal=0):
        key = (tuple(values), today, text, sub, goal)
        old = list(self.values)
        self.values, self.today, self.text, self.sub = [float(x or 0) for x in values][:7], today, text, sub
        self.goal = goal or 0
        if key != self._key:
            first = self._key is None
            self._key = key
            changed = [i for i in range(7) if old[i] != self.values[i]]
            if not first and len(changed) == 1:          # tek gün değişti (tıklama): yalnızca o parça nabız atar
                self._pulse = (changed[0], 0.0)
                self._b.stop()
                self._b.start()
            elif self.isVisible():
                self.replay()
        self.update()

    def replay(self):
        self._a.stop()
        self._k = 0.0
        self._a.start()

    def set_tip(self, text):
        self._tip = text
        if self._hover < 0:
            self.setToolTip(text)

    def _geom(self):
        m = 17                     # dışta harflere yer
        return QRectF(m, m, self.width() - 2 * m, self.height() - 2 * m), self.thick

    def _index_at(self, pt):
        c = QPointF(self.width() / 2, self.height() / 2)
        dx, dy = pt.x() - c.x(), pt.y() - c.y()
        rr = math.hypot(dx, dy)
        r, w = self._geom()
        if not (r.width() / 2 - w - 6 <= rr <= self.width() / 2):
            return -1
        ang = (math.degrees(math.atan2(dx, -dy)) + 360) % 360     # tepeden saat yönünde
        return int(ang // (360 / 7)) % 7

    def mouseMoveEvent(self, e):
        i = self._index_at(e.position())
        if i != self._hover:
            self._hover = i
            if i >= 0:
                v = self.values[i]
                self.setToolTip(f"{self.names[i]}  " + ("✓" if v >= 1 else "½" if v > 0 else "·"))
            else:
                self.setToolTip(self._tip)
            self.update()

    def leaveEvent(self, e):
        self._hover = -1
        self.setToolTip(self._tip)
        self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            i = self._index_at(e.position())
            if i >= 0:
                self.day_clicked.emit(i)

    def paintEvent(self, e):
        from ..theme import is_dark
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r, w = self._geom()
        cx, cy = self.width() / 2, self.height() / 2
        step = 360 / 7
        base = QColor(self.color)
        bright = QColor(base).lighter(135)
        dark = is_dark()
        target = (self.today + 0.5) * step if self.today >= 0 else 360.0
        comet = target * self._k
        grad = QConicalGradient(QPointF(cx, cy), 90)
        grad.setColorAt(0.0, bright)
        grad.setColorAt(0.5, base)
        grad.setColorAt(1.0, bright)
        for i in range(7):
            a0 = 90 - i * step - self.GAP / 2           # Qt: 0° = saat 3, artı = saat yönünün tersi
            seg = step - self.GAP
            track = QColor(qcolor("track"))
            if i == self._hover:
                track = QColor(qcolor("text3"))
                track.setAlphaF(0.5)
            elif self.today >= 0 and i > self.today:
                track.setAlphaF(0.55)                    # gelecek günler daha soluk
            p.setPen(QPen(track, w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
            p.drawArc(r, int(a0 * 16), int(-seg * 16))
            v = self.values[i]
            k = 1.0 if self._k >= 1 else max(0.0, min(1.0, (comet - i * step - self.GAP / 2) / seg))
            ww = w
            if self._pulse[0] == i and self._pulse[1] < 1:
                k = min(1.0, self._pulse[1] * 1.8)
                ww = w * (1 + 0.45 * math.sin(math.pi * self._pulse[1]))
            if v > 0 and k > 0:
                if v >= 1:
                    halo = QColor(base)
                    halo.setAlphaF(0.22 if dark else 0.15)
                    p.setPen(QPen(halo, ww + 7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
                    p.drawArc(r, int(a0 * 16), int(-seg * k * 16))
                    pen = QPen(QBrush(grad), ww, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap)
                else:
                    pen = QPen(base, ww, Qt.PenStyle.CustomDashLine, Qt.PenCapStyle.FlatCap)
                    pen.setDashPattern([0.35, 0.25])
                p.setPen(pen)
                p.drawArc(r, int(a0 * 16), int(-seg * k * 16))
            # gün harfi: yapılan gün yeşil kalın, bugün beyaz kalın
            mid = math.radians(i * step + step / 2)
            rad = self.width() / 2 - 7
            lx, ly = cx + rad * math.sin(mid), cy - rad * math.cos(mid)
            f = QFont(self.font())
            f.setPointSizeF(7.5)
            f.setWeight(QFont.Weight.Bold if (i == self.today or v >= 1) else QFont.Weight.Normal)
            p.setFont(f)
            p.setPen(bright if v >= 1 else qcolor("text") if i == self.today else qcolor("text3"))
            p.drawText(QRectF(lx - 8, ly - 7, 16, 14), Qt.AlignmentFlag.AlignCenter,
                       self.letters[i] if i < len(self.letters) else "")
        # kuyruklu yıldız (yalnızca açılışta): parlak baş + sönen kuyruk
        rr = r.width() / 2
        if self._k < 1:
            p.setPen(Qt.PenStyle.NoPen)
            for j in range(10):
                ang = comet - j * 4.0
                if ang < 0:
                    break
                c = QColor(qcolor("text"))
                c.setAlphaF(max(0.0, 0.95 - j * 0.1))
                p.setBrush(c)
                d = 3.4 if j == 0 else max(0.8, 2.8 - j * 0.22)
                a = math.radians(ang)
                p.drawEllipse(QPointF(cx + rr * math.sin(a), cy - rr * math.cos(a)), d, d)
        # iç halka: haftalık hedefe ilerleme
        n = sum(1.0 if v >= 1 else v for v in self.values)
        done = bool(self.goal) and n >= self.goal
        if self.goal:
            ir = r.adjusted(w / 2 + 6, w / 2 + 6, -w / 2 - 6, -w / 2 - 6)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(qcolor("track"), 2.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawArc(ir, 0, 360 * 16)
            frac = min(1.0, n / self.goal) * min(1.0, self._k * 1.3)
            if frac > 0:
                p.setPen(QPen(bright if done else qcolor("text2"), 2.5, Qt.PenStyle.SolidLine,
                              Qt.PenCapStyle.RoundCap))
                p.drawArc(ir, 90 * 16, int(-frac * 360 * 16))
        _center_text(p, self.width(), self.height(), self.text, self.sub, big_div=7.4)
        if done and self._k >= 1:      # hedef tamam: sayının üstünde küçük tik
            p.setPen(QPen(bright, 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            y = cy - self.height() * 0.24
            p.drawLine(QPointF(cx - 4, y), QPointF(cx - 1, y + 3))
            p.drawLine(QPointF(cx - 1, y + 3), QPointF(cx + 5, y - 3))
