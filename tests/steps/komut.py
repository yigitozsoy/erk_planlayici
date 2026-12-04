"""Duman testi: komut satırı kapısı (cli.run) ve besin kütüphanesi (nutrition)."""
import json
import os

from smoke_base import step, _pump


@step("komut satırı: besin kütüphanesi, gramla öğün (yarım öğün yazmaz), day özeti, list / add / set / del, alışkanlık")
def _cli(ctx):
    from erk import cli, nutrition as nu
    from erk.config import day_today
    from erk.components import Row
    win, app, store = ctx["win"], ctx["app"], ctx["store"]
    td = day_today()

    def ok(*argv):
        code, out = cli.run(store, list(argv))
        assert code == 0, (argv, out)
        return out

    def bad(*argv):
        code, out = cli.run(store, list(argv))
        assert code != 0 and out.startswith("hata"), (argv, out)
        return out

    assert "meal" in ok("help")
    ok("food", "add", "GIZLI Pirinç (çiğ)", "kcal=360", "protein=7", "carbs=79", "fat=0,6", "aliases=gizlipirinç,baldo")
    ok("food", "add", "GIZLI Protein tozu", "kcal=380", "protein=78", "carbs=8", "fat=5", "unit=ölçek", "unit_g=30")
    bad("food", "add", "GIZLI Pirinç (çiğ)", "kcal=1", "protein=1", "carbs=1", "fat=1")       # aynısı var
    bad("food", "add", "GIZLI eksik", "kcal=1")                                                 # makro eksik
    rice = nu.find_food(store, "baldo")[0]
    powder = nu.find_food(store, "gizli protein")[0]
    assert rice and powder and rice["fat"] == 0.6
    # miktar: gram, birimli, birimsiz küçük sayı = birim
    assert nu.parse_amount("200", rice) == (200.0, "200 g")
    assert nu.parse_amount("2 ölçek", powder)[0] == 60 and nu.parse_amount("2", powder)[0] == 60
    assert nu.parse_amount("45g", powder)[0] == 45
    try:
        nu.parse_amount("2 kase", rice)
        raise AssertionError("tanınmayan birim kabul edildi")
    except ValueError:
        pass
    n0 = len(store.meals_on(td))
    out = bad("meal", "baldo:200", "yok_boyle_besin:100")          # biri bilinmiyorsa hiçbiri yazılmaz
    assert "kütüphanede yok" in out and len(store.meals_on(td)) == n0
    out = ok("meal", "baldo:200", "GIZLI protein tozu:2 ölçek")
    assert "720 kcal" in out and "228 kcal" in out and "gün:" in out, out
    added = store.meals_on(td)[n0:]
    assert [m["grams"] for m in added] == [200.0, 60.0] and added[0]["food"] == rice["id"]
    assert ok("meal", "baldo 100", "--date", "dün").startswith("+ ")
    assert any(m.get("grams") == 100.0 for m in store.meals_on(td.fromordinal(td.toordinal() - 1)))
    day = ok("day")
    assert day.startswith("# " + td.isoformat()) and "GIZLI Pirinç" in day
    # genel komutlar
    out = ok("add", "tasks", "title=GIZLI cli görevi", "due=yarın", "category=education")
    tid = json.loads(out[2:])["id"]
    assert store.get("tasks", tid)["due"] == td.fromordinal(td.toordinal() + 1).isoformat()
    ok("set", "tasks", "GIZLI cli görevi", "priority=high")
    assert store.get("tasks", tid)["priority"] == "high"
    lst = ok("list", "tasks", "--q", "GIZLI cli", "--fields", "title,priority")
    assert json.loads(lst) == {"id": tid, "title": "GIZLI cli görevi", "priority": "high"}
    ok("del", "tasks", tid)
    assert store.get("tasks", tid) is None
    bad("list", "yok_boyle")
    bad("add", "sleep", "date=31.02.2026")
    # etkinlikte kişiler metin kalır (liste yazılırsa Bugün'ün Gün kartı çöküyordu)
    eid = json.loads(ok("add", "events", "title=GIZLI cli etkinlik", "date=bugün", "time=21:00",
                        "people=Emre, Can")[2:])["id"]
    assert store.get("events", eid)["people"] == "Emre, Can"
    from erk.desk_widget import today_agenda
    assert any(a.get("title") == "GIZLI cli etkinlik" for a in today_agenda(store, td))
    store.get("events", eid)["people"] = ["Emre"]          # eski kayıt: yüklemede metne çevrilir
    store._dirty = True
    store.flush()
    from erk.store import Store
    assert Store(store.path).get("events", eid)["people"] == "Emre"
    ok("del", "events", eid)
    # alışkanlık
    h = store.add("habits", {"name": "GIZLI cli alışkanlık", "goal": 7})
    assert "tam" in ok("habit", "gizli cli alış")
    assert "yarım" in ok("habit", "GIZLI cli alışkanlık", "--half")
    assert "boş" in ok("habit", "GIZLI cli alışkanlık", "--off")
    # çalışan uygulamanın sunucu yanıtı (tek satır JSON)
    r = json.loads(cli.handle_request(store, json.dumps({"cli": ["food", "list", "gizli"]}).encode()).decode())
    assert r["code"] == 0 and "GIZLI Protein tozu" in r["out"]
    r = json.loads(cli.handle_request(store, b"{bozuk").decode())
    assert r["code"] == 1
    # Spor sayfasında besin kütüphanesi kartı
    page = win.pages["sport"]
    win.show_page("sport")
    _pump(app, 4)
    rows = [w.title.text() if hasattr(w, "title") else "" for w in page.c_foods.findChildren(Row)]
    assert len(page.c_foods.findChildren(Row)) >= 2, rows
    if ctx["shots"]:
        page.ensureWidgetVisible(page.c_foods)
        _pump(app, 4)
        win.grab().save(os.path.join(ctx["shots"], "sport_foods.png"))
    # temizlik
    for m in list(store.all("meals")):
        if m.get("food") in (rice["id"], powder["id"]):
            store.delete("meals", m["id"])
    for f in (rice, powder):
        store.delete("foods", f["id"])
    store.delete("habits", h["id"])


@step("geliştirici konsolu: Shift+\" modu açar, \" açar / kapatır, yazı alanında yazılır, komut / go / geçmiş / tamamlama")
def _console(ctx):
    from PyQt6.QtCore import Qt, QEvent
    from PyQt6.QtGui import QKeyEvent
    from PyQt6.QtWidgets import QLineEdit
    from erk.config import prefs
    win, app, store = ctx["win"], ctx["app"], ctx["store"]
    con, keys = win.console, win.console_keys
    old_mode, old_hist = prefs.get("dev_mode"), list(prefs.get("console_history") or [])
    win.show_page("today")
    win.activateWindow()
    _pump(app)

    def key(shift=False, scan=41, k=Qt.Key.Key_QuoteDbl, text='"'):
        mods = Qt.KeyboardModifier.ShiftModifier if shift else Qt.KeyboardModifier.NoModifier
        return QKeyEvent(QEvent.Type.KeyPress, k, mods, scan, 0, 0, text)

    def settle():
        for _ in range(30):
            _pump(app)
            if con._anim is None or con._anim.state() != con._anim.State.Running:
                break
            import time
            time.sleep(0.01)
        _pump(app)

    prefs.set("dev_mode", False)
    assert not keys.handle(key())                               # mod kapalı: " sayfaya gider, konsol açılmaz
    assert not con.isVisible()
    assert not keys.handle(key(scan=40))                        # başka fiziksel tuş (US ' / ") dokunmaz
    assert keys.handle(key(shift=True, k=Qt.Key.Key_Eacute, text="é"))   # Shift+": mod açık + konsol
    settle()
    assert prefs.get("dev_mode") and con.isVisible() and con.height() > 100
    con.edit.setText("meal ")
    con.edit.setFocus()
    _pump(app)
    if app.focusWidget() is con.edit:                           # komutun içinde " yazılır
        assert not keys.handle(key())
    con.edit.clear()
    _pump(app)
    if app.focusWidget() is con.edit:
        assert keys.handle(key())                               # boş satırda " kapatır
    else:
        con.close_panel()
    settle()
    assert not con.isVisible()
    assert keys.handle(key(scan=0))                             # yapay olay (tarama kodu yok): tuş koduna bakılır
    settle()
    assert con.isVisible()
    # komutlar: cli ile aynı depo, hata kırmızı, tırnak, go, clear
    code, out = con.execute("day")
    assert code == 0 and out.startswith("#")
    code, out = con.execute("add tasks title=\"GIZLI konsol görevi\" due=yarın")
    assert code == 0
    tid = next(x["id"] for x in store.all("tasks") if x.get("title") == "GIZLI konsol görevi")
    assert con.execute("yokboyle")[0] != 0
    assert con.execute("meal \"kapanmamış")[0] == 1
    assert con.execute("go beden") == (0, "sport") and win.current == "sport"
    assert con.execute("go today") == (0, "today")
    assert con.execute("go yokboylesayfa")[0] == 1
    if ctx["shots"]:
        con.execute("list tasks --q GIZLI --fields title,due")
        settle()
        win.grab().save(os.path.join(ctx["shots"], "console.png"))
    con.execute("clear")
    assert con.output_text() == ""
    # geçmiş + tamamlama
    con.edit.setText("lis")
    con._complete()
    assert con.edit.text() == "list "
    con.edit.setText("list hab")
    con._complete()
    assert con.edit.text() == "list habits "
    con.edit.setText("day")
    con._submit()
    assert prefs.get("console_history")[-1] == "day"
    # yazı alanındayken " normal yazılır (konsol kapalı, mod açık)
    con.close_panel()
    settle()
    le = QLineEdit(win.pages["today"])
    le.show()
    le.setFocus()
    _pump(app)
    if app.focusWidget() is le:
        assert not keys.handle(key())
    le.deleteLater()
    # Shift+" modu kapatır
    assert keys.handle(key(shift=True))
    settle()
    assert not prefs.get("dev_mode") and not con.isVisible()
    store.delete("tasks", tid)
    prefs.set("dev_mode", old_mode)
    prefs.set("console_history", old_hist)


@step("global arama / komut paleti (Ctrl+K): Türkçe katlama, sayfalar, kayıtlar, klavye seçimi")
def _palette(ctx):
    from PyQt6.QtCore import Qt, QEvent
    from PyQt6.QtGui import QKeyEvent
    from erk import palette
    win, app, store = ctx["win"], ctx["app"], ctx["store"]

    nt = store.add("notes", {"title": "GIZLI Şantiye Notu", "body": "özel arama içeriği", "category": "work",
                             "pinned": False, "updated": "2026-11-28T12:00:00"})
    tk = store.add("tasks", {"title": "GIZLI İzin Dilekçesi", "category": "personal", "done": False})
    cs = store.add("courses", {"name": "GIZLI Isı Transferi", "code": "MAK301", "credits": 5})

    try:
        # boş sorgu: eylemler + görünür sayfalar
        empty = palette.search(store, "", win)
        assert empty and any(x["kind"] == "page" for x in empty) and any(x["kind"] == "action" for x in empty)

        # Türkçe katlama: santiye -> Şantiye, izin -> İzin, isi -> Isı, egitim -> Eğitim
        r_note = palette.search(store, "gizli santiye", win)
        assert r_note and r_note[0]["kind"] == "notes" and "Şantiye" in r_note[0]["title"], r_note
        r_task = palette.search(store, "gizli izin", win)
        assert r_task and r_task[0]["kind"] == "tasks", r_task
        r_course = palette.search(store, "gizli isi", win)
        assert r_course and r_course[0]["kind"] == "courses", r_course
        r_page = palette.search(store, "egitim", win)
        assert any(x["kind"] == "page" for x in r_page), r_page

        # iletişim kutusu: klavye okları + Enter notu açar
        d = palette.PaletteDialog(win)
        d.show()
        _pump(app)
        d.edit.setText("gizli santiye")
        _pump(app)
        assert d._rows and d._idx == 0
        ev_down = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Down, Qt.KeyboardModifier.NoModifier)
        d.eventFilter(d.edit, ev_down)
        assert d._idx == 0   # tek sonuçta döngüde 0 kalır
        d._activate()
        _pump(app, 4)
        assert win.current == "notes" and win.pages["notes"].cur == nt["id"]
        d.deleteLater()

        # ders sonucunu çalıştırmak Eğitim sayfasında dersi açar
        r_course[0]["run"](win)
        _pump(app, 4)
        assert win.current == "education"
    finally:
        store.delete("notes", nt["id"])
        store.delete("tasks", tk["id"])
        store.delete("courses", cs["id"])


@step("sistem tepsisi: menü öğeleri, tercih anahtarı, açıkken kapanmada uygulama yaşar")
def _tray(ctx):
    from erk.config import prefs
    from erk.i18n import t
    win = ctx["win"]
    old = prefs.get("tray_on", True)
    try:
        win.tray._fill_menu()
        labels = [a.text() for a in win.tray.menu.actions() if not a.isSeparator()]
        assert t("tray_open") in labels and t("tray_quit") in labels and t("tray_widget") in labels, labels
        assert any("Ctrl+K" in x for x in labels) and any("Ctrl+N" in x for x in labels), labels
        win.set_tray(False)
        assert prefs.get("tray_on") is False
        win.set_tray(True)
        assert prefs.get("tray_on") is True
    finally:
        win.set_tray(old)
