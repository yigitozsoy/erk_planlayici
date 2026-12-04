"""Bugün sayfasının göstergeleri: SegmentRing (beslenme makroları / bütçe grupları, dolulukla dolan renkli parçalar),
Barbell (haftanın PLANLI antrenmanları bir halterin plakaları) ve MacroBars (makro çubukları). Değer değişince kısa
bir animasyonla ilerler (QVariantAnimation, OutCubic); aynı değerle yenilemede yeniden oynamaz."""

import math

from PyQt6.QtCore import Qt, pyqtSignal, QRectF, QPointF, QVariantAnimation, QEasingCurve
from PyQt6.QtGui import (QPainter, QPen, QFont, QColor, QLinearGradient, QRadialGradient, QPolygonF,
                         QPainterPath, QTransform)
from PyQt6.QtWidgets import QWidget

from ..theme import theme, qcolor, is_dark

# makro renkleri (mor yok): protein kırmızı, karbonhidrat yeşil, yağ sarı
MACRO_COLORS = {"protein": "#ef5350", "carbs": "#4caf72", "fat": "#f2c14e"}
# bütçe grupları için sıralı renkler
SERIES = ("#4f86e0", "#e8873a", "#4caf72", "#f2c14e", "#1fc7b6", "#ef5350", "#ff4fa3", "#9aa0a6", "#8d6e63")


def _mix(a, b, k):
    """a'dan b'ye k oranında karışım (opak)."""
    a, b = QColor(a), QColor(b)
    return QColor(int(a.red() + (b.red() - a.red()) * k), int(a.green() + (b.green() - a.green()) * k),
                  int(a.blue() + (b.blue() - a.blue()) * k))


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
    İzometrik çizilir (bar sol alttan sağ üste; plakalar kalınlığı olan disk). Sol üstte büyük "2/3", altında sub.
    Yeni dolan plakalar kolun ucundan kayarak yerine takılır. Plakaya tıkla → session_clicked(i); boş yere → clicked."""
    session_clicked = pyqtSignal(int)
    clicked = pyqtSignal()

    H = 160          # yükseklik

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

    # -------------------------------------------------- geometri (izometrik)
    # Bar sol alttan sağ üste uzanır (D yönü = uzak). Plaka = kalınlığı olan disk: yüzleri, küçük ekseni D boyunca
    # olan elips (oran K). Model koordinatında merkez (0, 0); _xf() widget'a sığdırır (ölçek + öteleme).
    ANG = 24.0
    K = 0.46
    R_MAX, R_MIN = 42.0, 24.0
    G = 44.0                                     # merkezden yakaya (tutma yeri yarısı)

    @property
    def _dn(self):
        a = math.radians(self.ANG)
        return QPointF(math.cos(a), -math.sin(a)), QPointF(math.sin(a), math.cos(a))

    def _layout(self):
        """Eksen boyunca yerleşim: [(i, s, yarı kalınlık, R)], ek plaka (s, yk, R) ya da None, kol ucu."""
        n = len(self.sessions)
        t = 13.0 if n <= 3 else max(7.0, 13.0 - (n - 3) * 1.6)
        step = min(7.0, (self.R_MAX - self.R_MIN) / max(1, n - 1)) if n > 1 else 0.0
        s = self.G + 7.0
        out = []
        for i in range(n):
            out.append((i, s + t / 2, t / 2, self.R_MAX - i * step))
            s += t + 3
        ext = None
        if self.extra:
            ext = (s + 3, 3.0, 20.0)
            s += 9
        return out, ext, s + 16

    def _ell_box(self, c, r):
        """Yüz elipsinin (yarı eksenler: D boyunca K·r, N boyunca r) sınır kutusu."""
        d, n = self._dn
        ex = math.hypot(self.K * r * d.x(), r * n.x())
        ey = math.hypot(self.K * r * d.y(), r * n.y())
        return QRectF(c.x() - ex, c.y() - ey, 2 * ex, 2 * ey)

    def _xf(self):
        """Model → widget dönüşümü (bar + plakalar sığsın; sol üst köşe yazıya kalır)."""
        d, _n = self._dn
        plates, ext, tip = self._layout()
        box = QRectF()
        for sg in (-1, 1):
            box = box.united(self._ell_box(d * (sg * tip), 7))
            for _i, s, ht, r in plates:
                box = box.united(self._ell_box(d * (sg * s), r))
        box = box.united(QRectF(-1, self.R_MAX + 4, 2, 10))          # gölge payı
        W, H = self.width(), self.height()
        k = min(1.0, (W - 24) / max(1.0, box.width()), (H - 10) / max(1.0, box.height()))
        tr = QTransform()
        tr.translate(W / 2 + 10 - box.center().x() * k, H / 2 + 2 - box.center().y() * k)
        tr.scale(k, k)
        return tr

    def _plates(self):
        """[(i, yakın plaka kutusu, uzak plaka kutusu)] (widget koordinatı), ek plaka kutuları ya da None, kol ucu."""
        d, _n = self._dn
        tr = self._xf()
        plates, ext, tip = self._layout()
        out = [(i, tr.mapRect(self._ell_box(d * -s, r).adjusted(-3, -3, 3, 3)),
                tr.mapRect(self._ell_box(d * s, r).adjusted(-3, -3, 3, 3))) for i, s, ht, r in plates]
        e = None
        if ext:
            e = (tr.mapRect(self._ell_box(d * -ext[0], ext[2])), tr.mapRect(self._ell_box(d * ext[0], ext[2])))
        return out, e, tip

    def _disc_path(self, s, ht, r):
        """Diskin model koordinatındaki şekli: arka yüz + yan bant + ön yüz."""
        d, n = self._dn
        path = QPainterPath()
        for c in (d * (s + ht), d * (s - ht)):
            e = QPainterPath()
            e.addEllipse(QPointF(0, 0), self.K * r, r)
            tr = QTransform()
            tr.translate(c.x(), c.y())
            tr.rotate(-self.ANG)
            path = path.united(tr.map(e))
        back, front = d * (s + ht), d * (s - ht)
        band = QPainterPath()
        band.addPolygon(QPolygonF([back - n * r, front - n * r, front + n * r, back + n * r]))
        return path.united(band)

    def _shapes(self):
        """[(s, i, yol)] en öndekinden (s küçük) arkaya; i = -1 ek plaka. Widget koordinatında."""
        tr = self._xf()
        plates, ext, _tip = self._layout()
        out = []
        for i, s, ht, r in plates:
            for sg in (1, -1):
                out.append((sg * s, i, tr.map(self._disc_path(sg * s, ht, r))))
        if ext:
            for sg in (1, -1):
                out.append((sg * ext[0], -1, tr.map(self._disc_path(sg * ext[0], ext[1], ext[2]))))
        out.sort(key=lambda x: x[0])
        return out

    def _index_at(self, pt):
        """Görünen (en üstte çizilen) plaka: yakından uzağa ilk kapsayan."""
        for _s, i, path in self._shapes():
            if path.contains(QPointF(pt)):
                return i
        return -1

    def _hit_point(self, i):
        """Plaka i'nin kesin görünen bir noktası (yakın taraftaki ön yüzün alt kenarı)."""
        d, n = self._dn
        plates, _e, _t = self._layout()
        _i, s, ht, r = plates[i]
        return self._xf().map(d * (-s - ht) + n * (r - 2))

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

    # -------------------------------------------------- çizim (izometrik)
    @staticmethod
    def _metal(dark):
        return QColor("#8d9299") if dark else QColor("#9aa0a7")

    def _ellipse(self, p, c, r):
        d, _n = self._dn
        p.save()
        p.translate(c)
        p.rotate(-self.ANG)
        p.drawEllipse(QPointF(0, 0), self.K * r, r)
        p.restore()

    def _shade(self, c, r, base, hi=145, lo=170):
        """N boyunca (üstten alta) silindir degradesi."""
        _d, n = self._dn
        g = QLinearGradient(c - n * r, c + n * r)
        g.setColorAt(0.0, base.darker(115))
        g.setColorAt(0.25, base.lighter(hi))
        g.setColorAt(0.6, base)
        g.setColorAt(1.0, base.darker(lo))
        return g

    def _tube(self, p, s1, s2, r, base):
        """s1'den s2'ye silindir gövdesi (uçları elemanların altında kalır)."""
        d, n = self._dn
        a, b = d * s1, d * s2
        poly = QPolygonF([a - n * r, b - n * r, b + n * r, a + n * r])
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self._shade((a + b) / 2, r, base))
        p.drawPolygon(poly)

    def _disc(self, p, s, ht, r, face, side, pen=None, ghost=False):
        """Kalınlığı olan disk: arka yüz + yan bant + ön (yakın) yüz. face / side: QColor ya da fırça."""
        d, n = self._dn
        back, front = d * (s + ht), d * (s - ht)
        p.setPen(Qt.PenStyle.NoPen if pen is None else pen)
        p.setBrush(side)
        self._ellipse(p, back, r)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPolygon(QPolygonF([back - n * r, front - n * r, front + n * r, back + n * r]))
        if pen is not None:
            p.setPen(pen)
            p.drawLine(back - n * r, front - n * r)
            p.drawLine(back + n * r, front + n * r)
        p.setBrush(face)
        p.setPen(Qt.PenStyle.NoPen if pen is None else pen)
        self._ellipse(p, front, r)
        return front

    def _plate(self, p, s, ht, r, sess, hov, dark):
        st = sess.get("state")
        v = float(sess.get("value") or 0)
        col = QColor(self.color)
        if hov:
            col = col.lighter(116)
        d, n = self._dn
        metal = self._metal(dark)
        if v > 0:
            side = self._shade(d * s, r, col.darker(135), hi=120, lo=160)
            front = d * (s - ht)
            fg = QRadialGradient(front - n * (r * 0.35), r * 1.3)
            fg.setColorAt(0.0, col.lighter(125))
            fg.setColorAt(1.0, col.darker(118))
            if v >= 1:
                self._disc(p, s, ht, r, fg, side)
            else:                                   # yarım: alt yarısı dolu, üstü soluk
                card = qcolor("card")
                gp = QPen(_mix(card, col, 0.7), 1.1)
                self._disc(p, s, ht, r, _mix(card, col, 0.2), _mix(card, col, 0.14), gp)
                p.save()
                clip = QPainterPath()
                clip.addPolygon(QPolygonF([front - d * 40, front + d * 40, front + d * 40 + n * (r + 2),
                                           front - d * 40 + n * (r + 2)]))
                p.setClipPath(clip)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(fg)
                self._ellipse(p, front, r)            # yalnızca ön yüzün alt yarısı dolar
                p.restore()
            # bumper kenarı: ön yüzde iç halka + parlak üst kenar
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(QColor(0, 0, 0, 60), 1))
            self._ellipse(p, front, r * 0.8)
            p.setPen(QPen(QColor(255, 255, 255, 50), 1))
            self._ellipse(p, front, r * 0.97)
            hub_a = 255
        else:
            if st == "next":
                c, style, k = qcolor("text"), Qt.PenStyle.DashLine, 0.07
            elif st == "missed":
                c, style, k = qcolor("bad"), Qt.PenStyle.SolidLine, 0.14
            else:
                c, style, k = qcolor("text3"), Qt.PenStyle.DashLine, 0.05
            card = qcolor("card")
            pc = QColor(qcolor("text") if hov else _mix(card, c, 0.75 if st == "missed" else 1.0))
            face = _mix(card, c, k)
            self._disc(p, s, ht, r, face, _mix(card, c, k * 0.6), QPen(pc, 1.2, style))
            hub_a = 90
        hm = QColor(metal)
        hm.setAlpha(hub_a)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(hm)
        self._ellipse(p, d * (s - ht - 0.5), 8)
        hm2 = QColor(0, 0, 0, int(hub_a * 0.45))
        p.setBrush(hm2)
        self._ellipse(p, d * (s - ht - 0.5), 5.2)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        dark = is_dark()
        d, n = self._dn
        plates, ext, tip = self._layout()
        metal = self._metal(dark)
        sleeve_r, shaft_r = 5.4, 2.6
        p.save()
        p.setTransform(self._xf())
        # zemine düşen gölge (bar boyunca uzun, yumuşak)
        p.save()
        p.translate(QPointF(0, self.R_MAX + 8))
        p.rotate(-self.ANG)
        sh = QRadialGradient(QPointF(0, 0), 1.0)
        sh.setColorAt(0.0, QColor(0, 0, 0, 110 if dark else 50))
        sh.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.scale(tip * 1.05, 9)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(sh)
        p.drawEllipse(QPointF(0, 0), 1.0, 1.0)
        p.restore()
        # elemanlar uzaktan yakına (s büyükten küçüğe); aralarında bar parçası
        fresh_off = {i: (1.0 - self._k) * 40 for i in self._fresh}
        items = []                                    # (s, yarı kalınlık, çizim)
        for i, s, ht, r in plates:
            off = fresh_off.get(i, 0.0)
            sess, hov = self.sessions[i], i == self._hover
            items.append((s + off, ht, lambda s=s + off, ht=ht, r=r, sess=sess, hov=hov:
                          self._plate(p, s, ht, r, sess, hov, dark)))
            items.append((-s - off, ht, lambda s=-s - off, ht=ht, r=r, sess=sess, hov=hov:
                          self._plate(p, s, ht, r, sess, hov, dark)))
        if ext:
            ec = _mix(qcolor("card"), self.color, 0.6)
            for sg in (1, -1):
                items.append((sg * ext[0], ext[1], lambda s=sg * ext[0]: self._disc(
                    p, s, ext[1], ext[2], ec, ec.darker(130))))
        collar = QColor(metal).darker(112)
        for sg in (1, -1):
            items.append((sg * (self.G + 3.5), 3.5, lambda s=sg * (self.G + 3.5): self._disc(
                p, s, 3.5, 10, self._shade(d * s, 10, collar), collar.darker(140))))
        items.sort(key=lambda x: -x[0])
        # uzak uç kapağı
        cap = QColor(metal).darker(125)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(cap)
        self._ellipse(p, d * tip, sleeve_r + 1)
        prev = tip
        for s, ht, draw in items:
            a, b = prev, s + ht
            if a > b:
                r = shaft_r if abs((a + b) / 2) < self.G else sleeve_r
                self._tube(p, a, b, r, metal if r == shaft_r else QColor(metal).lighter(106))
                if r == shaft_r:                     # tırtıl: tutma yerinin iki yanında ince eğik çizgiler
                    p.setPen(QPen(QColor(0, 0, 0, 75 if dark else 55), 0.7))
                    for zs in (1, -1):
                        z = 8.0
                        while z < self.G - 6:
                            if z > 14:
                                c0 = d * (zs * z)
                                p.drawLine(c0 - n * shaft_r + d * 1.2, c0 + n * shaft_r - d * 1.2)
                            z += 2.4
            draw()
            prev = s - ht
        self._tube(p, prev, -tip, sleeve_r, QColor(metal).lighter(106))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self._shade(d * -tip, sleeve_r + 1, cap.lighter(130)))
        self._ellipse(p, d * -tip, sleeve_r + 1)       # yakın uç: kapak yüzü görünür
        p.restore()
        # yazılar: sol üst
        f = QFont(p.font())
        f.setPixelSize(28)
        f.setWeight(QFont.Weight.DemiBold)
        p.setFont(f)
        p.setPen(qcolor("text"))
        p.drawText(QRectF(2, 0, 120, 36), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.text)
        f.setPixelSize(11)
        f.setWeight(QFont.Weight.Normal)
        p.setFont(f)
        y = 36
        for txt, role in ((self.sub, "text2"), (self.sub2, "text3")):
            if txt:
                p.setPen(qcolor(role))
                p.drawText(QRectF(3, y, 160, 16), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), txt)
                y += 16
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


