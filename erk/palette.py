"""Global arama ve komut paleti (Ctrl+K): sayfalar, eylemler ve tüm kayıtlar tek yerden."""
from PyQt6.QtCore import Qt, QEvent, QTimer
from PyQt6.QtWidgets import QVBoxLayout, QLineEdit, QScrollArea, QWidget, QFrame, QLabel

from . import navmenu
from .components import Row, clear_layout
from .forms import edit_item
from .i18n import t, fmt_day, fmt_money, due_badge
from .store import parse_date
from .widgets import ThemedDialog

_TR_FOLD = str.maketrans({
    "İ": "i", "I": "ı", "Ç": "ç", "Ğ": "ğ", "Ö": "ö", "Ş": "ş", "Ü": "ü",
})
_ASCII_FOLD = str.maketrans({
    "ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u",
})

MAX_RESULTS = 30


def _norm(s: str) -> str:
    return str(s or "").translate(_TR_FOLD).lower()


def _fold(s: str) -> str:
    return _norm(s).translate(_ASCII_FOLD)


def _score(tokens, title: str, extra: str = "", boost: int = 0):
    """Tüm token'lar eşleşirse puan (>= 0), eşleşmezse None. Büyük puan üstte."""
    nt, ne = _norm(title), _norm(extra)
    ft, fe = nt.translate(_ASCII_FOLD), ne.translate(_ASCII_FOLD)
    all_n, all_f = nt + " " + ne, ft + " " + fe
    pts = boost
    for tok, ftok in tokens:
        if tok in nt:
            pts += 60 if nt == tok else 40 if nt.startswith(tok) else 25
        elif ftok in ft:
            pts += 50 if ft == ftok else 35 if ft.startswith(ftok) else 20
        elif tok in all_n:
            pts += 12
        elif ftok in all_f:
            pts += 8
        else:
            return None
    return pts


def _page_items(win):
    out = []
    seen = set()
    for key in navmenu.visible():
        if key == "-" or key in seen:
            continue
        seen.add(key)
        out.append((key, True))
    for key in navmenu.all_keys():
        if key not in seen:
            seen.add(key)
            out.append((key, False))
    items = []
    for key, vis in out:
        lbl = navmenu.label(key)
        ic = navmenu.icon(key)

        def _go(w, k=key):
            if k == "plan":
                w.open_plan()
            else:
                w.show_page(k)

        items.append(dict(
            kind="page", title=lbl, sub=t("pal_page"), icon=ic,
            badges=[(t("pal_page"), None)], extra=key,
            boost=30 if vis else 10, run=_go,
        ))
    items.append(dict(
        kind="page", title=t("sd_open"), sub=t("pal_page"), icon="moon",
        badges=[(t("pal_page"), None)], extra="shutdown kapanis aksam",
        boost=15, run=lambda w: w.open_shutdown(),
    ))
    return items


def _action_items():
    def _backup(w):
        p = w.store.backup_now()
        w.toast(t("bk_now_done", p=p) if p else t("bk_now_local"))

    return [
        dict(kind="action", title=t("qc_title"), sub="Ctrl+N", icon="add",
             badges=[(t("pal_action"), None)], extra="quick add hizli ekle",
             boost=25, run=lambda w: w.quick_command()),
        dict(kind="action", title=t("add_task"), sub=t("pal_action"), icon="box",
             badges=[(t("pal_action"), None)], extra="yeni gorev task",
             boost=20, run=lambda w: edit_item(w, "tasks")),
        dict(kind="action", title=t("new_note"), sub=t("pal_action"), icon="notes",
             badges=[(t("pal_action"), None)], extra="yeni not note",
             boost=20, run=lambda w: w.new_note()),
        dict(kind="action", title=t("preferences"), sub="Ctrl+,", icon="settings",
             badges=[(t("pal_action"), None)], extra="ayarlar secenekler settings",
             boost=18, run=lambda w: w.show_prefs()),
        dict(kind="action", title=t("pal_toggle_theme"), sub=t("theme"), icon="sun",
             badges=[(t("pal_action"), None)], extra="tema karanlik aydinlik dark light",
             boost=16, run=lambda w: w.toggle_theme()),
        dict(kind="action", title=t("desk_tip"), sub=t("pal_action"), icon="widgets",
             badges=[(t("pal_action"), None)], extra="widget masaustu",
             boost=14, run=lambda w: w.set_desk(not (w.desk is not None and w.desk.isVisible()))),
        dict(kind="action", title=t("bk_now"), sub=t("data"), icon="folder_open",
             badges=[(t("pal_action"), None)], extra="yedek backup",
             boost=12, run=_backup),
    ]


def _edit(coll, item):
    return lambda w, c=coll, it=item: edit_item(w, c, w.store.get(c, it["id"]) or it)


def _open_note(nid):
    def _go(w, i=nid):
        w.show_page("notes")
        w.pages["notes"].open_note(i)
    return _go


def _open_course(cid):
    def _go(w, i=cid):
        w.show_page("education")
        w.pages["education"].show_course(i)
    return _go


def _record_items(store):
    out = []
    courses = {c["id"]: c for c in store.all("courses")}

    for x in store.all("tasks"):
        done = bool(x.get("done"))
        d = parse_date(x.get("due"))
        sub_parts = [t("cat_" + (x.get("category") or "personal"))]
        if d:
            sub_parts.append(fmt_day(d))
        if x.get("note"):
            sub_parts.append((x["note"] or "").splitlines()[0][:50])
        badges = [(t("pal_done"), "good")] if done else ([due_badge(d)] if d else [(t("pal_task"), None)])
        out.append(dict(
            kind="tasks", title=x.get("title") or "", sub=" · ".join(p for p in sub_parts if p),
            icon="box_checked" if done else "box", badges=badges,
            extra=x.get("note") or "", boost=2 if done else 18, run=_edit("tasks", x),
        ))

    for x in store.all("notes"):
        body = (x.get("body") or "").strip().replace("\n", " ")
        out.append(dict(
            kind="notes", title=x.get("title") or t("untitled"), sub=body[:80],
            icon="pin" if x.get("pinned") else "notes", badges=[(t("nav_notes"), None)],
            extra=body, boost=16 if x.get("pinned") else 12, run=_open_note(x["id"]),
        ))

    for x in store.all("courses"):
        sub = " · ".join(p for p in (x.get("code"), x.get("note")) if p)
        out.append(dict(
            kind="courses", title=x.get("name") or "", sub=sub, icon="cat_education",
            badges=[(t("pal_course"), None)], extra=sub, boost=15, run=_open_course(x["id"]),
        ))

    for x in store.all("exams"):
        c = courses.get(x.get("course"), {})
        title = f"{c.get('name', '')} · {x.get('name', '')}".strip(" ·")
        d = parse_date(x.get("date"))
        sub = " · ".join(p for p in (fmt_day(d) if d else "", x.get("note")) if p)
        out.append(dict(
            kind="exams", title=title, sub=sub, icon="cat_education",
            badges=[(t("exam"), "bad" if d and x.get("score") in (None, "") else None)],
            extra=x.get("note") or "", boost=14, run=_edit("exams", x),
        ))

    for x in store.all("projects"):
        d = parse_date(x.get("due"))
        sub = " · ".join(p for p in (fmt_day(d) if d else "", x.get("note")) if p)
        out.append(dict(
            kind="projects", title=x.get("name") or "", sub=sub, icon="folder_open",
            badges=[(t("nav_projects"), None)], extra=x.get("note") or "",
            boost=14 if x.get("status") != "done" else 4, run=_edit("projects", x),
        ))

    for x in store.all("habits"):
        out.append(dict(
            kind="habits", title=x.get("name") or "", sub=x.get("note") or "", icon="check_circle",
            badges=[(t("habit"), None)], extra=x.get("note") or "", boost=13, run=_edit("habits", x),
        ))

    for x in store.all("goals"):
        out.append(dict(
            kind="goals", title=x.get("title") or "", sub=x.get("note") or "", icon="track_changes",
            badges=[(t("nav_goals"), None)], extra=x.get("note") or "",
            boost=12 if not x.get("done") else 4, run=_edit("goals", x),
        ))

    for x in store.all("media"):
        sub = " · ".join(p for p in (x.get("creator"), str(x.get("year") or "")) if p)
        extra = " ".join([sub, " ".join(x.get("genres") or []), x.get("note") or ""])
        out.append(dict(
            kind="media", title=x.get("title") or "", sub=sub, icon="library",
            badges=[(t("nav_library"), None)], extra=extra, boost=11, run=_edit("media", x),
        ))

    for x in store.all("events"):
        d = parse_date(x.get("date"))
        sub = " · ".join(p for p in (fmt_day(d) if d else "", x.get("people"), x.get("place")) if p)
        out.append(dict(
            kind="events", title=x.get("title") or "", sub=sub, icon="group",
            badges=[(t("cat_social"), None)], extra=sub + " " + (x.get("note") or ""),
            boost=10, run=_edit("events", x),
        ))

    for x in store.all("routine"):
        sub = " · ".join(p for p in (x.get("start"), x.get("place")) if p)
        out.append(dict(
            kind="routine", title=x.get("title") or "", sub=sub, icon="schedule_week",
            badges=[(t("nav_schedule"), None)], extra=sub, boost=10, run=_edit("routine", x),
        ))

    for x in store.all("transactions"):
        inc = x.get("kind") == "income"
        d = parse_date(x.get("date"))
        amt = fmt_money(x.get("amount"))
        sub = " · ".join(p for p in (fmt_day(d) if d else "", x.get("note")) if p)
        out.append(dict(
            kind="transactions", title=f"{x.get('category') or t('expense')} · {amt}", sub=sub,
            icon="arrow_down" if inc else "arrow_up", badges=[(t("nav_finance"), None)],
            extra=f"{x.get('note') or ''} {amt}", boost=7, run=_edit("transactions", x),
        ))

    for x in store.all("debts"):
        amt = fmt_money(x.get("amount"))
        sub = " · ".join(p for p in (t("dir_" + (x.get("direction") or "owe")), amt, x.get("note")) if p)
        out.append(dict(
            kind="debts", title=x.get("person") or "", sub=sub, icon="swap",
            badges=[(t("tab_debts"), None)], extra=sub, boost=8 if not x.get("settled") else 2,
            run=_edit("debts", x),
        ))

    for x in store.all("investments"):
        sub = " · ".join(p for p in (x.get("asset"), x.get("kind"), x.get("note")) if p)
        out.append(dict(
            kind="investments", title=x.get("name") or x.get("asset") or "", sub=sub, icon="trending_up",
            badges=[(t("tab_inv"), None)], extra=sub, boost=8, run=_edit("investments", x),
        ))

    for x in store.all("wishlist"):
        sub = " · ".join(p for p in (x.get("category"), fmt_money(x.get("price")) if x.get("price") else "",
                                     x.get("note")) if p)
        out.append(dict(
            kind="wishlist", title=x.get("name") or "", sub=sub, icon="shopping_bag",
            badges=[(t("tab_wish"), None)], extra=sub, boost=7 if not x.get("bought") else 2,
            run=_edit("wishlist", x),
        ))

    for x in store.all("bucket"):
        sub = " · ".join(p for p in (x.get("place"), x.get("note")) if p)
        out.append(dict(
            kind="bucket", title=x.get("title") or "", sub=sub, icon="star",
            badges=[(t("nav_goals"), None)], extra=sub, boost=7, run=_edit("bucket", x),
        ))

    for x in store.all("foods"):
        al = ", ".join(x.get("aliases") or []) if isinstance(x.get("aliases"), list) else str(x.get("aliases") or "")
        out.append(dict(
            kind="foods", title=x.get("name") or "", sub=al or f"{x.get('kcal') or 0} kcal / 100g",
            icon="restaurant", badges=[(t("nav_sport"), None)], extra=al, boost=6, run=_edit("foods", x),
        ))

    for x in store.all("birthdays"):
        out.append(dict(
            kind="birthdays", title=x.get("name") or "", sub=x.get("date") or "", icon="cake",
            badges=[(t("birthday"), None)], extra="", boost=6, run=_edit("birthdays", x),
        ))

    for x in store.all("cv"):
        sub = " · ".join(p for p in (x.get("org"), x.get("when")) if p)
        out.append(dict(
            kind="cv", title=x.get("title") or x.get("org") or "", sub=sub, icon="work_bag",
            badges=[("CV", None)], extra=sub + " " + (x.get("detail") or ""), boost=6, run=_edit("cv", x),
        ))

    return out


def search(store, query: str, win=None, limit: int = MAX_RESULTS):
    """Sayfalar, eylemler ve tüm koleksiyonlarda arar; en iyi `limit` sonucu döndürür."""
    q = (query or "").strip()
    pages = _page_items(win)
    actions = _action_items()
    if not q:
        vis_pages = [p for p in pages if p["boost"] >= 20]
        return (actions[:5] + vis_pages)[:limit]

    tokens = [(_norm(w), _fold(w)) for w in q.split() if w]
    scored = []
    for item in pages + actions + _record_items(store):
        sc = _score(tokens, item["title"], item.get("extra", ""), item.get("boost", 0))
        if sc is not None:
            scored.append((sc, item))
    scored.sort(key=lambda pair: (-pair[0], _norm(pair[1]["title"])))
    return [it for _sc, it in scored[:limit]]


class PaletteDialog(ThemedDialog):
    """Ctrl+K global arama ve komut paleti."""

    def __init__(self, win):
        super().__init__(win, t("pal_title"))
        self.win = win
        self.resize(620, 480)
        v = QVBoxLayout(self)
        v.setContentsMargins(16, 14, 16, 12)
        v.setSpacing(10)

        self.edit = QLineEdit()
        self.edit.setObjectName("Search")
        self.edit.setPlaceholderText(t("pal_ph"))
        self.edit.textChanged.connect(self._update)
        self.edit.installEventFilter(self)
        v.addWidget(self.edit)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.host = QWidget()
        self.list_v = QVBoxLayout(self.host)
        self.list_v.setContentsMargins(0, 0, 0, 0)
        self.list_v.setSpacing(2)
        self.scroll.setWidget(self.host)
        v.addWidget(self.scroll, 1)

        self.hint = QLabel(t("pal_hint"))
        self.hint.setObjectName("Secondary")
        v.addWidget(self.hint)

        self._items = []
        self._rows = []
        self._idx = 0
        self._update("")

    def eventFilter(self, obj, e):
        if obj is self.edit and e.type() == QEvent.Type.KeyPress:
            k = e.key()
            if k == Qt.Key.Key_Down:
                self._move(1)
                return True
            if k == Qt.Key.Key_Up:
                self._move(-1)
                return True
            if k == Qt.Key.Key_PageDown:
                self._move(6)
                return True
            if k == Qt.Key.Key_PageUp:
                self._move(-6)
                return True
            if k in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self._activate()
                return True
            if k == Qt.Key.Key_Escape:
                self.reject()
                return True
        return super().eventFilter(obj, e)

    def _update(self, text):
        clear_layout(self.list_v)
        self._items = search(self.win.store, text, self.win)
        self._rows = []
        self._idx = 0
        for i, it in enumerate(self._items):
            r = Row(it["title"], it.get("sub", ""), icon=it.get("icon"), badges=it.get("badges", ()))
            r.clicked.connect(lambda idx=i: self._activate(idx))
            self.list_v.addWidget(r)
            self._rows.append(r)
        if not self._rows:
            lbl = QLabel(t("no_match"))
            lbl.setObjectName("Empty")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.list_v.addWidget(lbl)
        self.list_v.addStretch(1)
        self._select(0)

    def _select(self, idx):
        if not self._rows:
            self._idx = -1
            return
        self._idx = max(0, min(len(self._rows) - 1, idx))
        for i, r in enumerate(self._rows):
            sel = i == self._idx
            if r.property("sel") != sel:
                r.setProperty("sel", sel)
                r.style().unpolish(r)
                r.style().polish(r)
        self.scroll.ensureWidgetVisible(self._rows[self._idx], 0, 24)

    def _move(self, delta):
        if self._rows:
            self._select((self._idx + delta) % len(self._rows))

    def _activate(self, idx=None):
        i = self._idx if idx is None else idx
        if not (0 <= i < len(self._items)):
            return
        fn = self._items[i]["run"]
        self.accept()
        QTimer.singleShot(0, lambda: fn(self.win))


def open_palette(win):
    d = PaletteDialog(win)
    d.edit.setFocus()
    d.exec()
