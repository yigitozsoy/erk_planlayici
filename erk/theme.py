"""Karanlık / aydınlık tema (gamma ile birebir aynı paletler), Qt stil sayfası ve temaya duyarlı ikonlar."""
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
RADIUS = 10
RADIUS_SM = 6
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


PALETTES = {
    "dark": {
        "bg": "#000000",        # AMOLED siyah
        "bg2": "#000000",
        "surface": "#272727",
        "surface_hover": "#3f3f3f",
        "card": "#121212",
        "card_hover": "#1c1c1c",
        "text": "#f1f1f1",
        "text2": "#aaaaaa",
        "text3": "#717171",
        "divider": "rgba(255,255,255,0.10)",
        "hover": "rgba(255,255,255,0.10)",
        "pressed": "rgba(255,255,255,0.18)",
        "selected": "rgba(255,255,255,0.14)",
        "chip_active_bg": "#f1f1f1",
        "chip_active_fg": "#0f0f0f",
        "input_bg": "#121212",
        "input_border": "#303030",
        "button_bg": "#f1f1f1",
        "button_fg": "#0f0f0f",
        "scroll": "rgba(255,255,255,0.22)",
        "track": "#2a2a2a",
    },
    "light": {
        "bg": "#ffffff",
        "bg2": "#f9f9f9",
        "surface": "#f2f2f2",
        "surface_hover": "#e5e5e5",
        "card": "#f7f7f7",
        "card_hover": "#efefef",
        "text": "#0f0f0f",
        "text2": "#606060",
        "text3": "#909090",
        "divider": "rgba(0,0,0,0.10)",
        "hover": "rgba(0,0,0,0.05)",
        "pressed": "rgba(0,0,0,0.10)",
        "selected": "rgba(0,0,0,0.07)",
        "chip_active_bg": "#0f0f0f",
        "chip_active_fg": "#ffffff",
        "input_bg": "#ffffff",
        "input_border": "#d3d3d3",
        "button_bg": "#0f0f0f",
        "button_fg": "#ffffff",
        "scroll": "rgba(0,0,0,0.25)",
        "track": "#e3e3e3",
    },
}

# Tema çeşitleri: kimlik -> (Türkçe ad, İngilizce ad, aile, temel paletin üzerine yazılan renkler)
VARIANTS = {
    "amoled": ("AMOLED siyah", "AMOLED black", "dark", {}),
    "dark_gray": ("Koyu gri", "Dark gray", "dark", {"bg": "#0f0f0f", "bg2": "#181818", "card": "#1a1a1a",
                                                   "card_hover": "#232323"}),
    "graphite": ("Grafit", "Graphite", "dark", {
        "bg": "#1c1c1e", "bg2": "#232326", "surface": "#2f2f33", "surface_hover": "#45454a", "card": "#26262a",
        "card_hover": "#2e2e33", "input_bg": "#18181a", "input_border": "#3a3a3e", "track": "#38383d"}),
    "midnight": ("Gece mavisi", "Midnight blue", "dark", {
        "bg": "#0d1117", "bg2": "#111723", "surface": "#1f2733", "surface_hover": "#2d3846", "card": "#141b26",
        "card_hover": "#1a2330", "input_bg": "#0b0f16", "input_border": "#2a3442", "text2": "#9aa6b4",
        "track": "#222c3a"}),
    "mocha": ("Sıcak koyu", "Mocha", "dark", {
        "bg": "#17130f", "bg2": "#1e1914", "surface": "#2c251e", "surface_hover": "#3d342a", "card": "#211b16",
        "card_hover": "#29221b", "input_bg": "#120f0c", "input_border": "#3a3128", "text2": "#b0a594",
        "track": "#352d25"}),
    "white": ("Beyaz", "White", "light", {}),
    "light_gray": ("Açık gri", "Light gray", "light", {
        "bg": "#f1f1f3", "bg2": "#e9e9ec", "surface": "#e2e2e6", "surface_hover": "#d5d5da", "card": "#fafafa",
        "card_hover": "#ffffff"}),
    "cream": ("Krem", "Cream", "light", {
        "bg": "#faf6ef", "bg2": "#f3eee4", "surface": "#ece5d8", "surface_hover": "#e0d7c6", "card": "#fffdf8",
        "card_hover": "#f6f1e7", "input_bg": "#fffdf8", "text2": "#6b6258", "track": "#e6dece"}),
    "ice": ("Buz mavisi", "Ice blue", "light", {
        "bg": "#f3f7fb", "bg2": "#e9f0f7", "surface": "#e1e9f2", "surface_hover": "#d3deea", "card": "#fbfdff",
        "card_hover": "#eef4fa", "text2": "#56657a", "track": "#dae3ee"}),
    "mint": ("Nane", "Mint", "light", {
        "bg": "#f2f8f4", "bg2": "#e7f2eb", "surface": "#dcebe2", "surface_hover": "#cde0d4", "card": "#fbfefc",
        "card_hover": "#eef6f1", "text2": "#56695e", "track": "#d6e6dc"}),
}
_LEGACY = {"dark": "amoled", "light": "white"}


def current_variant() -> str:
    v = prefs.get("theme", "amoled")
    v = _LEGACY.get(v, v)
    return v if v in VARIANTS else "amoled"


def current_name() -> str:
    """Tema ailesi: "dark" veya "light"."""
    return VARIANTS[current_variant()][2]


def is_dark() -> bool:
    return current_name() == "dark"


def variant_label(v):
    name = VARIANTS[v]
    return name[0] if prefs.get("language", "tr") == "tr" else name[1]


# Görünüm (prefs ui_style): "erk" = YouTube tarzı (varsayılan), "mac" = macOS tarzı (gruplanmış listeler, trafik
# ışıkları, daha sıkı tipografi). mac kipinde renk çeşidi yalnızca koyu / açık aileyi seçer, renkler MAC'ten gelir.
STYLES = ("erk", "mac")
# Kartlar sayfayla aynı renkte, yalnızca ince çizgiyle ayrılır (kâğıt gibi); açık tema hafif sıcak kirli beyaz.
MAC = {
    "dark": {
        "bg": "#1e1e1e", "bg2": "#252526", "surface": "#2e2e30", "surface_hover": "#3a3a3c", "card": "#1e1e1e",
        "card_hover": "#242425", "text": "#f2f2f2", "text2": "#a1a1a6", "text3": "#6e6e73",
        "divider": "rgba(255,255,255,0.10)", "hover": "rgba(255,255,255,0.06)", "pressed": "rgba(255,255,255,0.12)",
        "selected": "rgba(255,255,255,0.10)", "chip_active_bg": "#f2f2f2", "chip_active_fg": "#1e1e1e",
        "input_bg": "#252527", "input_border": "#3d3d40", "button_bg": "#f2f2f2", "button_fg": "#1e1e1e",
        "scroll": "rgba(255,255,255,0.18)", "track": "#333335", "nav_sel": "#38383a"},
    "light": {
        "bg": "#fbfbfa", "bg2": "#f3f3f1", "surface": "#ececea", "surface_hover": "#e2e2df", "card": "#fbfbfa",
        "card_hover": "#f5f5f3", "text": "#1d1d1f", "text2": "#6e6e73", "text3": "#a1a1a6",
        "divider": "rgba(0,0,0,0.09)", "hover": "rgba(0,0,0,0.04)", "pressed": "rgba(0,0,0,0.08)",
        "selected": "rgba(0,0,0,0.06)", "chip_active_bg": "#1d1d1f", "chip_active_fg": "#ffffff",
        "input_bg": "#ffffff", "input_border": "#d9d9d6", "button_bg": "#1d1d1f", "button_fg": "#ffffff",
        "scroll": "rgba(0,0,0,0.20)", "track": "#e8e8e5", "nav_sel": "#e3e3e0"},
}


def mac_accent():
    """mac kipinin TEK canlı rengi (seçili menü satırı, ana düğme odağı): Seçenekler'deki vurgu; gri ise yok (None)."""
    v = str(prefs.get("accent", "gray") or "gray")
    return None if v == "gray" else accent()


# Yazı tipi: iki stilde de Windows'un kendi Segoe UI Variable'ı (ClearType ile en net çizilen). Inter denendi,
# Windows'ta bulanık / yayvan durdu, kullanıcı beğenmedi (kaldırıldı). Büyük başlıklar Display kesimiyle.
DISPLAY_FONT = '"Segoe UI Variable Display", "Segoe UI Variable Text", "Segoe UI", sans-serif'


def font_stack() -> str:
    return '"Segoe UI Variable Text", "Segoe UI", "Roboto", sans-serif'


def _apply_app_font(app):
    """Uygulama yazı tipi; mac kipinde rakamlar sütun hizalı (tnum: saat, kilo, para alt alta)."""
    from PyQt6.QtGui import QFont
    f = QFont("Segoe UI Variable Text")
    f.setPointSizeF(9.5)
    if is_mac():
        f.setFeature(QFont.Tag("tnum"), 1)
    app.setFont(f)


def ui_style() -> str:
    v = prefs.get("ui_style", "erk")
    return v if v in STYLES else "erk"


def is_mac() -> bool:
    return ui_style() == "mac"


def pal() -> dict:
    v = VARIANTS[current_variant()]
    d = dict(PALETTES[v[2]])
    if is_mac():
        d.update(MAC[v[2]])
        return d
    d.update(v[3])
    return d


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
#Wordmark {{ font-size: 19px; font-weight: 700; letter-spacing: -0.6px; color: {c['text']}; }}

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

/* Sol menü (YouTube rehberi gibi) */
#Nav {{ background: {c['bg']}; }}
QPushButton#NavItem {{
    background: transparent; color: {c['text']}; border: none; border-radius: {RADIUS}px;
    padding: 0px 12px; height: 40px; text-align: left; font-size: 14px; font-weight: 400;
}}
QPushButton#NavItem:hover {{ background: {c['hover']}; }}
QPushButton#NavItem:checked {{ background: {c['surface']}; font-weight: 600; }}
QPushButton#NavItem:checked:hover {{ background: {c['surface_hover']}; }}
#NavSection {{ color: {c['text']}; font-size: 15px; font-weight: 600; padding: 4px 12px; }}
#NavFoot {{ color: {c['text3']}; font-size: 11px; padding: 0px 12px; }}

/* Sayfa başlığı */
#PageTitle {{ font-size: 24px; font-weight: 700; letter-spacing: -0.4px; color: {c['text']}; }}
#PageSub {{ font-size: 13px; color: {c['text2']}; }}

/* Kartlar */
#Card {{ background: {c['card']}; border-radius: {RADIUS}px; }}
#Card[drop="true"] {{ border: 1px dashed {c['text2']}; }}
#CardToday {{ background: {c['surface']}; border-radius: {RADIUS}px; }}
#FocusTile {{ background: {c['card_hover']}; border-radius: {RADIUS}px; }}
#NowTitle {{ font-size: 20px; font-weight: 700; letter-spacing: -0.3px; color: {c['text']}; }}
#DayDivider {{ background: {c['divider']}; }}
#Reminder {{ background: {c['card']}; border: 1px solid {c['input_border']}; border-radius: {RADIUS}px; }}
#ReminderImportant {{ background: {c['card']}; border: 1px solid rgba(255,78,69,0.6);
    border-left: 4px solid {BAD}; border-radius: {RADIUS}px; }}
#RemindWhen {{ font-size: 12px; color: {c['text2']}; font-weight: 600; }}
#RemindTitle {{ font-size: 15px; font-weight: 700; color: {c['text']}; }}
#RemindTitleBad {{ font-size: 15px; font-weight: 700; color: {BAD if dark else '#d0241b'}; }}
#CardDrop {{ background: {c['surface_hover']}; border: 1px dashed {c['text2']}; border-radius: {RADIUS}px; }}
#CardTitle {{ font-size: 15px; font-weight: 700; color: {c['text']}; }}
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
#Block {{ background: {c['bg'] if dark else c['bg']}; border: 1px solid {c['divider']}; border-radius: {RADIUS}px; }}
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
#ClockBig {{ font-size: 46px; font-weight: 700; letter-spacing: -1px; color: {c['text']}; }}
#StatValue {{ font-size: 22px; font-weight: 700; letter-spacing: -0.4px; color: {c['text']}; }}
#StatLabel {{ font-size: 12px; color: {c['text2']}; }}
#StatGood {{ font-size: 12px; color: {GOOD}; font-weight: 600; }}
#StatBad {{ font-size: 12px; color: {BAD}; font-weight: 600; }}
#Greeting {{ font-size: 28px; font-weight: 700; letter-spacing: -0.6px; color: {c['text']}; }}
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
    background: {c['input_bg']}; color: {c['text']}; border: 1px solid {c['input_border']}; border-radius: {RADIUS}px;
    padding: 6px 10px; min-height: 20px; text-align: left; font-size: 13px; min-width: 0px;
}}
QPushButton#PickField:hover {{ border: 1px solid {c['text3']}; }}
QPushButton#PickField:focus {{ border: 1px solid #1c62b9; }}
QPushButton#PickField:disabled, QPushButton#PickField[off="true"] {{ color: {c['text3']}; }}
QPushButton#PickTitle {{ background: transparent; color: {c['text']}; border: none; border-radius: {RADIUS}px;
    padding: 4px 8px; font-size: 14px; font-weight: 600; min-width: 0px; text-align: left; }}
QPushButton#PickTitle:hover {{ background: {c['surface']}; }}
#PickPopup {{ background: {'#212121' if dark else '#ffffff'}; border: 1px solid {c['divider']}; border-radius: {RADIUS}px; }}
QPushButton#PickChip {{
    background: {c['surface']}; color: {c['text']}; border: none; border-radius: {RADIUS}px;
    padding: 0px 8px; min-width: 38px; height: 30px; font-size: 13px;
}}
QPushButton#PickChip:hover {{ background: {c['surface_hover']}; }}
QPushButton#PickChip:checked {{ background: {c['chip_active_bg']}; color: {c['chip_active_fg']}; font-weight: 600; }}

QPushButton#Chip {{
    background: {c['surface']}; color: {c['text']}; border: none;
    border-radius: {RADIUS}px; padding: 6px 12px; font-size: 13px; font-weight: 500;
}}
QPushButton#Chip:hover {{ background: {c['surface_hover']}; }}
QPushButton#Chip:checked {{ background: {c['chip_active_bg']}; color: {c['chip_active_fg']}; }}
QPushButton#Pill {{
    background: {c['surface']}; color: {c['text']}; border: none;
    border-radius: {RADIUS}px; padding: 0px 14px; height: 36px; font-size: 13px; font-weight: 500;
}}
QPushButton#Pill:hover {{ background: {c['surface_hover']}; }}
QPushButton#SmallPill {{
    background: {c['surface']}; color: {c['text']}; border: none;
    border-radius: {RADIUS}px; padding: 0px 12px; height: 30px; font-size: 12px; font-weight: 500;
}}
QPushButton#SmallPill:hover {{ background: {c['surface_hover']}; }}
QPushButton#Primary {{
    background: {c['button_bg']}; color: {c['button_fg']}; border: none;
    border-radius: {RADIUS}px; padding: 0px 18px; height: 36px; font-size: 14px; font-weight: 600;
}}
QPushButton#Primary:hover {{ background: {'#d9d9d9' if dark else '#272727'}; }}
QPushButton#Flat {{
    background: transparent; color: {c['text']}; border: none; border-radius: {RADIUS}px;
    padding: 0px 14px; height: 36px; font-weight: 500;
}}
QPushButton#Flat:hover {{ background: {c['hover']}; }}
QPushButton#Danger {{
    background: transparent; color: {BAD}; border: none; border-radius: {RADIUS}px;
    padding: 0px 14px; height: 36px; font-weight: 500;
}}
QPushButton#Danger:hover {{ background: rgba(255,78,69,0.12); }}

#Secondary {{ color: {c['text2']}; font-size: 12px; }}
#SubTitle {{ font-size: 14px; font-weight: 700; color: {c['text']}; padding-top: 6px; }}
#FieldLabel {{ font-size: 12px; color: {c['text2']}; font-weight: 600; }}
#Divider {{ background: {c['divider']}; }}
#Toast {{
    background: {'#f1f1f1' if dark else '#212121'}; border-radius: {RADIUS}px;
}}
#ToastText {{ color: {'#0f0f0f' if dark else '#ffffff'}; font-size: 13px; font-weight: 500; }}
QPushButton#ToastBtn {{
    background: transparent; border: none; color: {'#065fd4' if dark else '#3ea6ff'};
    font-weight: 600; padding: 4px 8px; border-radius: {RADIUS}px;
}}
QPushButton#ToastBtn:hover {{ background: {'rgba(0,0,0,0.08)' if dark else 'rgba(255,255,255,0.12)'}; }}

QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QDateEdit, QTimeEdit {{
    background: {c['input_bg']}; color: {c['text']};
    border: 1px solid {c['input_border']}; border-radius: {RADIUS}px; padding: 6px 8px; min-height: 20px;
    selection-background-color: #3ea6ff;
}}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus, QDateEdit:focus, QTimeEdit:focus {{
    border: 1px solid #1c62b9;
}}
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
    background: {c['card'] if not dark else '#212121'}; color: {c['text']}; border: 1px solid {c['divider']};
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
QCalendarWidget #qt_calendar_navigationbar {{ background: {'#212121' if dark else '#f2f2f2'}; }}
QCalendarWidget QAbstractItemView:enabled {{
    background: {'#212121' if dark else '#ffffff'}; color: {c['text']};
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
QSlider::sub-page:horizontal {{ background: {c['text']}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {c['text']}; width: 14px; height: 14px; margin: -5px 0; border-radius: 7px; }}

QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {c['scroll']}; border-radius: 4px; min-height: 30px; margin: 2px; }}
QScrollBar::handle:vertical:hover {{ background: {c['text3']}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; }}
QScrollBar::handle:horizontal {{ background: {c['scroll']}; border-radius: 4px; min-width: 30px; margin: 2px; }}

QMenu {{
    background: {'#212121' if dark else '#ffffff'}; color: {c['text']}; border: 1px solid {c['divider']};
    border-radius: {RADIUS}px; padding: 8px 0px;
}}
QMenu::item {{ padding: 8px 36px 8px 16px; font-size: 13px; }}
QMenu::item:selected {{ background: {c['hover']}; }}
QMenu::item:disabled {{ color: {c['text3']}; }}
QMenu::separator {{ height: 1px; background: {c['divider']}; margin: 6px 0px; }}
QMenu::icon {{ padding-left: 12px; }}
QMenu::indicator {{ width: 0px; }}

QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QMessageBox {{ background: {c['bg']}; }}
QDialog QPushButton {{
    background: {c['surface']}; color: {c['text']}; border: none; border-radius: {RADIUS}px;
    padding: 7px 16px; font-weight: 500; min-width: 64px;
}}
QDialog QPushButton:hover {{ background: {c['surface_hover']}; }}
QDialog QPushButton#Chip {{ min-width: 0px; padding: 6px 10px; }}
""" + _block_kinds_qss(dark) + (_mac_qss(c, dark) if is_mac() else "")


def _mac_qss(c, dark):
    """macOS görünümü: erk stilinin üstüne yazılır (aynı seçiciler sonra geldiği için kazanır).
    Yazı dizisi 11 / 12 / 13 / 15 / 22 px, kalınlık en fazla 600; tek canlı renk mac_accent()."""
    acc = mac_accent()
    sel_bg, sel_fg = (acc, "#ffffff") if acc else (c['nav_sel'], c['text'])
    return f"""
#TitleBar {{ background: {c['bg2']}; border-bottom: 1px solid {c['divider']}; }}
#Wordmark {{ font-size: 15px; font-weight: 600; letter-spacing: -0.2px; }}
QToolButton#IconBtn, QPushButton#IconBtn {{ border-radius: {RADIUS}px; }}

#Nav {{ background: {c['bg2']}; border-right: 1px solid {c['divider']}; }}
QPushButton#NavItem {{ border-radius: {RADIUS}px; padding: 0px 8px; height: 28px; font-size: 13px; }}
QPushButton#NavItem:hover {{ background: {c['hover']}; }}
QPushButton#NavItem:checked {{ background: {sel_bg}; color: {sel_fg}; font-weight: 500; }}
QPushButton#NavItem:checked:hover {{ background: {sel_bg}; }}
#NavFoot {{ color: {c['text3']}; font-size: 11px; }}

#PageTitle {{ font-family: {DISPLAY_FONT}; font-size: 22px; font-weight: 600; letter-spacing: -0.2px; }}
#PageSub {{ font-size: 12px; color: {c['text2']}; }}
#Greeting {{ font-family: {DISPLAY_FONT}; font-size: 24px; font-weight: 600; letter-spacing: -0.3px; }}
#NowTitle {{ font-family: {DISPLAY_FONT}; font-size: 19px; font-weight: 600; letter-spacing: -0.2px; }}
#FocusTile {{ border-radius: {RADIUS}px; }}
#Intention {{ font-size: 15px; font-weight: 600; }}
#SubTitle {{ font-size: 13px; font-weight: 600; }}
#ClockBig {{ font-family: {DISPLAY_FONT}; font-size: 40px; font-weight: 600; letter-spacing: -0.5px; }}

#Card {{ background: {c['card']}; border: 1px solid {c['divider']}; border-radius: {RADIUS}px; }}
#Card[drop="true"] {{ border: 1px dashed {c['text2']}; }}
#CardToday {{ border-radius: {RADIUS}px; }}
#Reminder, #ReminderImportant, #CardDrop {{ border-radius: {RADIUS}px; }}
#CardTitle {{ font-size: 13px; font-weight: 600; letter-spacing: -0.1px; color: {c['text']}; }}
#CardSub {{ font-size: 11px; color: {c['text3']}; }}
#RemindTitle, #RemindTitleBad {{ font-size: 13px; font-weight: 600; }}
#RemindWhen {{ font-size: 11px; font-weight: 500; }}
#Row {{ border-radius: {RADIUS}px; }}
#RowTitle, #RowTitleDone {{ font-size: 13px; }}
#RowSub {{ font-size: 11px; color: {c['text2']}; }}
#RowValue {{ font-weight: 500; color: {c['text']}; }}
#StatValue {{ font-family: {DISPLAY_FONT}; font-size: 20px; font-weight: 600; letter-spacing: -0.2px; }}
#StatLabel {{ font-size: 11px; }}
#Block, #BlockImportant {{ border-radius: {RADIUS}px; }}
#BlockTitleImportant, #BlockTimeImportant {{ font-weight: 600; }}
#TimeLbl {{ font-weight: 500; }}
#Badge, #BadgeBad, #BadgeWarn, #BadgeGood {{ border-radius: {RADIUS_SM}px; font-weight: 500; }}
#FieldLabel {{ font-size: 12px; font-weight: 500; }}
#WishPrice {{ font-weight: 600; }}
QLineEdit#NoteTitleEdit {{ font-size: 20px; font-weight: 600; }}

QPushButton#Chip, QPushButton#PickChip {{ border-radius: {RADIUS}px; padding: 4px 10px; font-weight: 400; }}
QPushButton#PickChip:checked {{ font-weight: 500; }}
QPushButton#Pill {{ border-radius: {RADIUS}px; height: 28px; padding: 0px 12px; font-weight: 400; }}
QPushButton#SmallPill {{ border-radius: {RADIUS}px; height: 24px; padding: 0px 10px; font-weight: 400; }}
QPushButton#Primary {{ background: {acc or c['button_bg']}; color: {'#ffffff' if acc else c['button_fg']};
    border-radius: {RADIUS}px; height: 28px; padding: 0px 14px; font-size: 13px; font-weight: 500; }}
QPushButton#Primary:hover {{ background: {acc or ('#d0d0d0' if dark else '#3a3a3c')}; }}
QPushButton#Flat, QPushButton#Danger {{ border-radius: {RADIUS}px; height: 28px; }}
QDialog QPushButton {{ border-radius: {RADIUS}px; padding: 5px 14px; font-weight: 400; }}

QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QDateEdit, QTimeEdit, QPlainTextEdit, QPushButton#PickField {{
    border-radius: {RADIUS}px; }}
QLineEdit#Search {{ border-radius: {RADIUS}px; padding: 5px 10px; }}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QPushButton#PickField:focus {{
    border: 1px solid {acc or c['text3']}; }}

QMenu {{ border-radius: {RADIUS}px; padding: 5px; }}
QMenu::item {{ padding: 5px 28px 5px 10px; border-radius: {RADIUS_SM}px; }}
QMenu::item:selected {{ background: {acc or c['surface']}; color: {'#ffffff' if acc else c['text']}; }}
#PickPopup {{ background: {c['input_bg']}; border-radius: {RADIUS}px; }}
QScrollBar:vertical {{ width: 8px; }}
QScrollBar::handle:vertical {{ border-radius: 3px; }}
QSlider::sub-page:horizontal {{ background: {acc or c['text2']}; }}
QSlider::handle:horizontal {{ background: #ffffff; border: 1px solid {c['input_border']}; width: 16px; height: 16px;
    margin: -6px 0; border-radius: 8px; }}
#Toast {{ border-radius: {RADIUS}px; }}
"""


class ThemeManager(QObject):
    changed = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self._bindings = []  # (weakref(widget), callable)

    def apply(self, name: str = None):
        """name: tema çeşidi kimliği ya da "dark"/"light" (o ailenin son seçilen çeşidi)."""
        if name in ("dark", "light"):
            name = prefs.get(name + "_variant") or ("amoled" if name == "dark" else "white")
        if name in VARIANTS:
            prefs.set("theme", name)
            prefs.set(VARIANTS[name][2] + "_variant", name)
        app = QApplication.instance()
        if app:
            _apply_app_font(app)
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
