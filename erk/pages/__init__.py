"""Sayfalar ve sayfalar arası ortak satır yardımcıları."""
from datetime import date, datetime

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QLabel, QLineEdit

from ..config import day_today
from ..components import Row
from ..forms import bind_row, edit_item
from ..i18n import t, due_badge, fmt_day, fmt_money
from ..store import parse_date

CAT_ICON = {"education": "cat_education", "work": "cat_work", "sport": "cat_sport", "social": "group", "finance": "wallet",
            "personal": "person"}
KIND_ICON = {"task": None, "exam": "cat_education", "project": "cat_work", "debt_owe": "wallet", "debt_owed": "wallet",
             "event": "group", "birthday": "cake", "workout": "cat_sport"}


class LazyPages(dict):
    """Sayfalar ilk istendiklerinde kurulur (açılış hızlanır). pages[k] / get / in / for k in pages tüm sayfaları
    bilir; values() / items() yalnızca kurulmuş olanları verir (yenileme, tema … kurulmamışa gerekmez)."""

    def __init__(self, factories, on_build):
        super().__init__()
        self._f = dict(factories)
        self._on_build = on_build

    def _build(self, k):
        page = self._f.pop(k)()
        dict.__setitem__(self, k, page)
        self._on_build(page)
        return page

    def built(self, k):
        return dict.__contains__(self, k)

    def __getitem__(self, k):
        if k in self._f and not dict.__contains__(self, k):
            return self._build(k)
        return dict.__getitem__(self, k)

    def get(self, k, default=None):
        return self[k] if k in self else default

    def __contains__(self, k):
        return dict.__contains__(self, k) or k in self._f

    def __iter__(self):
        return iter(list(dict.keys(self)) + list(self._f))

    def keys(self):
        return list(self)

    def __len__(self):
        return dict.__len__(self) + len(self._f)

    def pop(self, k, *default):
        self._f.pop(k, None)
        return dict.pop(self, k, *default)


def build_pages(store, win, on_build):
    """Sayfa üreticileri. İçe aktarmalar açık yazılı (PyInstaller modülleri ancak böyle görür)."""
    def _today():
        from .today import TodayPage
        return TodayPage(store, win)

    def _schedule():
        from .schedule import SchedulePage
        return SchedulePage(store, win)

    def _habits():
        from .habits import HabitsPage
        return HabitsPage(store, win)

    def _goals():
        from .goals import GoalsPage
        return GoalsPage(store, win)

    def _education():
        from .education import EducationPage
        return EducationPage(store, win)

    def _work():
        from .work import WorkPage
        return WorkPage(store, win)

    def _projects():
        from .projects import ProjectsPage
        return ProjectsPage(store, win)

    def _sport():
        from .sport import SportPage
        return SportPage(store, win)

    def _mind():
        from .mind import MindPage
        return MindPage(store, win)

    def _social():
        from .social import SocialPage
        return SocialPage(store, win)

    def _finance():
        from .finance import FinancePage
        return FinancePage(store, win)

    def _personal():
        from .category import CategoryPage
        return CategoryPage(store, win, "personal")

    def _library():
        from .library import LibraryPage
        return LibraryPage(store, win)

    def _notes():
        from .notes import NotesPage
        return NotesPage(store, win)

    def _plan():
        from .plan import PlanPage
        return PlanPage(store, win)

    def _shutdown():
        from .shutdown import ShutdownPage
        return ShutdownPage(store, win)

    return LazyPages({"today": _today, "schedule": _schedule, "habits": _habits, "goals": _goals, "education": _education, "work": _work, "projects": _projects, "sport": _sport, "mind": _mind, "social": _social, "finance": _finance, "personal": _personal, "library": _library, "notes": _notes, "plan": _plan, "shutdown": _shutdown}, on_build)


def time_lead(text, width=86):
    lbl = QLabel(text)
    lbl.setObjectName("TimeLbl")
    lbl.setFixedWidth(width)
    return lbl


def toggle_task(win, task, done):
    win.store.update("tasks", task["id"], done=done,
                     done_at=datetime.now().isoformat(timespec="seconds") if done else None)
    if done:
        win.toast(t("task_done"), t("undo"),
                  lambda: win.store.update("tasks", task["id"], done=False, done_at=None))


def task_row(win, task, show_cat=True, today_badge=True):
    """today_badge=False: bugünün işinde "Bugün" rozeti çıkmaz (Bugün sayfasında her şey zaten bugün; kırmızı
    yalnızca gecikenlerde kalsın)."""
    d = parse_date(task.get("due"))
    sub = []
    if show_cat:
        sub.append(t("cat_" + (task.get("category") or "personal")))
    if d and task.get("time"):
        sub.append(task["time"])
    if task.get("project"):
        p = win.store.get("projects", task["project"])
        if p:
            sub.insert(0, p.get("name") or "")
    if task.get("note"):
        sub.append(task["note"].splitlines()[0][:60])
    badges = []
    if task.get("focus") == day_today().isoformat() and not task.get("done"):
        badges.append((t("focus"), None))
    if task.get("priority") == "high" and not task.get("done"):
        badges.append((t("prio_high"), "warn"))
    if task.get("repeat") and not task.get("done"):
        from ..quick import repeat_label
        badges.append(("↻ " + repeat_label(task["repeat"], t), None))
    if d and not task.get("done") and (today_badge or d != day_today()):
        badges.append(due_badge(d))
    r = Row(task.get("title", ""), " · ".join(sub), check=bool(task.get("done")), badges=badges)
    r.check_toggled.connect(lambda v: toggle_task(win, task, v))
    extra = []
    if not task.get("done"):
        extra = [(t("move_today"), lambda: win.store.update("tasks", task["id"], due=day_today().isoformat())),
                 (t("move_tomorrow"), lambda: win.store.update(
                     "tasks", task["id"], due=date.fromordinal(day_today().toordinal() + 1).isoformat()))]
        if task.get("category") == "education" and win.store.all("courses"):
            extra.append((t("move_to_exams"), lambda: task_to_exam(win, task)))
        r.drag_data = "tasks:" + task["id"]   # Eğitim'de sınav / ders kartına sürüklenebilir
    return bind_row(win, r, "tasks", task, extra)


def task_to_exam(win, task, course=None, ask=True):
    """Ders görevini (ör. "Fizik I: Vize") Sınavlar'a taşır. ask=False (sürükle-bırak) iken ders ve tür
    başlıktan bulunabildiyse form açmadan taşır; bulunamazsa sınav formu tahminle dolu açılır. Kaydedilince görev
    silinir. Geri al ikisini de geri çevirir."""
    from ..forms import guess_exam
    store = win.store
    if not store.all("courses"):
        return
    g_course, kind = guess_exam(store, task.get("title"))
    course = course or g_course
    data = {"course": course or store.all("courses")[0]["id"], "name": kind or "Vize", "date": task.get("due"),
            "time": task.get("time"), "weight": None, "note": task.get("title", "")}
    before = None
    if not ask and course and kind:
        ex, before = store.add_exam(data)
    else:
        n_before = {e["id"]: dict(e) for e in store.all("exams")}
        ex = edit_item(win, "exams", preset=data)
        if ex is not None:
            before = n_before.get(ex["id"])         # form mevcut sınavla birleştirdiyse
    if ex is None:
        return
    removed = store.delete("tasks", task["id"])
    win.toast(t("moved_to_exams"), t("undo"), lambda: (store.undo_exam(ex, before), store.restore(removed)))


def drop_task_to_exam(win, course=None):
    """Card.accept_drop için: bırakılan görevi sınava çevirir (course verilirse o derse)."""
    def handler(coll, iid):
        task = win.store.get(coll, iid)
        if task is not None:
            task_to_exam(win, task, course=course, ask=False)
    return handler


def deadline_row(win, d, show_cat=True):
    """store.deadlines() kaydı için satır."""
    item = win.store.get(d["coll"], d["id"])
    sub = []
    if show_cat:
        sub.append(t("cat_" + d["category"]))
    kind = d["kind"]
    if kind.startswith("debt_"):
        sub.append(t("dir_" + kind[5:]) + " · " + fmt_money(d["sub"]))
    elif kind == "birthday":
        sub.append(t("birthday"))
    elif kind == "exam":
        sub.append(t("exam"))
    elif d["sub"]:
        sub.append(str(d["sub"]))
    sub.append(fmt_day(d["date"]))
    icon = KIND_ICON.get(kind) or CAT_ICON.get(d["category"], "flag")
    r = Row(d["title"], " · ".join(sub), icon=icon, badges=[due_badge(d["date"])])
    if item is not None:
        if d["coll"] == "tasks":
            r.check_btn = None
            bind_row(win, r, "tasks", item, [(t("mark_done"), lambda: toggle_task(win, item, True))])
        else:
            bind_row(win, r, d["coll"], item)
    return r


def routine_row(win, r_item, now_hm=None):
    st, en = r_item.get("start") or "", r_item.get("end") or ""
    lead = time_lead(f"{st}–{en}" if st and en else st or "—")
    sub = [t("cat_" + (r_item.get("category") or "personal"))]
    if r_item.get("place"):
        sub.append(r_item["place"])
    badges = []
    if now_hm and st and en and st <= now_hm < en:
        badges.append((t("now"), "good"))
    r = Row(r_item.get("title", ""), " · ".join(sub), lead=lead, badges=badges)
    return bind_row(win, r, "routine", r_item)


class QuickTask(QLineEdit):
    """Kart altında "görev ekle" satırı: yaz, Enter."""

    def __init__(self, win, category="personal", due_today=True, placeholder=None):
        super().__init__()
        self.win, self.category, self.due_today = win, category, due_today
        self.setPlaceholderText(placeholder or t("quick_task_ph"))
        self.setObjectName("Search")
        self.returnPressed.connect(self._add)

    def _add(self):
        text = self.text().strip()
        if not text:
            return
        from ..quick import parse_for
        coll, data = parse_for(self.win.store, text, self.category)
        if coll == "tasks" and not data.get("due") and self.due_today:
            data["due"] = day_today().isoformat()
        self.win.store.add(coll, data)
        if coll != "tasks":
            self.win.toast(t("qc_added_" + coll))
        self.clear()


def add_button_for(card, win, coll, preset=None):
    card.add_clicked.connect(lambda: edit_item(win, coll, preset=preset() if callable(preset) else preset))


ALIGN_TOP = Qt.AlignmentFlag.AlignTop
