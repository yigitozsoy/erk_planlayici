"""Tema: kamug'un Windows 11 (Fluent) + Mica görünümü, koyu ve açık. Başka tema / pencere stili yok.

Yüzen katmanların cam zemini glass.py'de; buradaki kurallar düz (Mica) yüzeyler içindir."""
import re
import weakref

from PyQt6.QtCore import QObject, pyqtSignal, QSize
from PyQt6.QtWidgets import QApplication

from . import icons
from .config import prefs

ACCENTS = {
    "gray": "#c4c4c4",
    "red": "#ff0033",
    "blue": "#3ea6ff",
    "green": "#2ecc71",
    "orange": "#ff8a1f",
    "pink": "#ff4fa3",
    "teal": "#1fc7b6",
}

# Anlam renkleri (gelir/gider, hedefin altı/üstü). Mor/eflatun yok.
GOOD = "#2ba640"
BAD = "#ff4e45"
# köşe yuvarlaklığı: TEK ölçü (kullanıcı "tüm sistem radyusları aynı olsun" dedi, 2026-12-04).
# Kart, düğme, çip, blok, giriş alanı, menü = RADIUS; rozet / ipucu = RADIUS_SM. İnce çubuk, kaydırma çubuğu,
# kaydırıcı tutamağı kendi yüksekliğinin yarısıyla yuvarlak kalır.
RADIUS = 8
RADIUS_SM = 4
# haftalık programda kutu türleri (mor yok): antrenman yeşil, ders mavi, etkinlik turuncu, flow beyaz (ders çalışma,
# proje: kendini geliştirme), yapılacak gri. flow açık temada beyaz görünmez → koyu mürekkep (block_color).
BLOCK_KINDS = {"sport": "#4f9d74", "lesson": "#4f86e0", "meeting": "#e8873a", "flow": "#ececec", "task": "#9aa0a6"}


def block_color(kind, dark=None):
    dark = is_dark() if dark is None else dark
    if kind == "flow" and not dark:
        return "#3c3c3c"
    return BLOCK_KINDS.get(kind, "#9aa0a6")


def _block_kinds_qss(dark):
    out = []
    for k in BLOCK_KINDS:
        hx = block_color(k, dark)
        r, g, b = int(hx[1:3], 16), int(hx[3:5], 16), int(hx[5:7], 16)
        if k == "task":      # yapılacak: dolgu yok, kesikli çerçeve (flow'un açık grisiyle karışmasın)
            out.append(f'#Block[kind="task"] {{ background: transparent; border: 1px dashed rgba({r},{g},{b},0.45);'
                       f' border-radius: {RADIUS}px; }}')
            out.append(f'#Block[kind="task"]:hover {{ background: rgba({r},{g},{b},0.10); }}')
            continue
        a = ("0.16" if k == "flow" else "0.14") if dark else ("0.06" if k == "flow" else "0.10")
        out.append(f'#Block[kind="{k}"] {{ background: rgba({r},{g},{b},{a}); border: 1px solid rgba({r},{g},{b},0.30);'
                   f' border-left: 3px solid {hx}; border-radius: {RADIUS}px; }}')
        out.append(f'#Block[kind="{k}"]:hover {{ background: rgba({r},{g},{b},0.24); }}')
    return chr(10).join(out)
WARN = "#f2a33a"
INFO = "#3ea6ff"


def accent() -> str:
    v = str(prefs.get("accent", "gray") or "gray")
    if re.fullmatch(r"#[0-9a-fA-F]{6}", v):
        return v.lower()
    return ACCENTS.get(v, ACCENTS["gray"])


# kamug'un Mica paletleri (kamug/theme.py "mica" / "mica_light" + EditCard / ToolCard yüzeyleri).
# ctrl*: ince çerçeveli, yarı saydam düğme ve giriş alanları; her zeminin üstünde aynı durur.
PALETTES = {
    "dark": {
        "bg": "#202020",
        "bg2": "#202020",
        "surface": "#333333",
        "surface_hover": "#3d3d3d",
        "card": "#272727",
        "card_hover": "#2e2e2e",
        "text": "#f3f3f3",
        "text2": "#a8a8a8",
        "text3": "#7c7c7c",
        "divider": "rgba(255,255,255,0.07)",
        "stroke": "rgba(255,255,255,0.06)",
        "hover": "rgba(255,255,255,0.06)",
        "pressed": "rgba(255,255,255,0.04)",
        "selected": "rgba(255,255,255,0.09)",
        "ctrl": "rgba(255,255,255,0.055)",
        "ctrl_hover": "rgba(255,255,255,0.095)",
        "ctrl_border": "rgba(255,255,255,0.08)",
        "chip_active_bg": "#f1f1f1",
        "chip_active_fg": "#0f0f0f",
        "input_bg": "#1d1d1d",
        "input_border": "#3a3a3a",
        "button_bg": "#f1f1f1",
        "button_fg": "#0f0f0f",
        "scroll": "rgba(255,255,255,0.22)",
        "track": "#3a3a3a",
    },
    "light": {
        "bg": "#f3f3f3",
        "bg2": "#f3f3f3",
        "surface": "#ededed",
        "surface_hover": "#e3e3e3",
        "card": "#fbfbfb",
        "card_hover": "#f4f4f4",
        "text": "#1b1b1b",
        "text2": "#5d5d5d",
        "text3": "#8a8a8a",
        "divider": "rgba(0,0,0,0.07)",
        "stroke": "rgba(0,0,0,0.06)",
        "hover": "rgba(0,0,0,0.045)",
        "pressed": "rgba(0,0,0,0.025)",
        "selected": "rgba(0,0,0,0.06)",
        "ctrl": "rgba(255,255,255,0.72)",
        "ctrl_hover": "rgba(0,0,0,0.035)",
        "ctrl_border": "rgba(0,0,0,0.08)",
        "chip_active_bg": "#0f0f0f",
        "chip_active_fg": "#ffffff",
        "input_bg": "#ffffff",
        "input_border": "#e1e1e1",
        "button_bg": "#0f0f0f",
        "button_fg": "#ffffff",
        "scroll": "rgba(0,0,0,0.25)",
        "track": "#e2e2e2",
    },
}
# prefs "theme" değeri (adlar kamug ile aynı). tamga başlatıcısı ve eski sürümler başka adlar yazabilir
# (amoled, dark_gray, cream…): açık olanlar mica_light, geri kalan her şey mica sayılır.
THEMES = {"mica": "dark", "mica_light": "light"}
_OLD_LIGHT = {"light", "white", "light_gray", "cream", "ice", "mint"}


def current_theme() -> str:
    v = prefs.get("theme", "mica")
    return v if v in THEMES else "mica_light" if v in _OLD_LIGHT else "mica"


def current_name() -> str:
    """Tema ailesi: "dark" veya "light"."""
    return THEMES[current_theme()]


def is_dark() -> bool:
    return current_name() == "dark"


# Yazı tipi: Windows'un kendi Segoe UI Variable'ı (ClearType ile en net çizilen). Inter denendi, Windows'ta
# bulanık / yayvan durdu, kullanıcı beğenmedi (kaldırıldı). Büyük başlıklar Display kesimiyle.
DISPLAY_FONT = '"Segoe UI Variable Display", "Segoe UI Variable Text", "Segoe UI", sans-serif'


def font_stack() -> str:
    return '"Segoe UI Variable Text", "Segoe UI", "Roboto", sans-serif'


def pal() -> dict:
    return PALETTES[current_name()]


def color(role: str) -> str:
    if role == "accent":
        return accent()
    if role == "white":
        return "#ffffff"
    if role == "good":
        return GOOD
    if role == "bad":
        return BAD
    if role == "warn":
        return WARN
    if role == "info":
        return INFO
    return pal().get(role, role)


def qcolor(role: str):
    """Rol adını (veya #hex / rgba(...) metnini) QColor'a çevirir."""
    from PyQt6.QtGui import QColor
    c = color(role)
    m = re.match(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*([\d.]+))?\s*\)", c)
    if m:
        r, g, b = (int(m.group(i)) for i in (1, 2, 3))
        a = float(m.group(4)) if m.group(4) is not None else 1.0
        return QColor(r, g, b, int(round(a * 255 if a <= 1 else a)))
    return QColor(c)


def tinted_logo(height: int, dpr: float = 1.0, role: str = "text"):
    """Logoyu tema metin rengine boyar (aydınlık temada görünür olsun diye)."""
    from PyQt6.QtGui import QPixmap, QPainter
    from PyQt6.QtCore import Qt
    from .config import asset
    pm = QPixmap(asset("logo.png"))
    if pm.isNull():
        return pm
    pm = pm.scaledToHeight(int(height * dpr), Qt.TransformationMode.SmoothTransformation)
    out = QPixmap(pm.size())
    out.fill(Qt.GlobalColor.transparent)
    p = QPainter(out)
    p.drawPixmap(0, 0, pm)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
    p.fillRect(out.rect(), qcolor(role))
    p.end()
    out.setDevicePixelRatio(dpr)
    return out


def spin_img(kind):
    """Sayı kutusu oku (assets/spin_*.svg); QSS url'si için düz eğik çizgili yol."""
    from .config import asset
    from PyQt6.QtGui import QColor
    tone = "light" if QColor(pal()["bg"]).lightness() > 128 else "dark"
    return asset(f"spin_{kind}_{tone}.svg").replace("\\", "/")


def stylesheet() -> str:
    c = pal()
    dark = current_name() == "dark"
    return f"""
* {{
    font-family: {font_stack()};
    font-size: 13px;
    outline: none;
}}
QMainWindow, #Root, #PageHost, QDialog#ThemedDialog {{
    background: {c['bg']};
    color: {c['text']};
}}
QWidget {{ color: {c['text']}; }}
QToolTip {{
    background: rgba(97,97,97,0.92);
    color: #ffffff;
    border: none;
    padding: 5px 8px;
    border-radius: {RADIUS_SM}px;
    font-size: 12px;
}}
#TitleBar {{ background: {c['bg']}; }}

QToolButton#IconBtn, QPushButton#IconBtn {{
    background: transparent; border: none; border-radius: {RADIUS}px; padding: 0px;
}}
QToolButton#IconBtn:hover, QPushButton#IconBtn:hover {{ background: {c['hover']}; }}
QToolButton#IconBtn:pressed, QPushButton#IconBtn:pressed {{ background: {c['pressed']}; }}
QToolButton#IconBtn:checked {{ background: {c['selected']}; }}
QToolButton#WinBtn {{ background: transparent; border: none; border-radius: 0px; }}
QToolButton#WinBtn:hover {{ background: {c['hover']}; }}
QToolButton#WinClose {{ background: transparent; border: none; border-radius: 0px; }}
QToolButton#WinClose:hover {{ background: #e81123; }}

/* Sol menü: kamug'un yan paneli gibi zeminden ayrı, ince çerçeveli kart */
#Nav {{ background: {c['card']}; border: 1px solid {c['stroke']}; border-radius: {RADIUS}px; }}
#PrefsNav {{ background: {c['card']}; border-right: 1px solid {c['stroke']}; }}
QPushButton#NavItem {{
    background: transparent; color: {c['text']}; border: none; border-radius: {RADIUS}px;
    padding: 0px 12px; height: 34px; text-align: left; font-size: 13px; font-weight: 400;
}}
QPushButton#NavItem:hover {{ background: {c['hover']}; }}
QPushButton#NavItem:checked {{ background: {c['selected']}; font-weight: 600; }}
#NavSection {{ color: {c['text']}; font-size: 15px; font-weight: 600; padding: 4px 12px; }}
#NavFoot {{ color: {c['text3']}; font-size: 11px; padding: 0px 12px; }}

/* Sayfa başlığı */
#PageTitle {{ font-family: {DISPLAY_FONT}; font-size: 22px; font-weight: 600; letter-spacing: -0.2px; color: {c['text']}; }}
#PageSub {{ font-size: 12px; color: {c['text2']}; }}

/* Kartlar */
#Card {{ background: {c['card']}; border: 1px solid {c['stroke']}; border-radius: {RADIUS}px; }}
#Card[drop="true"] {{ border: 1px dashed {c['text2']}; }}
#CardToday {{ background: {c['surface']}; border-radius: {RADIUS}px; }}
#FocusTile {{ background: {c['card_hover']}; border-radius: {RADIUS}px; }}
#NowTitle {{ font-family: {DISPLAY_FONT}; font-size: 19px; font-weight: 600; letter-spacing: -0.2px; color: {c['text']}; }}
#DayDivider {{ background: {c['divider']}; }}
#Reminder {{ background: transparent; border: none; border-radius: {RADIUS}px; }}
#ReminderImportant {{ background: transparent; border: 1px solid rgba(255,78,69,0.6);
    border-left: 4px solid {BAD}; border-radius: {RADIUS}px; }}
#RemindWhen {{ font-size: 12px; color: {c['text2']}; font-weight: 600; }}
#RemindTitle {{ font-size: 15px; font-weight: 700; color: {c['text']}; }}
#RemindTitleBad {{ font-size: 15px; font-weight: 700; color: {BAD if dark else '#d0241b'}; }}
#CardDrop {{ background: {c['surface_hover']}; border: 1px dashed {c['text2']}; border-radius: {RADIUS}px; }}
#CardTitle {{ font-size: 14px; font-weight: 600; color: {c['text']}; }}
#CardSub {{ font-size: 12px; color: {c['text2']}; }}
#Row {{ background: transparent; border-radius: {RADIUS}px; }}
#Row:hover {{ background: {c['hover']}; }}
#Row[sel="true"] {{ background: {c['hover']}; }}
#TermTile {{ background: {c['track']}; border-radius: {RADIUS}px; border: 1px solid transparent; }}
#TermTile:hover {{ background: {c['hover']}; }}
#TermTile[open="true"] {{ background: {c['hover']}; border: 1px solid {c['text3']}; }}
#RowTitle {{ font-size: 13px; color: {c['text']}; }}
#RowTitleDone {{ font-size: 13px; color: {c['text3']}; text-decoration: line-through; }}
#RowSub {{ font-size: 12px; color: {c['text2']}; }}
#RowValue {{ font-size: 13px; font-weight: 600; color: {c['text']}; }}
#Empty {{ color: {c['text3']}; font-size: 12px; padding: 8px 6px; }}
#Block {{ background: {c['bg']}; border: 1px solid {c['divider']}; border-radius: {RADIUS}px; }}
#Block:hover {{ background: {c['hover']}; }}
#BlockImportant {{ background: rgba(255,78,69,{'0.14' if dark else '0.10'}); border: 1px solid rgba(255,78,69,0.55);
    border-left: 3px solid {BAD}; border-radius: {RADIUS}px; }}
#BlockImportant:hover {{ background: rgba(255,78,69,0.22); }}
#BlockTitleImportant {{ font-size: 13px; font-weight: 600; color: {BAD if dark else '#d0241b'}; }}
#BlockTimeImportant {{ font-size: 12px; font-weight: 600; color: {BAD if dark else '#d0241b'}; }}
#CarryRow {{ background: transparent; border-radius: {RADIUS}px; }}
#CarryRowCurrent {{ background: {c['surface']}; border-radius: {RADIUS}px; }}
#ProgFill {{ background: {c['text']}; border-radius: 2px; }}
#ProgTrack {{ background: {c['track']}; border-radius: 2px; }}
QPushButton#CatChip {{ background: {c['surface']}; border: 1px solid transparent; border-radius: {RADIUS}px;
    padding: 0px; min-width: 40px; max-width: 40px; min-height: 34px; max-height: 34px; }}
QPushButton#CatChip:hover {{ background: {c['surface_hover']}; }}
QPushButton#CatChip:checked {{ background: {c['selected']}; border: 1px solid {c['text']}; }}
#Badge {{
    background: {c['surface']}; color: {c['text']}; border-radius: {RADIUS_SM}px;
    padding: 1px 6px; font-size: 11px; font-weight: 600;
}}
#BadgeBad {{ background: rgba(255,78,69,0.18); color: {BAD}; border-radius: {RADIUS_SM}px; padding: 1px 6px;
    font-size: 11px; font-weight: 600; }}
#BadgeWarn {{ background: rgba(242,163,58,0.18); color: {WARN if dark else '#a35f00'}; border-radius: {RADIUS_SM}px; padding: 1px 6px;
    font-size: 11px; font-weight: 600; }}
#BadgeGood {{ background: rgba(43,166,64,0.18); color: {GOOD if dark else '#1e7a30'}; border-radius: {RADIUS_SM}px; padding: 1px 6px;
    font-size: 11px; font-weight: 600; }}
#TimeLbl {{ font-size: 13px; font-weight: 600; color: {c['text']}; font-family: "Segoe UI Variable Display", "Segoe UI"; }}
#ClockBig {{ font-family: {DISPLAY_FONT}; font-size: 46px; font-weight: 600; letter-spacing: -1px; color: {c['text']}; }}
#StatValue {{ font-family: {DISPLAY_FONT}; font-size: 21px; font-weight: 600; letter-spacing: -0.2px; color: {c['text']}; }}
#StatLabel {{ font-size: 12px; color: {c['text2']}; }}
#StatGood {{ font-size: 12px; color: {GOOD}; font-weight: 600; }}
#StatBad {{ font-size: 12px; color: {BAD}; font-weight: 600; }}
#Greeting {{ font-family: {DISPLAY_FONT}; font-size: 26px; font-weight: 600; letter-spacing: -0.3px; color: {c['text']}; }}
#Intention {{ font-size: 18px; font-weight: 600; color: {c['text']}; }}
#TodayIntention {{ font-size: 14px; font-style: italic; color: {c['text2']}; }}

#WishCard {{ background: {c['surface']}; border-radius: {RADIUS}px; }}
#WishCard:hover {{ background: {c['surface_hover']}; }}
#WishName {{ font-size: 13px; font-weight: 600; color: {c['text']}; }}
#WishPrice {{ font-size: 13px; font-weight: 700; color: {c['text']}; }}
QPushButton#WishBtn {{ background: {c['chip_active_bg']}; color: {c['chip_active_fg']}; border: none; border-radius: {RADIUS}px;
    padding: 0px 10px; min-width: 0px; height: 26px; font-size: 12px; font-weight: 600; }}
QPushButton#WishBtnOn {{ background: transparent; color: {c['text2']}; border: 1px solid {c['surface_hover']};
    border-radius: {RADIUS}px; padding: 0px 10px; min-width: 0px; height: 24px; font-size: 12px; }}

QPushButton#PickField {{
    background: {c['ctrl']}; color: {c['text']}; border: 1px solid {c['ctrl_border']};
    border-bottom: 1px solid {c['text3']}; border-radius: {RADIUS}px; padding: 6px 10px; min-height: 20px; text-align: left; font-size: 13px; min-width: 0px;
}}
QPushButton#PickField:hover {{ background: {c['ctrl_hover']}; }}
QPushButton#PickField:focus {{ border-bottom: 2px solid {accent()}; }}
QPushButton#PickField:disabled, QPushButton#PickField[off="true"] {{ color: {c['text3']}; }}
QPushButton#PickTitle {{ background: transparent; color: {c['text']}; border: none; border-radius: {RADIUS}px;
    padding: 4px 8px; font-size: 14px; font-weight: 600; min-width: 0px; text-align: left; }}
QPushButton#PickTitle:hover {{ background: {c['surface']}; }}
#PickPopup {{ background: transparent; border: none; }}
QPushButton#PickChip {{
    background: {c['ctrl']}; color: {c['text']}; border: 1px solid {c['ctrl_border']}; border-radius: {RADIUS}px;
    padding: 0px 8px; min-width: 38px; height: 30px; font-size: 13px;
}}
QPushButton#PickChip:hover {{ background: {c['ctrl_hover']}; }}
QPushButton#PickChip:checked {{ background: {c['chip_active_bg']}; color: {c['chip_active_fg']}; font-weight: 600; }}

QPushButton#Chip {{
    background: {c['ctrl']}; color: {c['text']}; border: 1px solid {c['ctrl_border']};
    border-radius: {RADIUS}px; padding: 6px 12px; font-size: 13px; font-weight: 400;
}}
QPushButton#Chip:hover {{ background: {c['ctrl_hover']}; }}
QPushButton#Chip:checked {{ background: {c['chip_active_bg']}; color: {c['chip_active_fg']}; }}
QPushButton#Pill {{
    background: {c['ctrl']}; color: {c['text']}; border: 1px solid {c['ctrl_border']};
    border-radius: {RADIUS}px; padding: 0px 14px; height: 32px; font-size: 13px; font-weight: 400;
}}
QPushButton#Pill:hover {{ background: {c['ctrl_hover']}; }}
QPushButton#SmallPill {{
    background: {c['ctrl']}; color: {c['text']}; border: 1px solid {c['ctrl_border']};
    border-radius: {RADIUS}px; padding: 0px 12px; height: 28px; font-size: 12px; font-weight: 400;
}}
QPushButton#SmallPill:hover {{ background: {c['ctrl_hover']}; }}
QPushButton#Primary {{
    background: {c['button_bg']}; color: {c['button_fg']}; border: none;
    border-radius: {RADIUS}px; padding: 0px 18px; height: 32px; font-size: 13px; font-weight: 600;
}}
QPushButton#Primary:hover {{ background: {'#d9d9d9' if dark else '#272727'}; }}
QPushButton#Flat {{
    background: transparent; color: {c['text']}; border: none; border-radius: {RADIUS}px;
    padding: 0px 14px; height: 32px; font-weight: 400;
}}
QPushButton#Flat:hover {{ background: {c['hover']}; }}
QPushButton#Danger {{
    background: transparent; color: {BAD}; border: none; border-radius: {RADIUS}px;
    padding: 0px 14px; height: 32px; font-weight: 400;
}}
QPushButton#Danger:hover {{ background: rgba(255,78,69,0.12); }}

#Secondary {{ color: {c['text2']}; font-size: 12px; }}
#SubTitle {{ font-size: 14px; font-weight: 600; color: {c['text']}; padding-top: 6px; }}
#FieldLabel {{ font-size: 12px; color: {c['text2']}; font-weight: 600; }}
#Divider {{ background: {c['divider']}; }}
#Toast {{ background: transparent; }}
#ToastText {{ color: {c['text']}; font-size: 13px; font-weight: 500; }}
QPushButton#ToastBtn {{
    background: transparent; border: none; color: {'#3ea6ff' if dark else '#065fd4'};
    font-weight: 600; padding: 4px 8px; border-radius: {RADIUS}px;
}}
QPushButton#ToastBtn:hover {{ background: {c['hover']}; }}

QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QDateEdit, QTimeEdit {{
    background: {c['ctrl']}; color: {c['text']}; border: 1px solid {c['ctrl_border']};
    border-bottom: 1px solid {c['text3']}; border-radius: {RADIUS}px; padding: 5px 9px; min-height: 20px;
    selection-background-color: #3ea6ff;
}}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus, QDateEdit:focus, QTimeEdit:focus {{
    border-bottom: 2px solid {accent()}; background: {c['input_bg']};
}}
QComboBox:hover {{ background: {c['ctrl_hover']}; }}
QLineEdit:disabled, QDateEdit:disabled, QTimeEdit:disabled {{ color: {c['text3']}; }}
QLineEdit#Search {{ border-radius: {RADIUS}px; padding: 6px 14px; }}
QTimeEdit::up-button, QTimeEdit::down-button {{ width: 0px; border: none; }}
QSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{
    width: 18px; border: none; background: transparent; border-radius: {RADIUS_SM}px;
}}
QSpinBox::up-button:hover, QSpinBox::down-button:hover,
QDoubleSpinBox::up-button:hover, QDoubleSpinBox::down-button:hover {{ background: {c['divider']}; }}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{ image: url("{spin_img('up')}"); width: 12px; height: 11px; }}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{ image: url("{spin_img('down')}"); width: 12px; height: 11px; }}
QDateEdit::drop-down {{ border: none; width: 22px; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{
    background: {c['card']}; color: {c['text']}; border: 1px solid {c['input_border']};
    selection-background-color: {c['surface_hover']}; selection-color: {c['text']}; padding: 4px;
}}
QCalendarWidget QWidget {{ alternate-background-color: {c['surface']}; }}
QCalendarWidget QToolButton {{
    background: transparent; color: {c['text']}; border: none; border-radius: {RADIUS}px; padding: 4px 8px;
    font-weight: 600;
}}
QCalendarWidget QToolButton:hover {{ background: {c['hover']}; }}
QCalendarWidget QMenu {{ background: {c['card']}; }}
QCalendarWidget QSpinBox {{ background: {c['input_bg']}; }}
QCalendarWidget #qt_calendar_navigationbar {{ background: {c['card']}; }}
QCalendarWidget QAbstractItemView:enabled {{
    background: {c['card']}; color: {c['text']};
    selection-background-color: {c['chip_active_bg']}; selection-color: {c['chip_active_fg']};
}}
QCalendarWidget QAbstractItemView:disabled {{ color: {c['text3']}; }}

QPlainTextEdit#NoteBody, QTextEdit#NoteBody {{
    background: transparent; color: {c['text']}; border: none; font-size: 14px;
    selection-background-color: #3ea6ff;
}}
QLineEdit#NoteTitleEdit {{
    background: transparent; border: none; font-size: 22px; font-weight: 700; padding: 0px;
}}
QPlainTextEdit {{
    background: {c['input_bg']}; color: {c['text']}; border: 1px solid {c['input_border']}; border-radius: {RADIUS}px;
    padding: 4px; selection-background-color: #3ea6ff;
}}

QSlider::groove:horizontal {{ height: 4px; background: {c['surface_hover']}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {accent()}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {accent()}; width: 14px; height: 14px; margin: -5px 0; border-radius: 7px; }}

QScrollBar:vertical {{ background: transparent; width: 8px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {c['scroll']}; border-radius: 2px; min-height: 30px; margin: 2px; }}
QScrollBar::handle:vertical:hover {{ background: {c['text3']}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QScrollBar:horizontal {{ background: transparent; height: 8px; }}
QScrollBar::handle:horizontal {{ background: {c['scroll']}; border-radius: 2px; min-width: 30px; margin: 2px; }}

QMenu {{
    background: {c['card']}; color: {c['text']}; border: 1px solid {c['input_border']};
    border-radius: {RADIUS}px; padding: 4px 0px;
}}
QMenu#GlassMenu {{ background: transparent; border: none; padding: 5px 1px; }}
QMenu::item {{ padding: 7px 30px 7px 12px; margin: 0px 4px; border-radius: {RADIUS_SM}px; font-size: 13px; }}
QMenu::item:selected {{ background: {c['selected']}; }}
QMenu::item:disabled {{ color: {c['text3']}; }}
QMenu::separator {{ height: 1px; background: {c['divider']}; margin: 4px 0px; }}
QMenu::icon {{ padding-left: 12px; }}
QMenu::indicator {{ width: 0px; }}

QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QMessageBox {{ background: {c['bg']}; }}
QDialog#GlassDialog {{ background: transparent; }}
QDialog QPushButton {{
    background: {c['ctrl']}; color: {c['text']}; border: 1px solid {c['ctrl_border']}; border-radius: {RADIUS}px;
    padding: 6px 15px; font-weight: 400; min-width: 64px;
}}
QDialog QPushButton:hover {{ background: {c['ctrl_hover']}; }}
QDialog QPushButton#Chip {{ min-width: 0px; padding: 6px 10px; }}
""" + _block_kinds_qss(dark)


class ThemeManager(QObject):
    changed = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self._bindings = []  # (weakref(widget), callable)

    def apply(self, name: str = None):
        """name: "dark" / "light" (ya da "mica" / "mica_light"); boşsa kayıtlı tema yeniden uygulanır."""
        name = {"dark": "mica", "light": "mica_light"}.get(name, name)
        if name in THEMES:
            prefs.set("theme", name)
            prefs.set(THEMES[name] + "_variant", name)
        app = QApplication.instance()
        if app:
            app.setStyleSheet(stylesheet())
        alive = []
        for ref, fn in self._bindings:
            w = ref()
            if w is None:
                continue
            try:
                fn(w)
                alive.append((ref, fn))
            except RuntimeError:
                pass
        self._bindings = alive
        self.changed.emit(current_name())

    def bind(self, widget, fn):
        """Tema her değiştiğinde fn(widget) çağrılır (ilk çağrı hemen yapılır)."""
        self._bindings.append((weakref.ref(widget), fn))
        fn(widget)

    def icon(self, button, name: str, role: str = "text", size: int = 20):
        """Butona temaya duyarlı ikon atar; tekrar çağrılırsa ikonu günceller."""
        button._ticon = (name, role, size)

        def _apply(b):
            n, r, s = b._ticon
            b.setIcon(icons.icon(n, color(r), s))
            b.setIconSize(QSize(s, s))

        if getattr(button, "_tbound", False):
            _apply(button)
        else:
            button._tbound = True
            self.bind(button, _apply)


theme = ThemeManager()
