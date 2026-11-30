"""Hızlı ekle komutu (Türkçe ve İngilizce, Todoist tarzı): tek satırdan görev ya da harcama.

  annemi ara yarın 18:00 #sosyal !         → görev: yarın 18:00, Sosyal, önemli
  call mom tomorrow 6pm #social !          → görev: yarın 18:00, Sosyal, önemli
  rapor cuma 14:00-15:30 #iş +Thesis       → cuma 14:00–15:30, İş, Thesis projesi
  spor her pzt,çar,cum saat 7 #spor        → her Pzt / Çar / Cum tekrarlayan görev (repeat "w:0,2,4")
  kira öde her ay 1.12                     → 1 Aralık'tan başlayıp her ay
  harcadım 120 kahve aliyle                → harcama: 120 ₺, kategori Kahve, not "aliyle"
  120₺ kahve aliyle  |  120 kahve harcadım → aynı harcama

Tarih: bugün / yarın / öbür gün / bu akşam / pzt..paz / haftaya / gelecek hafta / 3 gün sonra / 25 kasım /
       today / tonight / tomorrow / mon..sun / next week / in 3 days / 21.11 / 2026-11-21 / nov 21.
Saat: 14:30, 9am, 9:30pm, "saat 9" / "at 9", aralık 14:00-15:30 / saat 14-16.
Tekrar: her gün / günlük / hafta içi / her hafta / haftalık / her ay / aylık / her pzt,çar | every day / daily / …
Öncelik: ! / !! / !acil / !yüksek / !düşük / !high / !low / p1..p3. Kategori: #iş #ders #spor #sosyal … Proje: +ad.
parse() saf fonksiyon; next_due() tekrarlayan görevin bir sonraki tarihi (store.update görev bitince kullanır).
"""
import calendar
import re
from datetime import date, timedelta

_TR_LOW = str.maketrans({"İ": "i", "I": "ı", "Ç": "ç", "Ğ": "ğ", "Ö": "ö", "Ş": "ş", "Ü": "ü"})
_TR_ASCII = str.maketrans({"ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u"})


def _low(s: str) -> str:
    return (s or "").translate(_TR_LOW).lower()


def _fold(s: str) -> str:
    return _low(s).translate(_TR_ASCII)


DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
_DAY_FULL = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
_TR_DAYS = {
    "pzt": 0, "pazartesi": 0,
    "sal": 1, "salı": 1, "sali": 1,
    "çar": 2, "çarş": 2, "çarşamba": 2, "carsamba": 2,
    "per": 3, "perş": 3, "perşembe": 3, "persembe": 3,
    "cum": 4, "cuma": 4,
    "cmt": 5, "ctesi": 5, "cumartesi": 5,
    "paz": 6, "pazar": 6,
}
MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
_TR_MONTHS = {
    "oca": 1, "ocak": 1,
    "şub": 2, "şubat": 2, "subat": 2,
    "mart": 3,
    "nis": 4, "nisan": 4,
    "mayıs": 5, "mayis": 5,
    "haz": 6, "haziran": 6,
    "tem": 7, "temmuz": 7,
    "ağu": 8, "agu": 8, "ağustos": 8, "agustos": 8,
    "eyl": 9, "eylül": 9, "eylul": 9,
    "eki": 10, "ekim": 10,
    "kas": 11, "kasım": 11, "kasim": 11,
    "aralık": 12, "aralik": 12,
}
CAT_TAGS = {
    "work": "work", "job": "work", "iş": "work", "is": "work", "office": "work",
    "school": "education", "edu": "education", "education": "education", "uni": "education", "üni": "education",
    "class": "education", "study": "education", "okul": "education", "ders": "education", "eğitim": "education",
    "egitim": "education",
    "sport": "sport", "gym": "sport", "fitness": "sport", "spor": "sport", "beden": "sport", "health": "sport",
    "social": "social", "friends": "social", "family": "social", "sosyal": "social",
    "finance": "finance", "money": "finance", "ekonomi": "finance", "finans": "finance", "para": "finance",
    "personal": "personal", "home": "personal", "kişisel": "personal", "kisisel": "personal", "me": "personal",
}
REPEATS = ("daily", "weekdays", "weekly", "monthly")
_EXP_PREFIX = ("spent", "spend", "paid", "pay$", "expense", "harcadım", "harcadim", "harcama", "ödedim", "odedim", "gider")
_EXP_SUFFIX = ("harcadım", "harcadim", "ödedim", "odedim")
_CUR_AMT = re.compile(r"^(?:[₺$€£]\s*\d+(?:[.,]\d+)?|\d+(?:[.,]\d+)?\s*(?:₺|tl|\$|€|£))$", re.I)


def _weekday(tok):
    tok = _low(tok).rstrip(".,")
    if tok in _TR_DAYS:
        return _TR_DAYS[tok]
    for i, (a, b) in enumerate(zip(DAYS, _DAY_FULL)):
        if tok == a or tok == b or (len(tok) >= 3 and b.startswith(tok)):
            return i
    return None


def _month(tok):
    tok = _low(tok).rstrip(".,")
    if tok in _TR_MONTHS:
        return _TR_MONTHS[tok]
    for i, m in enumerate(MONTHS):
        if len(tok) >= 3 and tok.startswith(m):
            return i + 1
    return None


def _next_wd(today, wd, strictly=True):
    k = (wd - today.weekday()) % 7
    if k == 0 and strictly:
        k = 7
    return today + timedelta(days=k)


def _safe_date(y, m, d):
    try:
        return date(y, m, d)
    except ValueError:
        return None


def _future(today, m, d):
    """Yılsız gün.ay: geçtiyse gelecek yıl."""
    x = _safe_date(today.year, m, d)
    if x and x < today:
        x = _safe_date(today.year + 1, m, d)
    return x


_TIME = re.compile(r"^(\d{1,2})(?:[:.](\d{2}))?(am|pm)?$", re.I)
_RANGE = re.compile(r"^(\d{1,2}(?:[:.]\d{2})?(?:am|pm)?)-(\d{1,2}(?:[:.]\d{2})?(?:am|pm)?)$", re.I)


def _time(tok, need_colon=True, allow_dot=False):
    if "." in tok and not allow_dot:
        return None
    m = _TIME.match(tok)
    if not m:
        return None
    h, mi, ap = int(m.group(1)), int(m.group(2) or 0), (m.group(3) or "").lower()
    if need_colon and not m.group(2) and not ap:
        return None
    if ap == "pm" and h < 12:
        h += 12
    if ap == "am" and h == 12:
        h = 0
    if h > 23 or mi > 59:
        return None
    return f"{h:02d}:{mi:02d}"


def _is_expense(toks, low):
    if not low or len(toks) < 2:
        return None
    if low[0] in _EXP_PREFIX:
        return toks[1:]
    if low[-1] in _EXP_SUFFIX and any(re.match(r"^\d+([.,]\d+)?$", x.replace("₺", "").replace("tl", "")) for x in low[:-1]):
        return toks[:-1]
    if _CUR_AMT.match(low[0]):
        return toks
    if re.match(r"^\d+([.,]\d+)?$", low[0]) and low[1] in ("tl", "₺", "lira") and len(toks) >= 3:
        return [toks[0]] + toks[2:]
    return None


def parse(text, today, default_cat="personal", projects=(), custom_cats=()):
    """→ ("tasks" | "transactions", alanlar). projects: [(id, ad)], custom_cats: [(id, ad)]."""
    raw = (text or "").strip()
    toks = raw.split()
    low = [_low(x) for x in toks]
    exp_toks = _is_expense(toks, low)
    if exp_toks is not None:
        return _expense(exp_toks, today)
    used = [False] * len(toks)
    out = {"category": default_cat, "priority": "normal", "done": False}
    due = time = end = repeat = None

    def take(*idx):
        for i in idx:
            used[i] = True

    i = 0
    while i < len(toks):
        w = low[i].rstrip(",")
        nxt = low[i + 1].rstrip(",") if i + 1 < len(toks) else ""
        nxt2 = low[i + 2].rstrip(",") if i + 2 < len(toks) else ""
        prev = low[i - 1].rstrip(",") if i > 0 else ""
        # --- tekrar
        if w in ("every", "her") and nxt:
            if nxt in ("day", "night", "gün", "gun"):
                repeat = "daily"
            elif nxt in ("weekday", "weekdays", "workday"):
                repeat = "weekdays"
            elif nxt == "hafta" and nxt2 in ("içi", "ici"):
                repeat = "weekdays"
                take(i, i + 1, i + 2)
                i += 3
                continue
            elif nxt in ("week", "hafta"):
                repeat = "weekly"
            elif nxt in ("month", "ay"):
                repeat = "monthly"
            else:
                wds = [_weekday(p) for p in nxt.split(",") if p]
                if wds and None not in wds:
                    repeat = "w:" + ",".join(str(x) for x in sorted(set(wds)))
                    if due is None:
                        due = min(_next_wd(today, x, strictly=False) for x in wds)
            if repeat:
                take(i, i + 1)
                i += 2
                continue
        if w == "hafta" and nxt in ("içi", "ici"):
            repeat = "weekdays"
            take(i, i + 1)
            i += 2
            continue
        if w in ("daily", "weekly", "monthly", "günlük", "gunluk", "haftalık", "haftalik", "aylık", "aylik"):
            repeat = {"günlük": "daily", "gunluk": "daily", "haftalık": "weekly", "haftalik": "weekly",
                      "aylık": "monthly", "aylik": "monthly"}.get(w, w)
            take(i)
            i += 1
            continue
        # --- tarih
        if w in ("today", "tod", "tonight", "bugün", "bugun"):
            due = today
            if w == "tonight" and time is None:
                time = "20:00"
            take(i)
        elif w == "bu" and nxt in ("akşam", "aksam"):
            due = today
            if time is None:
                time = "20:00"
            take(i, i + 1)
            i += 2
            continue
        elif w in ("tomorrow", "tmr", "tmrw", "yarın", "yarin"):
            due = today + timedelta(days=1)
            take(i)
        elif w in ("öbür", "obur") and nxt in ("gün", "gun"):
            due = today + timedelta(days=2)
            take(i, i + 1)
            i += 2
            continue
        elif w == "haftaya":
            wd = _weekday(nxt) if nxt else None
            if wd is not None:
                due = _next_wd(today, wd)
                take(i, i + 1)
                i += 2
                continue
            due = _next_wd(today, 0)
            take(i)
        elif w in ("next", "gelecek", "önümüzdeki", "onumuzdeki") and (
                nxt in ("week", "month", "hafta", "ay") or _weekday(nxt) is not None):
            if nxt in ("week", "hafta"):
                due = _next_wd(today, 0)
            elif nxt in ("month", "ay"):
                y, m = (today.year + 1, 1) if today.month == 12 else (today.year, today.month + 1)
                due = date(y, m, 1)
            else:
                due = _next_wd(today, _weekday(nxt))
            take(i, i + 1)
            i += 2
            continue
        elif w == "in" and nxt.isdigit() and nxt2.rstrip("s") in ("day", "week", "month"):
            n = int(nxt)
            unit = nxt2.rstrip("s")
            due = today + timedelta(days=n * (7 if unit == "week" else 30 if unit == "month" else 1))
            take(i, i + 1, i + 2)
            i += 3
            continue
        elif w.isdigit() and nxt in ("gün", "gun", "hafta", "ay") and nxt2 == "sonra":
            n = int(w)
            due = today + timedelta(days=n * (7 if nxt == "hafta" else 30 if nxt == "ay" else 1))
            take(i, i + 1, i + 2)
            i += 3
            continue
        elif _weekday(w) is not None and len(w) >= 3:
            due = _next_wd(today, _weekday(w))
            take(i)
        elif re.match(r"^\d{4}-\d{1,2}-\d{1,2}$", w):
            y, m, d = (int(x) for x in w.split("-"))
            due = _safe_date(y, m, d) or due
            take(i)
        elif re.match(r"^\d{1,2}[./]\d{1,2}([./]\d{2,4})?$", w) and prev != "saat":
            parts = [int(x) for x in re.split(r"[./]", w)]
            if len(parts) == 3:
                y = parts[2] + (2000 if parts[2] < 100 else 0)
                due = _safe_date(y, parts[1], parts[0]) or due
            else:
                due = _future(today, parts[1], parts[0]) or due
            take(i)
        elif _month(w) and nxt.isdigit() and 1 <= int(nxt) <= 31:
            due = _future(today, _month(w), int(nxt)) or due
            take(i, i + 1)
            i += 2
            continue
        elif w.isdigit() and 1 <= int(w) <= 31 and _month(nxt):
            due = _future(today, _month(nxt), int(w)) or due
            take(i, i + 1)
            i += 2
            continue
        # --- saat
        elif w in ("at", "saat") and nxt and (_time(nxt, need_colon=False, allow_dot=(w == "saat")) or _RANGE.match(nxt)):
            take(i)
        elif _RANGE.match(w):
            a, b = _RANGE.match(w).groups()
            allow_dot = prev == "saat"
            ta, tb = _time(a, need_colon=False, allow_dot=allow_dot), _time(b, need_colon=False, allow_dot=allow_dot)
            # "5-10 pushups" başlıkta kalsın: iki nokta, am/pm ya da önünde "at"/"saat" gerekir
            if ta and tb and ta < tb and (":" in w or "m" in w or prev in ("at", "saat")):
                time, end = ta, tb
                take(i)
        elif _time(w) or (prev in ("at", "saat") and _time(w, need_colon=False, allow_dot=(prev == "saat"))):
            time = _time(w, need_colon=False, allow_dot=(prev == "saat"))
            take(i)
        # --- öncelik / kategori / proje
        elif re.match(r"^!+(high|h|low|l|yüksek|yuksek|önemli|onemli|acil|düşük|dusuk)?$", w) or w in ("p1", "p2", "p3"):
            out["priority"] = "low" if w.endswith(("low", "l", "düşük", "dusuk")) or w == "p3" else \
                "normal" if w == "p2" else "high"
            take(i)
        elif w.startswith("#") and len(w) > 1:
            tag = w[1:]
            ftag = _fold(tag)
            cat = CAT_TAGS.get(tag) or CAT_TAGS.get(ftag) or next(
                (cid for cid, name in custom_cats if _low(name) == tag or _fold(name) == ftag), None)
            if cat:
                out["category"] = cat
                take(i)
        elif w.startswith("+") and len(w) > 1 and projects:
            fp = _fold(w[1:])
            p = next((pid for pid, name in projects if _fold(name).startswith(fp)), None)
            if p:
                out["project"] = p
                take(i)
        i += 1

    title = " ".join(tok for tok, u in zip(toks, used) if not u).strip(" ,-")
    out["title"] = title or raw
    if repeat and due is None:
        due = today
    if time and due is None:
        due = today
    out["due"] = due.isoformat() if due else None
    if time:
        out["time"] = time
    if end:
        out["end"] = end
    if repeat:
        out["repeat"] = repeat
    return "tasks", out


def _expense(toks, today):
    from .budget import EXPENSE_CATS
    amount, rest = None, []
    for tk in toks:
        v = _low(tk).replace("₺", "").replace("tl", "").replace("$", "").replace("€", "").replace("£", "").replace(",", ".")
        if amount is None and re.match(r"^\d+(\.\d+)?$", v):
            amount = float(v)
        elif amount is not None and _low(tk) in ("tl", "₺", "lira") and not rest:
            continue
        else:
            rest.append(tk)
    cat = "Diğer"
    note = rest
    if rest:
        first = _low(rest[0])
        ffirst = _fold(rest[0])
        hit = next((c for c in EXPENSE_CATS if _low(c).startswith(first) or _fold(c).startswith(ffirst)
                    or first in _EXP_WORDS.get(c, ()) or ffirst in _EXP_WORDS.get(c, ())), None)
        if hit:
            cat, note = hit, rest[1:]
    return "transactions", {"kind": "expense", "amount": amount or 0.0, "category": cat, "date": today.isoformat(),
                            "note": " ".join(note)}


_EXP_WORDS = {
    "Market": ("grocery", "groceries", "market", "supermarket", "migros", "bim", "a101", "şok", "sok", "manav", "fırın", "firin"),
    "Dışarıda yemek": ("food", "lunch", "dinner", "restaurant", "breakfast", "eat", "yemek", "öğle", "ogle",
                       "akşam", "aksam", "kahvaltı", "kahvalti", "restoran", "döner", "doner", "burger", "pizza"),
    "Kahve": ("coffee", "cafe", "tea", "kahve", "çay", "cay", "kafe"),
    "Akaryakıt": ("fuel", "gas", "petrol", "benzin", "mazot", "yakıt", "yakit"),
    "Otopark": ("parking", "otopark"),
    "Toplu taşıma": ("bus", "metro", "taxi", "transit", "uber", "otobüs", "otobus", "taksi", "dolmuş", "dolmus", "vapur"),
    "Kira": ("rent", "kira"),
    "Faturalar": ("bill", "bills", "electricity", "water", "internet", "phone", "fatura", "elektrik", "su",
                  "doğalgaz", "dogalgaz", "telefon"),
    "Abonelik": ("subscription", "abonelik"),
    "Eğlence": ("movie", "cinema", "concert", "fun", "bar", "game", "sinema", "konser", "oyun", "film"),
    "Seyahat": ("travel", "trip", "hotel", "flight", "seyahat", "otel", "uçak", "ucak", "bilet"),
    "Giyim": ("clothes", "shoes", "kıyafet", "kiyafet", "ayakkabı", "ayakkabi", "giyim"),
    "Elektronik": ("electronics", "tech", "elektronik"),
    "Sağlık": ("pharmacy", "doctor", "medicine", "eczane", "ilaç", "ilac", "doktor", "hastane", "sağlık", "saglik"),
    "Spor": ("gym", "spor", "salon"),
    "Kitap": ("book", "books", "kitap"),
    "Hediye": ("gift", "hediye"),
    "Kişisel bakım": ("haircut", "barber", "cosmetics", "berber", "kuaför", "kuafor", "traş", "tras"),
    "Eğitim": ("course", "tuition", "kurs", "eğitim", "egitim"),
}


def next_due(repeat, due, today):
    """Tekrarlayan görevin bir sonraki tarihi: due'dan ileri adım at, bugünü geçene dek."""
    d = due or today

    def step(x):
        if repeat == "daily":
            return x + timedelta(days=1)
        if repeat == "weekdays":
            x += timedelta(days=1)
            while x.weekday() > 4:
                x += timedelta(days=1)
            return x
        if repeat == "weekly":
            return x + timedelta(days=7)
        if repeat == "monthly":
            y, m = (x.year + 1, 1) if x.month == 12 else (x.year, x.month + 1)
            return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))
        if repeat and repeat.startswith("w:"):
            wds = {int(c) for c in repeat[2:].split(",") if c.isdigit()}
            if not wds:
                return x + timedelta(days=7)
            x += timedelta(days=1)
            while x.weekday() not in wds:
                x += timedelta(days=1)
            return x
        return None
    nd = step(d)
    while nd is not None and nd <= today:
        nd = step(nd)
    return nd


def repeat_label(repeat, t):
    """"her gün" / "her Pzt, Çar" … (t = i18n.t)."""
    if not repeat:
        return ""
    if repeat in REPEATS:
        return t("rep_" + repeat)
    if repeat.startswith("w:"):
        from .i18n import WEEKDAYS_SHORT
        names = WEEKDAYS_SHORT()
        return t("rep_days", d=", ".join(names[int(c)] for c in repeat[2:].split(",") if c.isdigit()))
    return repeat


def parse_for(store, text, default_cat="personal"):
    """parse() + kullanıcının projeleri ve özel kategorileri."""
    from .config import day_today, prefs
    projects = [(p["id"], p.get("name") or "") for p in store.all("projects") if p.get("status") != "done"]
    cats = [(c["id"], c.get("name") or "") for c in (prefs.get("custom_cats") or []) if c.get("id")]
    return parse(text, day_today(), default_cat, projects, cats)
