"""Bağlantılar (links koleksiyonu): "Sonra izle / oku / bak" listesi ve yer imleri. Kütüphane sayfasında iki sekme.

Bağlantı yapıştırılınca kayıt hemen açılır (başlık = adres), başlık / görsel / site / okuma süresi arka planda gelir
(fetch): YouTube oEmbed, yoksa sayfanın og: etiketleri (library.fetch_article). Bir kez denenir (img_tried).
Telefon sayfasına GİTMEZ (smoke denetler).
"""
import json
import re
import urllib.parse

KINDS = ("video", "article", "site")
LISTS = ("later", "bookmark")
KIND_ICON = {"video": "play", "article": "menu_book", "site": "link"}

_VIDEO_HOSTS = ("youtube.com", "youtu.be", "vimeo.com", "dailymotion.com", "twitch.tv", "ted.com")
_ARTICLE_HINT = re.compile(r"/(blog|article|articles|news|haber|post|posts|story|p|yazi|makale)/|\d{4}/\d{2}/|"
                           r"medium\.com|substack\.com|wikipedia\.org", re.I)


def norm_url(text):
    """Yapıştırılan metinden ilk adresi çıkarır ("www.x.com" → https://www.x.com). Adres yoksa None."""
    s = (text or "").strip()
    m = re.search(r"https?://\S+", s)
    if m:
        return m.group(0).rstrip(").,;'\"")
    if re.match(r"^(www\.)?[\w-]+(\.[\w-]+)+(/\S*)?$", s):
        return "https://" + s
    return None


def host_of(url):
    h = urllib.parse.urlparse(url or "").netloc.lower()
    return h[4:] if h.startswith("www.") else h


def kind_of(url):
    h = host_of(url)
    if any(h == v or h.endswith("." + v) for v in _VIDEO_HOSTS):
        return "video"
    path = urllib.parse.urlparse(url or "").path
    if _ARTICLE_HINT.search(url or "") or path.count("/") >= 2 and len(path) > 20:
        return "article"
    return "site"


def is_youtube(url):
    h = host_of(url)
    return h in ("youtube.com", "m.youtube.com", "youtu.be", "music.youtube.com")


def fetch(url):
    """Ağdan başlık / site / görsel adresi / dakika. Ana iş parçacığında çağırma (library.Job ile)."""
    from . import library
    out = {"kind": kind_of(url)}
    if is_youtube(url):
        data, _ = library._get("https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote(url, safe=""),
                               raw=True)
        d = json.loads(data.decode("utf-8", "replace"))
        out.update(title=d.get("title"), site=d.get("author_name") or "YouTube", image_url=d.get("thumbnail_url"),
                   kind="video")
        return out
    res = library.fetch_article(url)
    if res:
        r = res[0]
        out.update(title=r.get("title"), site=r.get("creator") or host_of(url), image_url=r.get("cover_url"))
        if out["kind"] == "article" and r.get("total"):
            out["minutes"] = r["total"]
    return out


def fetch_and_cover(url):
    """fetch + görseli IMAGES_DIR'e indir → kayda yazılacak alanlar."""
    from . import library
    d = fetch(url)
    fields = {k: v for k, v in (("title", d.get("title")), ("site", d.get("site")), ("kind", d.get("kind")),
                                ("minutes", d.get("minutes"))) if v}
    img = library.download_cover(d.get("image_url")) if d.get("image_url") else None
    if img:
        fields["image"] = img
    return fields


def add(store, url, lst="later", **extra):
    """Yeni bağlantı kaydı (ağa çıkmaz). Aynı adres varsa onu döndürür."""
    for x in store.all("links"):
        if x.get("url") == url:
            if x.get("list") != lst or x.get("done"):
                store.update("links", x["id"], list=lst, done=False, done_at=None)
            return store.get("links", x["id"])
    return store.add("links", dict({"url": url, "title": host_of(url) or url, "site": host_of(url),
                                    "kind": kind_of(url), "list": lst, "done": False}, **extra))


def later(store, done=False):
    xs = [x for x in store.all("links") if (x.get("list") or "later") == "later" and bool(x.get("done")) == done]
    key = (lambda x: x.get("done_at") or "") if done else (lambda x: x.get("created") or x.get("id") or "")
    return sorted(xs, key=key, reverse=True)


def bookmarks(store):
    """{klasör: [kayıt]} (klasörsüz = "")."""
    out = {}
    for x in store.all("links"):
        if x.get("list") == "bookmark":
            out.setdefault((x.get("folder") or "").strip(), []).append(x)
    for v in out.values():
        v.sort(key=lambda x: (x.get("title") or "").lower())
    return dict(sorted(out.items(), key=lambda kv: (kv[0] == "", kv[0].lower())))
