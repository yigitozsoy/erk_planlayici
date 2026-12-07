"""Bugün: sabah açınca her şey hazır. Üstte şimdi / sıradaki blok + bugünün odağı (her işin hizmet ettiği hedefle),
solda Gün (dikey saat çizelgesi + saatsiz işler) ve yaklaşanlar, sağda antrenman halteri, beslenme, alışkanlıklar,
ay takvimi. İki sütun birbirinden bağımsız uzar; dar pencerede alt alta."""
from datetime import datetime, timedelta

from PyQt6.QtCore import Qt, QTimer, QRectF
from PyQt6.QtGui import QPixmap, QPainter, QColor, QPen, QIcon
from PyQt6.QtWidgets import (QHBoxLayout, QVBoxLayout, QLabel, QWidget, QPushButton, QBoxLayout, QFrame, QScrollArea)

from ..config import day_today, day_of
from ..components import (Page, Card, Row, ResponsiveRow, ElideLabel, MonthCalendar, SegmentRing, Barbell, MacroBars,
                          MACRO_COLORS, FlowLayout, ProgressBar, FocusDeck, sub_label, clear_layout)
from ..widgets import IconButton
from ..config import prefs
from ..forms import edit_item, bind_row, item_menu
from ..i18n import t, fmt_long_date, fmt_money, fmt_month, fmt_num, WEEKDAYS_SHORT, WEEKDAYS_LONG
from ..store import parse_date, week_start, life_area
from ..theme import qcolor, theme
from ..timeline import VTimeline, to_min, hhmm, fmt_dur
from . import task_row, deadline_row, toggle_task, CAT_ICON, KIND_ICON

# takvim noktalarının rengi (tür → tema rolü), soldan sağa öncelik sırası
DOT_ROLE = {"exam": "bad", "task": "text", "project": "text", "debt_owe": "text", "debt_owed": "text",
            "event": "text2", "birthday": "text2", "workout": "good"}
DOT_ORDER = ("bad", "text", "text2", "good")
# odak işin hedefi seçilirken ufuk önceliği: önce 12 ay hedefi
HORIZON_ORDER = ("year", "term", "y3", "action", "y10", "life")
SPORT_GREEN = "#45b36b"
UNDATED_MAX = 5
MAX_FOCUS = 3
TL_HOURS = 14          # Gün kartında aynı anda görünen saat (çizelge 0-24, kart içinde kayar)
DEAD_MAX = 5


def goal_for(store, task):
    """Odak işin hizmet ettiği hedef: projesine bağlı hedef, yoksa işin hayat alanındaki (önce 12 ay) açık hedef.
    (alan, hedef ya da None) döner."""
    goals = [g for g in store.all("goals") if not g.get("done")]
    pid = task.get("project")
    if pid:
        for g in goals:
            if "projects:" + pid in (g.get("links") or []):
                return life_area(g.get("area")), g
    area = life_area(task.get("category"))
    cand = [g for g in goals if life_area(g.get("area")) == area]
    cand.sort(key=lambda g: (HORIZON_ORDER.index(g.get("horizon")) if g.get("horizon") in HORIZON_ORDER else 9,
                             g.get("order") or 0))
    return area, (cand[0] if cand else None)


def plate_icon(state, value):
    """Seans çipindeki küçük plaka: dolu / yarım / sıradaki (beyaz kesikli) / kaçırılan (kırmızı) / planlı."""
    pm = QPixmap(20, 28)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    r = QRectF(5, 3, 10, 22)
    col = QColor(SPORT_GREEN)
    if value >= 1:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(col)
        p.drawRoundedRect(r, 3, 3)
    elif value > 0:
        p.setPen(QPen(col, 2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(r.adjusted(1, 1, -1, -1), 3, 3)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(col)
        p.drawRoundedRect(QRectF(5, 14, 10, 11), 3, 3)
    else:
        c = qcolor("text") if state == "next" else qcolor("bad") if state == "missed" else qcolor("text3")
        p.setPen(QPen(c, 2, Qt.PenStyle.SolidLine if state == "missed" else Qt.PenStyle.DashLine))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(r.adjusted(1, 1, -1, -1), 3, 3)
    p.end()
    return QIcon(pm)


class Columns(QWidget):
    """Geniş pencerede iki bağımsız sütun (sol esner, sağ sabit genişlik); darda alt alta."""

    def __init__(self, right_w=380, breakpoint=900, parent=None):
        super().__init__(parent)
        self.bp, self.rw = breakpoint, right_w
        self.lay = QBoxLayout(QBoxLayout.Direction.LeftToRight, self)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(16)
        self.left, self.right = QWidget(), QWidget()
        self.lv, self.rv = QVBoxLayout(self.left), QVBoxLayout(self.right)
        for v in (self.lv, self.rv):
            v.setContentsMargins(0, 0, 0, 0)
            v.setSpacing(16)
        self.lay.addWidget(self.left, 1, Qt.AlignmentFlag.AlignTop)
        self.lay.addWidget(self.right, 0, Qt.AlignmentFlag.AlignTop)
        self.right.setFixedWidth(right_w)

    def resizeEvent(self, e):
        narrow = self.width() < self.bp
        d = QBoxLayout.Direction.TopToBottom if narrow else QBoxLayout.Direction.LeftToRight
        if self.lay.direction() != d:
            self.lay.setDirection(d)
            if narrow:
                self.right.setMinimumWidth(0)
                self.right.setMaximumWidth(16777215)
            else:
                self.right.setFixedWidth(self.rw)
        super().resizeEvent(e)


def _section(text, top=10):
    lbl = QLabel(text)
    lbl.setObjectName("FieldLabel")
    lbl.setContentsMargins(6, top, 0, 2)
    return lbl


class _FocusTile(QWidget):
    """Odak kutusu; sağ alt köşede "odaktan çıkar" (×) düğmesi yerleşime girmez, kutuyu genişletmez."""

    def __init__(self):
        super().__init__()
        self.setObjectName("FocusTile")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.out = IconButton("close", t("focus_remove_tip"), 24, 16, role="text3", parent=self)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.out.move(self.width() - self.out.width() - 6, self.height() - self.out.height() - 8)
        self.out.raise_()


class TodayPage(Page):
    def __init__(self, store, win):
        super().__init__(store, win, "", "")
        self.title_lbl.setObjectName("Greeting")
        # başlıkta tek düğme: gündüz "Günü planla", akşam "Günü kapat" (görev eklemek üst çubuktaki + ile)
        self.btn_plan = self.action(t("plan_day"), win.open_plan, icon="sunrise")
        self.btn_shut = self.action(t("sd_open"), win.open_shutdown, icon="moon")

        self.c_plan = self._banner(t("plan_banner_title"), t("plan_banner_sub"), t("plan_banner_go"), win.open_plan,
                                   self._plan_not_today)
        self.c_shut = self._banner(t("sd_banner_title"), t("sd_banner_sub"), t("sd_banner_go"), win.open_shutdown,
                                   self._shut_not_today)

        self._build_strip()
        self.cols = Columns()
        self.add(self.cols)

        # ---- sol: Gün + yaklaşanlar + sabit notlar
        self.c_day = Card(t("td_day"), add_tip=t("add_task"))
        self.c_day.add_clicked.connect(lambda: edit_item(win, "tasks", preset={"due": day_today().isoformat()}))
        body = ResponsiveRow(600)
        self.tl = VTimeline()
        self.tl.item_clicked.connect(lambda x: edit_item(win, x["coll"], x["item"]))
        self.tl.item_menu.connect(lambda x, pos: item_menu(win, x["coll"], x["item"], pos))
        self.tl.gap_clicked.connect(self._gap)
        self.tl.dropped.connect(self._dropped)
        self.tl.item_moved.connect(self._moved)
        # 0-24 çizelge kart içinde kayar (görünen ~14 saat); açılınca şimdiye kaydırılır. Geniş pencerede
        # yayılmasın (kullanıcı "bu kadar geniş olmasın" dedi): artan yer yan sütuna
        self.tl_area = QScrollArea()
        self.tl_area.setWidgetResizable(True)
        self.tl_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.tl_area.setFrameShape(QFrame.Shape.NoFrame)
        self.tl_area.setWidget(self.tl)
        self.tl_area.setFixedHeight(TL_HOURS * VTimeline.PPH + 2 * VTimeline.TOP)
        self.tl_area.setMaximumWidth(460)
        self._tl_day = None
        body.add(self.tl_area, 1)
        self.side = QWidget()
        self.side.setMinimumWidth(240)
        self.side_v = QVBoxLayout(self.side)
        self.side_v.setContentsMargins(0, 0, 0, 0)
        self.side_v.setSpacing(0)
        body.add(self.side, 0)
        self.c_day.add(body)
        self.cols.lv.addWidget(self.c_day)

        self.c_dead = Card(t("upcoming"))
        self._dead_all = False
        self.dead_more = QPushButton()
        self.dead_more.setObjectName("SmallPill")
        self.dead_more.setCursor(Qt.CursorShape.PointingHandCursor)
        self.dead_more.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.dead_more.clicked.connect(self._toggle_dead)
        self.c_dead.head_widget(self.dead_more)
        self.cols.lv.addWidget(self.c_dead)
        self.c_pinned = Card(t("pinned_notes"))
        self.cols.lv.addWidget(self.c_pinned)

        # ---- sağ: beslenme, antrenman, alışkanlıklar, takvim, şu an, özet
        self.c_food = Card(t("dial_food"))
        fw = QWidget()
        fl = QHBoxLayout(fw)
        fl.setContentsMargins(0, 2, 4, 2)
        fl.setSpacing(16)
        self.d_food = SegmentRing(96, 10, pad=3)
        self.d_food.text_div = 4.6
        self.d_food.clicked.connect(self._open_food)
        fl.addWidget(self.d_food)
        self.macros = MacroBars()
        fl.addWidget(self.macros, 1, Qt.AlignmentFlag.AlignVCenter)
        self.c_food.layout().addWidget(fw)
        self.cols.rv.addWidget(self.c_food)

        self.c_sport = Card(t("dial_sport"), t("dial_workouts"))
        self.d_sport = Barbell(SPORT_GREEN)
        self.d_sport.session_clicked.connect(self._sport_session)
        self.d_sport.clicked.connect(self._sport_empty)
        self.c_sport.layout().addWidget(self.d_sport)
        self.chips_w = QWidget()
        self.chips = FlowLayout(self.chips_w, spacing=6)
        self.c_sport.layout().addWidget(self.chips_w)
        self.cols.rv.addWidget(self.c_sport)

        self.c_habits = Card(t("today_habits"), add_tip=t("add_habit"))
        self.c_habits.add_clicked.connect(lambda: edit_item(win, "habits"))
        self.cols.rv.addWidget(self.c_habits)

        self.c_cal = Card("", add_tip=t("add_task"))
        self.c_cal.add_clicked.connect(self._cal_new_task)
        self.cal_today_btn = QPushButton(t("today"))
        self.cal_today_btn.setObjectName("SmallPill")
        self.cal_today_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cal_today_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cal_today_btn.clicked.connect(self._cal_today)
        self.c_cal.head_widget(self.cal_today_btn)
        for ic, tip, step in (("chevron_left", t("cal_prev"), -1), ("chevron_right", t("cal_next"), 1)):
            b = IconButton(ic, tip, 32, 20)
            b.clicked.connect(lambda _=False, k=step: self._cal_shift(k))
            self.c_cal.head_widget(b)
        self.cal = MonthCalendar(WEEKDAYS_SHORT())
        self.cal.setToolTip(t("cal_tip"))
        self.cal.day_clicked.connect(self._cal_click)
        self.cal.day_activated.connect(lambda d: edit_item(win, "tasks", preset={"due": d.isoformat()}))
        self.c_cal.layout().insertWidget(1, self.cal)
        self.cal_sel = None
        self.cols.rv.addWidget(self.c_cal)

        from .library import now_card
        self.c_now = now_card(win)          # kütüphane: şu an okunan / izlenen (boşsa gizli)
        self.cols.rv.addWidget(self.c_now)
        self.c_week = Card(t("week_summary"))   # para özeti (Seçenekler'de açılır, varsayılan kapalı)
        self.cols.rv.addWidget(self.c_week)

        self._sport_habit = None
        self._sport_dates = []
        self._blocks = []
        # şimdi / sıradaki ve şimdi çizgisi dakikada bir ilerler
        self._tick = QTimer(self)
        self._tick.setInterval(60 * 1000)
        self._tick.timeout.connect(self._on_tick)
        self._tick.start()

    # ------------------------------------------------------------ kurulum
    def _banner(self, title, sub, go_text, go, not_today):
        c = Card(title, sub)
        c.setObjectName("CardToday")
        bl = QHBoxLayout()
        bl.setSpacing(8)
        for text, role, cb in ((go_text, "Primary", go), (t("plan_banner_not_today"), "Flat", not_today)):
            b = QPushButton(text)
            b.setObjectName(role)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.clicked.connect(cb)
            bl.addWidget(b)
        bl.addStretch(1)
        c.layout().addSpacing(4)
        c.layout().addLayout(bl)
        self.add(c)
        return c

    def _build_strip(self):
        """Üst şerit: solda şimdi / sıradaki blok, sağda bugünün odağı (en fazla 3 iş, hedef çipiyle)."""
        st = QWidget()
        st.setObjectName("Card")
        st.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        h = QHBoxLayout(st)
        h.setContentsMargins(18, 14, 16, 16)
        h.setSpacing(20)
        now = QWidget()
        now.setMinimumWidth(230)          # dar pencerede şerit taşmasın
        now.setMaximumWidth(300)
        nv = QVBoxLayout(now)
        nv.setContentsMargins(0, 0, 0, 0)
        nv.setSpacing(6)
        top = QHBoxLayout()
        top.setSpacing(8)
        self.now_badge = QLabel(t("now"))
        self.now_badge.setObjectName("BadgeGood")
        top.addWidget(self.now_badge)
        self.now_time = sub_label()
        top.addWidget(self.now_time)
        top.addStretch(1)
        nv.addLayout(top)
        self.now_title = ElideLabel()
        self.now_title.setObjectName("NowTitle")
        nv.addWidget(self.now_title)
        self.now_bar = ProgressBar(0, role="good", height=4)
        nv.addWidget(self.now_bar)
        self.now_left = sub_label()
        nv.addWidget(self.now_left)
        nx = QHBoxLayout()
        nx.setSpacing(6)
        self.next_lbl = sub_label(t("td_next"))
        nx.addWidget(self.next_lbl)
        self.next_title = ElideLabel()
        nx.addWidget(self.next_title, 1)
        nv.addSpacing(2)
        nv.addLayout(nx)
        nv.addStretch(1)
        h.addWidget(now)
        div = QFrame()
        div.setObjectName("DayDivider")
        div.setFixedWidth(1)
        h.addWidget(div)
        foc = QVBoxLayout()
        foc.setSpacing(8)
        fh = QHBoxLayout()
        fh.setSpacing(10)
        lbl = QLabel(t("td_focus"))
        lbl.setObjectName("CardTitle")
        fh.addWidget(lbl)
        self.intent_lbl = ElideLabel()
        self.intent_lbl.setObjectName("CardSub")
        fh.addWidget(self.intent_lbl, 1)
        self.focus_n = sub_label()
        fh.addWidget(self.focus_n)
        foc.addLayout(fh)
        # solda deste (odak 3'e varınca gizlenir), sağında seçilen odak kutuları
        frow = QHBoxLayout()
        frow.setSpacing(12)
        self.deck = FocusDeck()
        self.deck.setMinimumWidth(280)
        self.deck.setMaximumWidth(340)
        self.deck.decided.connect(self._deck_decided)
        self.deck.opened.connect(lambda iid: self.store.get("tasks", iid) and edit_item(
            self.win, "tasks", self.store.get("tasks", iid)))
        frow.addWidget(self.deck, 0, Qt.AlignmentFlag.AlignTop)
        self.focus_box = QHBoxLayout()
        self.focus_box.setSpacing(10)
        frow.addLayout(self.focus_box, 1)
        foc.addLayout(frow)
        self._skipped = (None, set())          # (gün, geçilen iş id'leri): destede bu oturumda bir daha çıkmaz
        foc.addStretch(1)
        h.addLayout(foc, 1)
        self.strip = st
        self.add(st)

    # ------------------------------------------------------------ şimdi / sıradaki
    def _now_min(self):
        n = datetime.now()
        late = 24 * 60 if n.date() != day_today() else 0       # gece yarısını geçtiysek hâlâ "bugün"
        return n.hour * 60 + n.minute + late

    def _scroll_now(self):
        """Çizelgeyi şimdiki saatin 1,5 saat öncesinden başlat (sabahın erken saati ve gece yukarı / aşağı kaydırınca)."""
        self.tl.scroll_to(self._now_min() - 90)

    def showEvent(self, e):
        super().showEvent(e)
        QTimer.singleShot(0, self._scroll_now)      # sayfaya her dönüşte "şimdi" görünür

    def _on_tick(self):
        if self.isVisible() and self._blocks is not None:
            now = self._now_min()
            self._fill_now(now)
            self.tl.now = now
            self.tl.update()

    def _fill_now(self, now):
        blocks = self._blocks
        cur = next((b for b in blocks if b["start"] <= now < b["end"]), None)
        nxt = next((b for b in blocks if b["start"] > now), None)
        self.now_badge.setVisible(cur is not None)
        self.now_bar.setVisible(cur is not None)
        if cur:
            self.now_time.setText(f"{hhmm(cur['start'])} – {hhmm(cur['end'])}")
            self.now_title.setText(cur["title"])
            span = max(1, cur["end"] - cur["start"])
            self.now_bar.set((now - cur["start"]) / span)
            self.now_left.setText(t("td_left", d=fmt_dur(cur["end"] - now)))
        elif nxt:
            self.now_time.setText("")
            self.now_title.setText(t("td_now_free"))
            self.now_left.setText(t("td_until_next", d=fmt_dur(nxt["start"] - now)))
        else:
            self.now_time.setText("")
            self.now_title.setText(t("td_day_over") if blocks else t("no_program"))
            self.now_left.setText("")
        self.now_left.setVisible(bool(self.now_left.text()))
        self.next_lbl.setVisible(nxt is not None)
        self.next_title.setVisible(nxt is not None)
        if nxt:
            self.next_title.setText(f"{hhmm(nxt['start'])} {nxt['title']}" + (f"  ·  {nxt['sub']}" if nxt.get("sub") else ""))

    # ------------------------------------------------------------ odak
    def _focus_tile(self, task, td):
        win = self.win
        tile = _FocusTile()
        v = QVBoxLayout(tile)
        v.setContentsMargins(4, 4, 10, 10)
        v.setSpacing(4)
        r = Row(task.get("title", ""), check=bool(task.get("done")))
        r.check_toggled.connect(lambda on, tk=task: toggle_task(win, tk, on))
        bind_row(win, r, "tasks", task)
        v.addWidget(r)
        area, g = goal_for(self.store, task)
        an, gt = t("area_" + area), (g.get("title") or "").strip() if g else ""
        text = an + (" · " + gt if gt and gt.casefold() != an.casefold() else "")
        chip = QPushButton(text if len(text) <= 26 else text[:25] + "…")     # tamamı ipucunda
        chip.setObjectName("SmallPill")
        chip.setCursor(Qt.CursorShape.PointingHandCursor)
        chip.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        theme.icon(chip, "track_changes", "text2", 14)
        chip.setToolTip(t("td_goal_tip", g=g.get("title", "")) if g else t("td_area_tip", a=t("area_" + area)))
        chip.clicked.connect(lambda: win.show_page("goals"))
        row = QHBoxLayout()
        row.setContentsMargins(8, 0, 0, 0)
        row.addWidget(chip)
        row.addStretch(1)
        row.addSpacing(18)                 # sağ alt köşedeki çıkar düğmesine yer
        tile.out.clicked.connect(lambda _=False, iid=task["id"]: self._unfocus(iid))
        v.addLayout(row)
        return tile

    def _unfocus(self, iid):
        """Odaktan çıkar (iş silinmez, listesinde kalır; geri alınabilir). Deste yeniden açılır."""
        s = self.store
        tk = s.get("tasks", iid)
        if tk is None:
            return
        old = tk.get("focus")
        self._skipped[1].add(iid)          # hemen destede yeniden çıkmasın
        s.update("tasks", iid, focus=None)
        self.win.toast(t("focus_removed", t=tk.get("title", "")), t("undo"),
                       lambda: s.update("tasks", iid, focus=old))

    def _fill_focus(self, s, td):
        clear_layout(self.focus_box)
        key = td.isoformat()
        tasks = [x for x in s.all("tasks") if x.get("focus") == key]
        tasks.sort(key=lambda x: (bool(x.get("done")), x.get("done_at") or ""))
        self.focus_tasks = tasks[:3]
        for tk in self.focus_tasks:
            self.focus_box.addWidget(self._focus_tile(tk, td), 1)
        cards = self._deck_cards(s, td) if len(self.focus_tasks) < MAX_FOCUS else []
        self.deck.set_cards(cards)
        self.deck.setVisible(bool(cards))
        n_tiles = len(self.focus_tasks)
        for _ in range(n_tiles, (MAX_FOCUS - (1 if cards else 0)) if n_tiles else 0):
            self.focus_box.addStretch(1)          # 1-2 iş seçildiyse kutular genişlemesin
        if not n_tiles and cards:                 # ilk seçimden önce: nasıl kullanılır (deste solda kalır)
            hint = QLabel(t("deck_hint"))
            hint.setObjectName("Empty")
            hint.setWordWrap(True)
            self.focus_box.addWidget(hint, 1, Qt.AlignmentFlag.AlignVCenter)
        if not self.focus_tasks and not cards:
            e = QLabel(t("td_focus_none") if not self._skipped[1] else t("deck_all_seen"))
            e.setObjectName("Empty")
            e.setWordWrap(True)
            self.focus_box.addWidget(e, 1)
            if self._skipped[1]:
                b = QPushButton(t("deck_again"))
                b.setObjectName("SmallPill")
                b.setCursor(Qt.CursorShape.PointingHandCursor)
                b.clicked.connect(self._deck_again)
                self.focus_box.addWidget(b, 0, Qt.AlignmentFlag.AlignTop)
        done = sum(1 for x in self.focus_tasks if x.get("done"))
        self.focus_n.setText(f"{done}/{len(self.focus_tasks)}" if self.focus_tasks else "")
        intention = (s.day(td) or {}).get("intention", "")
        self.intent_lbl.setText(f"“{intention}”" if intention else "")

    # ------------------------------------------------------------ odak destesi
    def _deck_cards(self, s, td):
        """Odak adayları: geciken (eskisi önce), bugünkü, yüksek öncelikli, sonra tarihsiz. Geçilenler çıkmaz."""
        if self._skipped[0] != td:
            self._skipped = (td, set())
        key, skipped = td.isoformat(), self._skipped[1]
        out = []
        for x in s.open_tasks():
            d = parse_date(x.get("due"))
            if x.get("focus") == key or x["id"] in skipped or (d and d > td):
                continue
            # saatli iş zaten saatinde yapılır: saatsizler önce gelir
            out.append((0 if d and d < td else 1 if d else 2, bool(x.get("time")), x.get("priority") != "high",
                        d or td, x))
        out.sort(key=lambda z: z[:4])
        cards = []
        for grp, _, _, d, x in out:
            when = (t("overdue_n", n=(td - d).days) if grp == 0 else
                    (t("today") + (" · " + x["time"] if x.get("time") else "")) if grp == 1 else t("undated_one"))
            area, g = goal_for(s, x)
            an, gt = t("area_" + area), (g.get("title") or "").strip() if g else ""
            cards.append(dict(id=x["id"], title=x.get("title", ""), late=grp == 0,
                              sub=t("cat_" + (x.get("category") or "personal")) + " · " + when,
                              goal=an + (" · " + gt if gt and gt.casefold() != an.casefold() else "")))
        return cards

    def _deck_decided(self, iid, action):
        s, td = self.store, day_today()
        tk = s.get("tasks", iid)
        if tk is None:
            return
        title = tk.get("title", "")
        if action == "skip":
            self._skipped[1].add(iid)
            self._fill_focus(s, td)
            return
        old = {k: tk.get(k) for k in ("focus", "due")}
        if action == "focus":
            if len(s.focus_tasks(td)) >= MAX_FOCUS:
                self.win.toast(t("plan_focus_max", n=MAX_FOCUS))
                self._fill_focus(s, td)
                return
            fields = {"focus": td.isoformat()}
            if not parse_date(tk.get("due")):
                fields["due"] = td.isoformat()       # odak iş bugüne yazılır
            msg = t("deck_done_focus", t=title)
        else:
            fields = {"due": (td + timedelta(days=1)).isoformat()}
            msg = t("deck_done_later", t=title)
        s.update("tasks", iid, **fields)
        self.win.toast(msg, t("undo"), lambda: s.update("tasks", iid, **old))

    def _deck_again(self):
        self._skipped = (day_today(), set())
        self._fill_focus(self.store, day_today())

    # ------------------------------------------------------------ gün
    def _gap(self, a, b, pos):
        from .plan import gap_menu
        gap_menu(self, self.win, a, b, pos)

    def _dropped(self, coll, iid, m):
        tk = self.store.get(coll, iid)
        if tk is None:
            return
        fields = {"due": day_today().isoformat(), "time": hhmm(m)}
        a, b = to_min(tk.get("time")), to_min(tk.get("end"))
        if a is not None and b is not None and b > a:      # süresi korunur
            fields["end"] = hhmm(min(24 * 60 - 1, m + b - a))
        else:
            fields["end"] = None
        self.store.update(coll, iid, **fields)

    def _moved(self, x, a, b):
        """Çizelgede kutu sürüklendi / uzatıldı: yeni saati kayda yaz (geri alınabilir). Tekrarlayan program
        kaydında sorar: yalnızca bugün (o gün atlanır + tek günlük kopya) ya da her hafta."""
        s, td, coll, it = self.store, day_today(), x["coll"], x["item"]
        if s.get(coll, it.get("id")) is None:
            return
        end = hhmm(min(24 * 60 - 1, b))
        title = x.get("title") or it.get("title", "")
        msg = t("tl_moved", t=title, a=hhmm(a), b=end)
        if coll == "routine":
            iso = td.isoformat()
            fields = {"start": hhmm(a), "end": end}
            if it.get("from") == iso and it.get("until") == iso:
                self._apply_move(coll, it["id"], fields, msg)
                return
            from PyQt6.QtWidgets import QMenu
            from PyQt6.QtGui import QAction, QCursor
            m = QMenu(self)
            head = QAction(t("tl_move_repeat", a=hhmm(a), b=end), m)
            head.setEnabled(False)
            m.addAction(head)
            m.addSeparator()
            only = m.addAction(t("tl_move_today"))
            every = m.addAction(t("tl_move_every"))
            got = m.exec(QCursor.pos())
            if got is every:
                self._apply_move(coll, it["id"], fields, msg)
            elif got is only:
                self._move_routine_today(it, td, fields, msg)
            return

        dflt = 30 if coll == "tasks" else 60
        fields = {"time": hhmm(a), "end": end}
        if not it.get("end") and b - a == dflt:          # süresi hiç yazılmamıştı: öyle kalsın
            fields["end"] = None
        self._apply_move(coll, it["id"], fields, msg)

    def _apply_move(self, coll, iid, fields, msg):
        s = self.store
        old = {k: (s.get(coll, iid) or {}).get(k) for k in fields}
        s.update(coll, iid, **fields)
        self.win.toast(msg, t("undo"), lambda: s.update(coll, iid, **old))

    def _move_routine_today(self, r, td, fields, msg):
        """Tekrarlayan program kaydı yalnızca bugün kayar: bugün atlanır, yerine tek günlük kopya açılır."""
        s, iso = self.store, td.isoformat()
        old_skip = list(r.get("skip") or [])
        s.update("routine", r["id"], skip=old_skip + [iso])
        keep = {k: v for k, v in r.items() if k not in ("id", "created", "skip", "days", "from", "until")}
        cp = s.add("routine", keep | fields | {"days": [td.weekday()], "from": iso, "until": iso})

        def undo():
            s.delete("routine", cp["id"])
            s.update("routine", r["id"], skip=old_skip)
        self.win.toast(msg, t("undo"), undo)

    def _blocks_for(self, s, td):
        from ..desk_widget import today_agenda
        from .schedule import kind_of, KINDS
        show_place = bool(prefs.get("show_place", True))
        blocks, allday = [], []
        for a in today_agenda(s, td):
            it, coll = a["item"], a["coll"]
            start = a["start"] or (it.get("time") if coll == "exams" else "")
            st = to_min(start)
            if st is None:
                allday.append(a)
                continue
            en = to_min(a["end"])
            if en is None or en <= st:
                en = st + (30 if coll == "tasks" else 60)
            if coll == "routine":
                kind = kind_of(it.get("category"), it) or ("sport" if self._is_sport_routine(it) else "other")
                imp = bool(it.get("important"))
                sub = (it.get("place") or "") if show_place else ""
            elif coll == "tasks":
                kind = it.get("kind") if it.get("kind") in KINDS else "task"
                imp = it.get("priority") == "high"
                sub = t("cat_" + (it.get("category") or "personal"))
            elif coll == "events":
                kind, imp, sub = "meeting", bool(it.get("important")), a["sub"]
            else:
                kind, imp, sub = "lesson", it.get("score") in (None, ""), t("exam")
            blocks.append(dict(start=st, end=min(en, 24 * 60), title=a["title"], sub=sub, kind=kind, important=imp,
                               coll=coll, item=it))
        blocks.sort(key=lambda b: b["start"])
        return blocks, allday

    def _fill_day(self, s, td):
        win = self.win
        blocks, allday = self._blocks_for(s, td)
        self._blocks = blocks
        now = self._now_min()
        self.tl.set_items(blocks, now)
        if self._tl_day != td:                       # ilk açılış / gün değişti: şimdiye kaydır
            self._tl_day = td
            QTimer.singleShot(0, self._scroll_now)
        self._fill_now(now)
        # yan liste: tüm gün kayıtları, saatsiz / geciken / tarihsiz işler (odak işler şeritte, tekrar etmez)
        clear_layout(self.side_v)
        key = td.isoformat()
        opens = [x for x in s.open_tasks() if x.get("focus") != key]
        untimed = [x for x in opens if parse_date(x.get("due")) == td and not x.get("time")]
        overdue = [x for x in opens if parse_date(x.get("due")) and parse_date(x.get("due")) < td]
        undated = [x for x in opens if not parse_date(x.get("due"))]
        first = [True]

        def section(text):
            self.side_v.addWidget(_section(text, 0 if first[0] else 12))
            first[0] = False

        if allday:
            section(t("td_all_day"))
            for a in allday:
                r = Row(a["title"], a["sub"], icon=KIND_ICON.get("exam" if a["coll"] == "exams" else "event"))
                self.side_v.addWidget(bind_row(win, r, a["coll"], a["item"]))
        for title, lst, lim in ((t("td_untimed"), untimed, None), (t("td_overdue"), overdue, None),
                                (t("undated"), undated, UNDATED_MAX)):
            if not lst:
                continue
            section(title)
            for tk in lst[:lim] if lim else lst:
                self.side_v.addWidget(task_row(win, tk, today_badge=False))
            if lim and len(lst) > lim:
                e = QLabel(t("and_more", n=len(lst) - lim))
                e.setObjectName("Empty")
                self.side_v.addWidget(e)
        if untimed or undated or overdue:
            hint = QLabel(t("td_drop_hint"))
            hint.setObjectName("Empty")
            hint.setWordWrap(True)
            hint.setContentsMargins(6, 12, 0, 0)
            self.side_v.addWidget(hint)
        elif not allday:
            e = QLabel(t("td_no_untimed"))
            e.setObjectName("Empty")
            e.setWordWrap(True)
            self.side_v.addWidget(e)
        self.side_v.addStretch(1)
        done_today = [x for x in s.all("tasks") if x.get("done") and day_of(x.get("done_at")) == td]
        bits = [t("td_day_sub", b=len(blocks), n=len(untimed))]
        if overdue:
            bits.append(t("n_overdue", n=len(overdue)))
        if done_today:
            bits.append(t("n_done_today", n=len(done_today)))
        self.c_day.set_sub(" · ".join(bits))

    # ------------------------------------------------------------ yaklaşanlar
    def _toggle_dead(self):
        self._dead_all = not self._dead_all
        self._fill_dead(self.store, day_today())

    def _fill_dead(self, s, td):
        self.c_dead.clear()
        days = int(prefs.get("deadline_days", 14))
        dl = [d for d in s.deadlines(days) if not (d["coll"] == "tasks" and d["date"] <= td)]
        show = dl if self._dead_all else dl[:DEAD_MAX]
        we = week_start(td) + timedelta(days=6)
        cur = None
        for d in show:
            g = "this" if d["date"] <= we else "next" if d["date"] <= we + timedelta(days=7) else "later"
            if g != cur:
                self.c_dead.add(_section(t("td_wk_" + g), 4 if cur is None else 10))
                cur = g
            self.c_dead.add(deadline_row(self.win, d))
        if not dl:
            self.c_dead.empty(t("no_deadlines", n=days))
        self.dead_more.setVisible(len(dl) > DEAD_MAX)
        self.dead_more.setText(t("td_less") if self._dead_all else t("td_all", n=len(dl)))
        self.c_dead.set_sub(t("next_n_days", n=days))

    # ------------------------------------------------------------ antrenman + beslenme
    def _open_food(self):
        self.win.show_page("sport")
        pg = self.win.pages["sport"]
        if hasattr(pg, "_tab"):
            pg._tab("food")

    def _sport_session(self, i):
        """Plakaya / çipe tıklandı: o günün spor alışkanlığı işaretlenir (tam → yarım → boş); ileri tarih yok sayılır."""
        from .. import habits_core as hc
        d = self._sport_dates[i] if 0 <= i < len(self._sport_dates) else None
        if d is None or d > day_today():
            return
        if self._sport_habit is None:
            self.win.show_page("sport")
            return
        hc.cycle(self.store, self._sport_habit, d)

    def _sport_empty(self):
        if not self.d_sport.sessions:          # plan yok: programa git (spor saati eklemek için)
            self.win.show_page("schedule")

    @staticmethod
    def _is_sport_routine(r):
        return (r.get("category") == "sport" or r.get("kind") == "sport"
                or str(r.get("title") or "").strip().lower().startswith("antrenman"))

    def _fill_sport(self, s, td):
        """Halter: bu haftanın programdaki spor saatleri (gün başına bir seans) plaka çifti olur. Plan yoksa spor
        alışkanlığının haftalık hedefi kadar adsız plaka; o da yoksa boş bar. Plan dışı yapılan günler = extra."""
        from .. import habits_core as hc
        ws = week_start(td)
        h = next((x for x in hc.active(s, td) if hc.is_sport(x) and not hc.is_quit(x)), None)
        self._sport_habit = h
        sdays = s.sport_days(ws, ws + timedelta(days=6))
        days = [ws + timedelta(days=i) for i in range(7)]

        def val(d):
            if d in sdays:
                return 1.0
            return float((hc.state(h, d, s) or 0) if h else 0)

        names, short = WEEKDAYS_LONG(), WEEKDAYS_SHORT()
        status = {"done": t("dial_s_done"), "half": t("dial_s_half"), "missed": t("dial_s_missed"),
                  "next": t("dial_s_next"), "future": t("dial_s_future")}

        def state(d, v, is_next):
            if v >= 1:
                return "done"
            if v > 0:
                return "half"
            if is_next:
                return "next"
            return "missed" if d < td else "future"

        plan = []
        for d in days:
            rs = [r for r in s.routine_for(d) if self._is_sport_routine(r)]
            if rs:
                plan.append((d, rs[0]))
        sessions, dates = [], []
        if plan:
            nxt = next((d for d, _r in plan if d >= td and val(d) < 1), None)
            for d, r in plan:
                v = val(d)
                st = state(d, v, d == nxt)
                when = " · ".join(x for x in (names[d.weekday()] + (" " + t("dial_s_today") if d == td else ""),
                                              r.get("start") or "", r.get("title") or "") if x)
                sessions.append(dict(label=short[d.weekday()], value=v, state=st, title=r.get("title") or "",
                                     start=r.get("start") or "", today=d == td, tip=when + chr(10) + status[st]))
                dates.append(d)
            planned = {d for d, _r in plan}
            extra = sum(val(d) for d in days if d not in planned and d <= td)
            total = len(plan)
        else:
            goal = int(round(hc.rules(h)[0])) if h else 0
            goal = max(0, min(7, goal))
            done = [d for d in days if d <= td and val(d) > 0]
            for k in range(goal):
                if k < len(done):
                    d = done[k]
                    v = val(d)
                    st = state(d, v, False)
                    sessions.append(dict(label=short[d.weekday()], value=v, state=st, title="", start="",
                                         today=d == td, tip=names[d.weekday()] + chr(10) + status[st]))
                    dates.append(d)
                else:
                    first = k == len(done)
                    today_free = td not in done
                    sessions.append(dict(label="", value=0.0, state="next" if first else "future", title="",
                                         start="", today=False,
                                         tip=t("dial_s_slot", n=k + 1, g=goal) + chr(10) +
                                         (t("dial_s_slot_click") if first and today_free else "")))
                    dates.append(td if first and today_free else None)
            extra = sum(val(d) for d in done[goal:])
            total = goal
        self._sport_dates = dates
        n = sum(x["value"] for x in sessions)
        ntxt = fmt_num(n, 1) if n % 1 else str(int(n))
        # kaldırılan toplam ağırlık ("2,7 t kaldırdın") kullanıcı istemedi: ortada yalnızca "1/2"
        sub = ""
        if total:
            text = f"{ntxt}/{total}"
            tip = t("dial_sport_tip") if plan else t("dial_sport_tip_goal")
        else:
            text, tip = "—", t("dial_sport_tip_empty")
            sub = t("dial_no_plan")
        if extra:
            tip += chr(10) + t("dial_extra", n=fmt_num(extra, 1) if extra % 1 else int(extra))
        self.d_sport.set(sessions, text, sub, extra=extra)
        self.d_sport.set_tip(tip)
        self.c_sport.set_sub(t("dial_goal_done") if total and n >= total else t("dial_workouts"))
        # çipler: gün · program adı (tıkla = işaretle), plan dışı "+1"
        clear_layout(self.chips)
        for i, ss in enumerate(sessions):
            if not ss["label"]:
                continue
            day = (t("today") + (" " + ss["start"] if ss["start"] else "")) if ss.get("today") and ss["state"] != "done" \
                else ss["label"]
            title = ss["title"] if len(ss["title"]) <= 16 else ss["title"][:15] + "…"
            b = QPushButton(day + (" · " + title if title else ""))
            b.setObjectName("SmallPill")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.setIcon(plate_icon(ss["state"], ss["value"]))
            b.setToolTip(ss["tip"])
            b.clicked.connect(lambda _=False, k=i: self._sport_session(k))
            self.chips.addWidget(b)
        if extra:
            b = QLabel(t("bb_extra_chip", n=fmt_num(extra, 1) if extra % 1 else int(extra)))
            b.setObjectName("StatGood")
            b.setContentsMargins(6, 0, 0, 0)
            self.chips.addWidget(b)
        self.chips_w.setVisible(self.chips.count() > 0)

    def _fill_food(self, s, td):
        meals = [m for m in s.all("meals") if parse_date(m.get("date")) == td]
        tot = {k: sum(float(m.get(k) or 0) for m in meals) for k in ("kcal", "protein", "carbs", "fat")}
        gk = float(prefs.get("goal_kcal") or 2400)
        parts = [(tot["protein"] * 4 / gk, MACRO_COLORS["protein"]), (tot["carbs"] * 4 / gk, MACRO_COLORS["carbs"]),
                 (tot["fat"] * 9 / gk, MACRO_COLORS["fat"])]
        self.d_food.set(parts, f"%{int(round(tot['kcal'] / gk * 100))}", "")
        self.macros.set([(t("macro_" + k), tot[k], float(prefs.get("goal_" + k) or 0), MACRO_COLORS[k])
                         for k in ("protein", "carbs", "fat")])
        self.c_food.set_sub(f"{int(round(tot['kcal']))} " + t("dial_kcal_of", g=int(gk)))
        self.d_food.setToolTip(chr(10).join(
            [t("dial_food_tip")] + [t("dial_macro_line", m=t("macro_" + k), v=int(round(tot[k])),
                                      g=int(float(prefs.get("goal_" + k) or 0)))
                                    for k in ("protein", "carbs", "fat")]))

    # ------------------------------------------------------------ takvim
    def _cal_shift(self, k):
        y, m = self.cal.year, self.cal.month + k
        if m < 1:
            y, m = y - 1, 12
        elif m > 12:
            y, m = y + 1, 1
        self.cal.set_month(y, m)
        self._fill_cal()

    def _cal_today(self):
        td = day_today()
        self.cal_sel = None
        self.cal.set_selected(None)
        self.cal.set_month(td.year, td.month)
        self._fill_cal()

    def _cal_click(self, d):
        self.cal_sel = None if d == self.cal_sel else d
        if d.month != self.cal.month or d.year != self.cal.year:
            self.cal.set_month(d.year, d.month)
        self.cal.set_selected(self.cal_sel)
        self._fill_cal()

    def _cal_new_task(self):
        d = self.cal_sel or day_today()
        edit_item(self.win, "tasks", preset={"due": d.isoformat()})

    def _fill_cal(self):
        s, win, td = self.store, self.win, day_today()
        cal, c = self.cal, self.c_cal
        a, b = cal.visible_range()
        items = s.items_between(a, b)
        marks = {}
        for d, lst in items.items():
            roles = {DOT_ROLE.get(x["kind"], "text2") for x in lst}
            marks[d] = [r for r in DOT_ORDER if r in roles]
        cal.set_marks(marks)
        c.title_lbl.setText(fmt_month(cal.year, cal.month))
        self.cal_today_btn.setVisible((cal.year, cal.month) != (td.year, td.month) or self.cal_sel is not None)
        c.clear()
        sel = self.cal_sel
        if sel is None:
            n = sum(len(v) for d, v in items.items() if d.month == cal.month and d.year == cal.year)
            c.set_sub(t("cal_hint", n=n) if n else t("cal_hint_empty"))
            return
        lst = items.get(sel, [])
        c.set_sub(fmt_long_date(sel) + (f" · {t('n_items', n=len(lst))}" if lst else ""))
        for x in lst:
            sub = [t("cat_" + x["category"])]
            kind = x["kind"]
            if kind.startswith("debt_"):
                sub.append(t("dir_" + kind[5:]) + " · " + fmt_money(x["sub"]))
            elif kind == "birthday":
                sub.append(t("birthday"))
            elif kind == "exam":
                sub.append(t("exam"))
            elif x["sub"]:
                sub.append(str(x["sub"]))
            r = Row(x["title"], " · ".join(sub), icon=KIND_ICON.get(kind) or CAT_ICON.get(x["category"], "flag"),
                    icon_role=DOT_ROLE.get(kind, "text2") if kind in ("exam", "workout") else "text2")
            item = s.get(x["coll"], x["id"])
            c.add(bind_row(win, r, x["coll"], item) if item is not None else r)
        if not lst:
            c.empty(t("cal_empty"))

    def _shut_not_today(self):
        prefs.set("last_shutdown", day_today().isoformat())
        self.c_shut.hide()

    def _plan_not_today(self):
        prefs.set("last_plan", day_today().isoformat())
        self.c_plan.hide()

    # ------------------------------------------------------------ yenile
    def _fill_week(self, s, td):
        win = self.win
        self.c_week.clear()
        on = bool(prefs.get("show_finance_on_today", False))
        self.c_week.setVisible(on)
        if not on:
            return
        inc, exp = s.month_totals(td.year, td.month)
        self.c_week.add(Row(t("month_income"), value=fmt_money(inc), value_role="good", icon="arrow_down"))
        self.c_week.add(Row(t("month_expense"), value=fmt_money(exp), value_role="bad", icon="arrow_up"))
        owe, owed = s.debt_totals()
        if owe:
            self.c_week.add(Row(t("total_owe"), value=fmt_money(owe), icon="wallet"))
        if owed:
            self.c_week.add(Row(t("total_owed"), value=fmt_money(owed), icon="wallet"))
        for r in self.c_week.findChildren(Row):
            r.clicked.connect(lambda: win.show_page("finance"))

    def _fill_habits(self, s, td):
        from .habits import habit_row
        from .. import habits_core as hc
        self.c_habits.clear()
        habits = sorted(hc.active(s, td), key=lambda h: (h.get("created") or "", h.get("name") or ""))
        tot = 0.0
        sport_on = self.c_sport.isVisibleTo(self)
        for h in habits:
            tot += hc.state(h, td, s) or 0
            if sport_on and h is self._sport_habit:     # antrenman halterde (tıkla = işaretle), satır tekrar etmesin
                continue
            self.c_habits.add(habit_row(self.win, s, h, td, show_cat=False))
        if not habits:
            self.c_habits.empty(t("no_habits"))
        self.c_habits.set_sub(t("habits_today_sub", d=fmt_num(tot, 1) if tot % 1 else int(tot), n=len(habits))
                              if habits else "")
        self.c_habits.setVisible(bool(prefs.get("show_habits_on_today", True)))

    def _fill_pinned(self, s):
        win = self.win
        self.c_pinned.clear()
        pins = [x for x in s.all("notes") if x.get("pinned")]
        pins.sort(key=lambda x: x.get("updated") or "", reverse=True)
        self.c_pinned.setVisible(bool(pins))
        for nt in pins[:6]:
            body = (nt.get("body") or "").strip().replace("\n", "  ·  ")
            r = Row(nt.get("title") or t("untitled"), body[:140], icon="pin")
            r.clicked.connect(lambda nid=nt["id"]: (win.show_page("notes"), win.pages["notes"].open_note(nid)))
            self.c_pinned.add(r)

    def refresh(self):
        s = self.store
        self.c_now.fill()
        now = datetime.now()
        td = day_today()
        name = (prefs.get("name") or "").strip()
        h = now.hour
        greet = t("greet_morning") if 5 <= h < 12 else t("greet_day") if h < 18 else t("greet_evening")
        self.title_lbl.setText(f"{greet}, {name}" if name else greet)
        self.set_sub(fmt_long_date(td) + "   ·   " + t("week_no", n=td.isocalendar()[1]))

        from .shutdown import is_due
        shut = is_due(now)
        evening = shut or now.hour >= int(prefs.get("shutdown_hour", 18) or 18) or now.date() != td
        self.btn_plan.setVisible(not evening)
        self.btn_shut.setVisible(evening)
        self.c_shut.setVisible(shut)
        self.c_plan.setVisible(not shut and bool(prefs.get("morning_plan", True))
                               and prefs.get("last_plan") != td.isoformat())

        self._fill_focus(s, td)
        self._fill_day(s, td)
        self._fill_dead(s, td)
        self.c_sport.setVisible(bool(prefs.get("show_sport_on_today", True)))
        self._fill_sport(s, td)
        self._fill_food(s, td)
        self._fill_habits(s, td)
        self._fill_cal()
        self._fill_week(s, td)
        self._fill_pinned(s)
