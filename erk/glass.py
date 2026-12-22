"""Liquid glass: yüzen katmanların (menü, seçici, komut paleti, hızlı komut, bilgi şeridi, konsol) cam zemini.

Cam yalnızca içeriğin ÜSTÜNDE yüzen parçalarda kullanılır; kartlar ve sayfalar düz Mica kalır (okunurluk).
Yöntem: altındaki görüntü alınır (capture) → bulanıklaştırılır → kenarda mercek gibi kırılır → tema tonuyla örtülür →
üstten ışık alan ince parlak kenar çizilir. Yalnızca QImage / QPainter (numpy pakete girmiyor).

capture() Windows'ta ekrandan okur (menü pencerenin dışına taşabilir); offscreen testte pencereyi çizer. Görüntü
bellekte kalır, hiçbir yere yazılmaz.
"""
from PyQt6.QtCore import Qt, QPoint, QPointF, QRect, QRectF, QSize
from PyQt6.QtGui import QColor, QGuiApplication, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QRegion
from PyQt6.QtWidgets import QFrame, QMenu, QWidget

from .theme import RADIUS, is_dark, qcolor
from .widgets import ThemedDialog

BLUR = 4            # kaç kez yarıya indirilir (her adım bulanıklığı ikiye katlar)
RIM = 10            # kırılmanın görüldüğü kenar kalınlığı (px)
BEND = 0.16         # en dış halkada görüntünün ne kadar büyüdüğü


# ============================================================ alttaki görüntü
def _canvas(size, dpr):
    img = QImage(QSize(max(1, round(size.width() * dpr)), max(1, round(size.height() * dpr))),
                 QImage.Format.Format_ARGB32_Premultiplied)
    img.setDevicePixelRatio(dpr)
    img.fill(qcolor("bg"))
    return img


def under(widget):
    """Pencere içindeki yüzen parçanın (Toast, konsol) altındaki kardeş widget'lar; kendisi çizilmez."""
    img = _canvas(widget.size(), widget.devicePixelRatioF())
    par = widget.parentWidget()
    if par is None:
        return img
    p = QPainter(img)
    for w in par.children():
        if w is widget:
            break
        if not isinstance(w, QWidget) or w.isWindow() or not w.isVisible():
            continue
        r = w.geometry().intersected(widget.geometry())
        if not r.isEmpty():
            w.render(p, r.topLeft() - widget.pos(), QRegion(r.translated(-w.pos())),
                     QWidget.RenderFlag.DrawWindowBackground | QWidget.RenderFlag.DrawChildren)
    p.end()
    return img


def capture(rect, source=None):
    """rect: genel (ekran) koordinat. source: üstünde açılan widget (offscreen'de onun penceresi çizilir)."""
    scr = (source.screen() if source is not None else None) or QGuiApplication.screenAt(rect.center()) \
        or QGuiApplication.primaryScreen()
    img = _canvas(rect.size(), scr.devicePixelRatio())
    p = QPainter(img)
    if QGuiApplication.platformName() == "windows":
        pm = scr.grabWindow(0, rect.x() - scr.geometry().x(), rect.y() - scr.geometry().y(),
                            rect.width(), rect.height())
        if not pm.isNull():
            p.drawPixmap(QRect(QPoint(0, 0), rect.size()), pm)
    elif source is not None:
        win = source.window()
        r = QRect(win.mapToGlobal(QPoint(0, 0)), win.size()).intersected(rect)
        if not r.isEmpty():
            win.render(p, r.topLeft() - rect.topLeft(), QRegion(QRect(win.mapFromGlobal(r.topLeft()), r.size())))
    p.end()
    return img


# ============================================================ cam
def blurred(img, steps=BLUR):
    """Yarıya indirip geri büyüterek yumuşak bulanıklık (Kawase benzeri; büyük alanda da birkaç ms)."""
    keep, mode = Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation
    dpr, sizes, x = img.devicePixelRatio(), [], QImage(img)
    x.setDevicePixelRatio(1)
    for _ in range(steps):
        if min(x.width(), x.height()) < 4:
            break
        sizes.append(x.size())
        x = x.scaled(max(1, x.width() // 2), max(1, x.height() // 2), keep, mode)
    for s in reversed(sizes):
        x = x.scaled(s, keep, mode)
    x.setDevicePixelRatio(dpr)
    return x


def tint(back, dense=False):
    """Camın tonu. Örtücülük alttaki parlaklığa göre ayarlanır: temayla uyumlu zeminde cam daha saydam, ters zeminde
    (koyu temada beyaz bir pencerenin üstü) yazı okunsun diye daha mat. dense: yazı yoğun panel (Ctrl+K, konsol)."""
    lum = back.scaled(1, 1, Qt.AspectRatioMode.IgnoreAspectRatio,
                      Qt.TransformationMode.SmoothTransformation).pixelColor(0, 0).lightnessF()
    dark = is_dark()
    c = QColor(40, 40, 40) if dark else QColor(252, 252, 252)
    c.setAlphaF(min(0.90, (0.66 if dense else 0.54) + 0.30 * (lum if dark else 1 - lum)))
    return c


def shape(rect, radius):
    path = QPainterPath()
    path.addRoundedRect(QRectF(rect), radius, radius)
    return path


def rim(p, rect, radius):
    """Işık üst soldan gelir: üst kenar parlak, ortası sönük, alt sağda ikinci bir yansıma."""
    r = QRectF(rect).adjusted(0.5, 0.5, -0.5, -0.5)
    dark = is_dark()
    p.setBrush(Qt.BrushStyle.NoBrush)
    if not dark:            # açık temada beyaz kenar tek başına kaybolur: dışta çok ince koyu çizgi
        p.setPen(QPen(QColor(0, 0, 0, 34), 1))
        p.drawRoundedRect(r, radius, radius)
        r = r.adjusted(1, 1, -1, -1)
        radius = max(0, radius - 1)
    g = QLinearGradient(r.topLeft(), r.bottomRight())
    for at, a in ((0.0, 120 if dark else 255), (0.35, 34 if dark else 150), (0.65, 22 if dark else 110),
                  (1.0, 74 if dark else 230)):
        g.setColorAt(at, QColor(255, 255, 255, a))
    p.setPen(QPen(g, 1))
    p.drawRoundedRect(r, radius, radius)


def sheen(p, rect, path):
    """Üst kenardan içeri süzülen hafif parlaklık."""
    r = QRectF(rect)
    g = QLinearGradient(r.topLeft(), QPointF(r.left(), r.top() + min(56.0, r.height())))
    g.setColorAt(0, QColor(255, 255, 255, 20 if is_dark() else 90))
    g.setColorAt(1, QColor(255, 255, 255, 0))
    p.fillPath(path, g)


def render(back, radius=RADIUS, dense=False):
    """Alttaki görüntüden (capture / under) hazır cam görüntüsü. Bir kez hesaplanır, paintEvent'te çizilir."""
    dpr = back.devicePixelRatio()
    w, h = back.width() / dpr, back.height() / dpr
    out = QImage(back.size(), QImage.Format.Format_ARGB32_Premultiplied)
    out.setDevicePixelRatio(dpr)
    out.fill(Qt.GlobalColor.transparent)
    full = QRectF(0, 0, w, h)
    soft = blurred(back)
    p = QPainter(out)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    path = shape(full, radius)
    p.setClipPath(path)
    # kırılma: dıştan içe halkalar; en dıştaki görüntüyü en çok büker, içeride düz
    sharp = blurred(back, 3)
    n = min(RIM, int(min(w, h) / 4))
    for i in range(n):
        k = 1 - i / n
        s = 1 + BEND * k * k
        ring = full.adjusted(i, i, -i, -i)
        p.setClipPath(shape(ring, max(0, radius - i)))
        p.drawImage(QRectF((w - w * s) / 2, (h - h * s) / 2, w * s, h * s), sharp)
    p.setClipPath(shape(full.adjusted(n, n, -n, -n), max(0, radius - n)) if n else path)
    p.drawImage(full, soft)
    p.setClipping(False)
    p.fillPath(path, tint(soft, dense))
    sheen(p, full, path)
    rim(p, full, radius)
    p.end()
    return out


def paint_live(p, rect, opacity, radius=RADIUS):
    """Bulanıklıksız cam: uzun süre ekranda kalan ayrı pencereler (masaüstü widget'ı, hatırlatma). Donmuş bir
    arka plan görüntüsü eskirdi; bunun yerine gerçek saydamlık + aynı ışıklı kenar."""
    c = QColor(qcolor("card"))
    c.setAlphaF(max(0.0, min(1.0, opacity)))
    path = shape(QRectF(rect).adjusted(0.5, 0.5, -0.5, -0.5), radius)
    p.fillPath(path, c)
    sheen(p, rect, path)
    rim(p, rect, radius)


# ============================================================ hazır bileşenler
class Menu(QMenu):
    """QMenu yerine her yerde bu: cam zemin. addMenu ile açılan alt menüler de cam olur."""

    def __init__(self, *args):
        super().__init__(*args)
        self.setObjectName("GlassMenu")
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.FramelessWindowHint |
                            Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._glass = None

    def addMenu(self, *args):
        if len(args) == 1 and isinstance(args[0], QMenu):
            return super().addMenu(args[0])
        m = Menu(self)
        m.setTitle(args[-1])
        if len(args) == 2:
            m.setIcon(args[0])
        super().addMenu(m)
        return m

    def showEvent(self, e):         # konum belli, pencere henüz ekranda değil: altı temiz okunur
        self._glass = render(capture(self.geometry(), self.parentWidget()))
        super().showEvent(e)

    def hideEvent(self, e):
        self._glass = None
        super().hideEvent(e)

    def paintEvent(self, e):
        if self._glass is not None:
            p = QPainter(self)
            p.drawImage(0, 0, self._glass)
            p.end()
        super().paintEvent(e)


class GlassPopup(QFrame):
    """Düğmeye bağlı açılır pencere (tarih / saat seçici). show_glass() konumlandıktan sonra çağrılır."""

    def __init__(self, anchor):
        super().__init__(anchor, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint |
                         Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._back = self._glass = None

    def show_glass(self):
        self._back = capture(self.geometry(), self.parentWidget())
        self._glass = None
        self.show()

    def resizeEvent(self, e):
        self._glass = None
        super().resizeEvent(e)

    def paintEvent(self, _e):
        if self._back is None:
            return
        if self._glass is None:
            dpr = self._back.devicePixelRatio()
            back = self._back
            if back.size() != self.size() * dpr:      # içerik büyüdü / küçüldü (ay → yıl görünümü)
                back = back.scaled(self.size() * dpr, Qt.AspectRatioMode.IgnoreAspectRatio,
                                   Qt.TransformationMode.SmoothTransformation)
                back.setDevicePixelRatio(dpr)
            self._glass = render(back)
        p = QPainter(self)
        p.drawImage(0, 0, self._glass)


class GlassDialog(ThemedDialog):
    """Başlık çubuksuz, ana pencerenin üst ortasında açılan cam kutu (Ctrl+K, Ctrl+N). Esc ya da dışına tıklamak kapatır.

    Kalıcı (modal) olduğundan altındaki sayfa değişmez; bir kez alınan görüntü doğru kalır."""

    def __init__(self, win, title=""):
        super().__init__(win, title)
        self.setObjectName("GlassDialog")
        self.setWindowFlags(Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint |
                            Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._glass = None

    def showEvent(self, e):
        par = self.parentWidget()
        if par is not None:
            o = par.mapToGlobal(QPoint(0, 0))
            self.move(o.x() + (par.width() - self.width()) // 2, o.y() + max(56, par.height() // 7))
        self._shoot()
        super().showEvent(e)

    def _shoot(self):
        self._glass = render(capture(self.geometry(), self.parentWidget()), dense=True)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.isVisible() and self._glass is not None and e.size() != e.oldSize():
            par = self.parentWidget()     # ekranda kutunun kendisi var: altını pencereden çiz
            if par is not None:
                back = _canvas(self.size(), self.devicePixelRatioF())
                p = QPainter(back)
                par.render(p, QPoint(0, 0), QRegion(QRect(par.mapFromGlobal(self.pos()), self.size())))
                p.end()
                self._glass = render(back, dense=True)

    def paintEvent(self, _e):
        if self._glass is not None:
            p = QPainter(self)
            p.drawImage(0, 0, self._glass)
