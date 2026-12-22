"""Duman testi: ekran görüntüleri (en son)."""
import os


from smoke_base import step, _pump


@step("ekran görüntüleri")
def _shots(ctx):
    shots, win, app = ctx["shots"], ctx["win"], ctx["app"]
    if not shots:
        return
    from erk.theme import theme
    win.toast_w.hide()
    for th in ("dark", "light"):
        theme.apply(th)
        for key in win.pages:
            win.show_page(key)
            _pump(app, 6)
            win.grab().save(os.path.join(shots, f"{th}_{key}.png"))
    theme.apply("dark")
    from erk.forms import FormDialog
    d = FormDialog(win, ctx["store"], "exams", ctx["store"].all("exams")[1])
    d.show()
    _pump(app, 6)
    d.grab().save(os.path.join(shots, "form_exam.png"))
    d.close()
    d = FormDialog(win, ctx["store"], "routine", ctx["store"].all("routine")[0])
    d.show()
    _pump(app, 6)
    d.grab().save(os.path.join(shots, "form_routine.png"))
    d.close()


@step("cam: menü + alt menü, bilgi şeridi, Ctrl+K / Ctrl+N, eski tema adları mica'ya düşer")
def _glass(ctx):
    from erk.config import prefs
    from erk.glass import Menu
    from erk.palette import PaletteDialog
    from erk.quick_ui import QuickDialog
    from erk.theme import theme, current_theme
    win, app, shots = ctx["win"], ctx["app"], ctx["shots"]

    def shot(w, name):
        if shots:
            out = win.grab()
            from PyQt6.QtGui import QPainter
            p = QPainter(out)
            p.drawPixmap(w.mapToGlobal(w.rect().topLeft()) - win.mapToGlobal(win.rect().topLeft()), w.grab())
            p.end()
            out.save(os.path.join(shots, name + ".png"))
    win.show_page("today")
    for th in ("dark", "light"):
        theme.apply(th)
        _pump(app, 4)
        m = Menu(win)
        for i in range(6):
            m.addAction(f"Seçenek {i + 1}")
        sub = m.addMenu("Alt menü")
        sub.addAction("İç seçenek")
        assert isinstance(sub, Menu) and sub.menuAction() in m.actions()
        m.popup(win.mapToGlobal(win.rect().center()))
        _pump(app)
        assert m._glass is not None and m._glass.width() >= m.width()
        px = m._glass.pixelColor(0, 0)
        assert px.alpha() < 128, "köşe saydam değil"
        shot(m, f"glass_menu_{th}")
        m.close()
        for cls, name in ((PaletteDialog, "palette"), (QuickDialog, "quick")):
            d = cls(win)
            d.show()
            _pump(app)
            assert d._glass is not None
            shot(d, f"glass_{name}_{th}")
            d.close()
        win.toast("Kaydedildi", "Geri al", lambda: None)
        _pump(app)
        assert win.toast_w._glass is not None and win.toast_w._live.isActive()
        shot(win.toast_w, f"glass_toast_{th}")
        win.toast_w.hide()
        assert not win.toast_w._live.isActive()
    for old, new in (("amoled", "mica"), ("dark_gray", "mica"), ("cream", "mica_light"), ("yok", "mica")):
        prefs.set("theme", old)       # tamga başlatıcısı ya da eski sürüm yazmış olabilir
        assert current_theme() == new, old
    theme.apply("dark")
