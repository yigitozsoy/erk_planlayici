"""Odak seçme destesi (Bugün şeridi): işler üst üste kart olarak gelir, en üstteki sürüklenir.
Sağa = odağa al, sola = geç (bu oturumda bir daha gelmez), aşağı = yarına at. Aynısı alttaki düğmeler ve ← → ↓ tuşlarıyla.
Karar verilen kart ekrandan uçar, sonra decided(id, "focus" | "skip" | "later") gelir; veriyi sayfa yazar."""
from PyQt6.QtCore import Qt, pyqtSignal, QRectF, QPointF, QVariantAnimation, QEasingCurve
from PyQt6.QtGui import QPainter, QPen, QColor, QFont, QFontMetrics
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QSizePolicy

from ..i18n import t
from ..theme import theme, qcolor, GOOD, WARN, RADIUS, RADIUS_SM

ACTIONS = ("skip", "later", "focus")
_COLOR = {"focus": GOOD, "skip": None, "later": WARN}       # None = metin grisi


class _Canvas(QWidget):
    """Kartların çizildiği yüzey (sürükleme burada)."""
    CARD_H = 92
    PEEK = 5          # arkadaki kartların alttan görünen payı
    THR = 70          # bu kadar çekilince karar

    def __init__(self, deck):
        super().__init__(deck)
        self.deck = deck
        self.off = QPointF(0, 0)
        self._press = None
        self._anim = None
        self.setMouseTracking(True)
        self.setFixedHeight(self.CARD_H + 2 * self.PEEK + 4)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        theme.bind(self, lambda w: w.update())

    # ------------------------------------------------------------ geometri
    def _base(self):
        return QRectF(2, 2, self.width() - 4, self.CARD_H)

    def _intent(self):
        """Sürükleme yönünden niyet ve ilerleme (0..1)."""
        dx, dy = self.off.x(), self.off.y()
        if dy > 0 and dy > abs(dx):
            return "later", min(1.0, dy / self.THR)
        if dx > 0:
            return "focus", min(1.0, dx / self.THR)
        if dx < 0:
            return "skip", min(1.0, -dx / self.THR)
        return None, 0.0

    # ------------------------------------------------------------ çizim
    def paintEvent(self, e):
        cards = self.deck.cards
        if not cards:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        base = self._base()
        div = qcolor("divider")
        # arkadakiler: biraz dar, aşağıda, soluk (yalnızca kabuk)
        for i in range(min(2, len(cards) - 1), 0, -1):
            r = base.adjusted(10 * i, 0, -10 * i, 0).translated(0, self.PEEK * i)
            bg = QColor(qcolor("card_hover"))
            bg.setAlpha(200 - 60 * i)
            p.setPen(QPen(div, 1))
            p.setBrush(bg)
            p.drawRoundedRect(r, RADIUS, RADIUS)
        # en üstteki: sürüklemeyle kayar ve hafifçe döner
        p.save()
        c = base.center()
        p.translate(c.x() + self.off.x(), c.y() + self.off.y())
        p.rotate(max(-12.0, min(12.0, self.off.x() * 0.06)))
        p.translate(-c.x(), -c.y())
        self._paint_card(p, base, cards[0])
        p.restore()
        p.end()

    def _paint_card(self, p, r, card):
        intent, k = self._intent()
        col = QColor(_COLOR[intent]) if intent and _COLOR[intent] else qcolor("text2")
        bg = QColor(qcolor("card_hover"))
        p.setPen(QPen(col if intent and k > 0.15 else qcolor("divider"), 1.5 if intent and k > 0.15 else 1))
        p.setBrush(bg)
        p.drawRoundedRect(r, RADIUS, RADIUS)
        if intent and k > 0:
            tint = QColor(col)
            tint.setAlpha(int(46 * k))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(tint)
            p.drawRoundedRect(r, RADIUS, RADIUS)
        f = QFont(self.font())
        x0, w = r.left() + 14, r.width() - 28
        # üst satır: kategori · ne zaman
        f.setPixelSize(11)
        p.setFont(f)
        fm = QFontMetrics(f)
        p.setPen(QColor(WARN) if card.get("late") else qcolor("text2"))
        if intent == "focus" and k > 0.15:
            p.setOpacity(max(0.0, 1 - k * 1.4))
        p.drawText(QRectF(x0, r.top() + 10, w, 16), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                   fm.elidedText(card.get("sub", ""), Qt.TextElideMode.ElideRight, int(w)))
        p.setOpacity(1.0)
        # başlık
        fb = QFont(self.font())
        fb.setPixelSize(15)
        fb.setWeight(QFont.Weight.DemiBold)
        p.setFont(fb)
        p.setPen(qcolor("text"))
        p.drawText(QRectF(x0, r.top() + 28, w, 24), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                   QFontMetrics(fb).elidedText(card.get("title", ""), Qt.TextElideMode.ElideRight, int(w)))
        # hizmet ettiği hedef: küçük hedef işareti + metin
        if card.get("goal"):
            p.setFont(f)
            gy = r.top() + 64
            p.setPen(QPen(qcolor("text3"), 1.2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(x0 + 5, gy + 8), 5, 5)
            p.drawEllipse(QPointF(x0 + 5, gy + 8), 2, 2)
            p.setPen(qcolor("text3"))
            p.drawText(QRectF(x0 + 16, gy, w - 16, 16), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                       fm.elidedText(card["goal"], Qt.TextElideMode.ElideRight, int(w - 16)))
        # niyet damgası (sağ üst)
        if intent and k > 0.15:
            lbl = t("deck_" + intent)
            fs = QFont(self.font())
            fs.setPixelSize(11)
            fs.setWeight(QFont.Weight.Bold)
            p.setFont(fs)
            bw = QFontMetrics(fs).horizontalAdvance(lbl) + 14
            # sağa çekerken damga solda (kartın sağ ucu yüzeyden taşar), diğerlerinde sağda
            br = QRectF(r.left() + 10 if intent == "focus" else r.right() - bw - 10, r.top() + 9, bw, 20)
            p.setOpacity(min(1.0, k * 1.4))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(col)
            p.drawRoundedRect(br, RADIUS_SM, RADIUS_SM)
            p.setPen(QColor("#0f0f0f") if _COLOR[intent] else qcolor("bg"))
            p.drawText(br, int(Qt.AlignmentFlag.AlignCenter), lbl)
            p.setOpacity(1.0)

    # ------------------------------------------------------------ fare
    def _on_top(self, pos):
        return bool(self.deck.cards) and self._base().contains(QPointF(pos))

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self._anim is None and self._on_top(e.position()):
            self._press = e.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.setFocus()

    def mouseMoveEvent(self, e):
        if self._press is not None:
            d = e.position() - self._press
            self.off = QPointF(d.x(), max(-12.0, d.y()))       # yukarı çekilmez (eylem yok)
            self.update()

    def mouseReleaseEvent(self, e):
        if self._press is None:
            return
        self._press = None
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        intent, k = self._intent()
        moved = abs(self.off.x()) + abs(self.off.y())
        if intent and k >= 1.0:
            self.fly(intent)
        elif moved < 4:
            self.off = QPointF(0, 0)
            self.update()
            self.deck.opened.emit(self.deck.cards[0]["id"])     # tıkla = işi aç
        else:
            self._animate(QPointF(0, 0), 260, QEasingCurve.Type.OutBack, None)

    def keyPressEvent(self, e):
        k = {Qt.Key.Key_Right: "focus", Qt.Key.Key_Left: "skip", Qt.Key.Key_Down: "later"}.get(e.key())
        if k and self.deck.cards:
            self.fly(k)
        else:
            super().keyPressEvent(e)

    # ------------------------------------------------------------ uçuş
    def fly(self, action):
        if self._anim is not None or not self.deck.cards:
            return
        w = self.width()
        end = {"focus": QPointF(w + 80, self.off.y()), "skip": QPointF(-w - 80, self.off.y()),
               "later": QPointF(self.off.x(), self.CARD_H + 120)}[action]
        self._animate(end, 200, QEasingCurve.Type.InCubic, action)

    def _animate(self, end, ms, curve, action):
        a = QVariantAnimation(self)
        a.setStartValue(QPointF(self.off))
        a.setEndValue(end)
        a.setDuration(ms)
        a.setEasingCurve(curve)
        a.valueChanged.connect(self._set_off)
        a.finished.connect(lambda: self._done(action))
        self._anim = a
        a.start()

    def _set_off(self, v):
        self.off = v
        self.update()

    def _done(self, action):
        self._anim = None
        self.off = QPointF(0, 0)
        if action and self.deck.cards:
            card = self.deck.cards.pop(0)
            self.deck._changed()
            self.deck.decided.emit(card["id"], action)
        self.update()



class FocusDeck(QWidget):
    """cards: [dict(id, title, sub, goal, late)]. set_cards sürükleme / uçuş sürerken listeyi değiştirmez."""
    decided = pyqtSignal(str, str)
    opened = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.cards = []
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)
        self.canvas = _Canvas(self)
        self.canvas.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.canvas.setToolTip(t("deck_tip"))
        v.addWidget(self.canvas)
        row = QHBoxLayout()
        row.setSpacing(6)
        self.btns = {}
        for act, icon in (("skip", "chevron_left"), ("later", "arrow_down"), ("focus", "chevron_right")):
            b = QPushButton(t("deck_btn_" + act))
            b.setObjectName("SmallPill")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            theme.icon(b, icon, "text2" if act != "focus" else "text", 14)
            if act == "focus":
                b.setLayoutDirection(Qt.LayoutDirection.RightToLeft)      # ok sağda
            b.clicked.connect(lambda _=False, a=act: self.canvas.fly(a))
            self.btns[act] = b
            row.addWidget(b)
        row.addStretch(1)
        self.count = QLabel()
        self.count.setObjectName("CardSub")
        row.addWidget(self.count)
        v.addLayout(row)

    def set_cards(self, cards):
        if self.canvas._anim is not None or self.canvas._press is not None:
            return
        self.cards = list(cards)
        self._changed()

    def _changed(self):
        self.count.setText(t("deck_left", n=len(self.cards)) if self.cards else "")
        for b in self.btns.values():
            b.setEnabled(bool(self.cards))
        self.canvas.update()
