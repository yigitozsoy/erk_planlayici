"""3B vücut kare paketi: assets/muscle-body/Body.OBJ (veya anatomy.OBJ) modelinden erk/assets/body_frames.zip üretir.

    python packaging/make_body.py [model.OBJ ya da .zip] [--preview yol.png]

Model depoda yok; lisansı belli olmadığından paket de .gitignore'da. Paket yoksa uygulama body3d.Body3D'yi kullanır.

Adımlar (numpy + Pillow gerekir, uygulamanın kendisi gerektirmez):
  1. OBJ oku, 180 cm'ye (y yukarı, yüz +z) hizala; Body.OBJ için boyun üstünden (y=155.5) temiz kes + üst kapağı kapat.
  2. Kaslara ayır: SEEDS'teki yüzey noktalarına (x, y, yön) en yakınlık; sonra komşu çoğunluğuyla yumuşat.
  3. 72 açı (5°) için nokta serpme + z-tampon ile çiz; piksel = 1 + kas × 13 + gölge (Bayer titreme).
     Uygulamada renk tablosu değiştirilerek boyanır (body3d.ModelView).
"""
import io
import json
import math
import os
import sys
import time
import zipfile

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = next((p for p in (os.path.join(ROOT, "assets", "muscle-body", "Body.OBJ"),
                        os.path.join(ROOT, "assets", "muscle-body", "anatomy.OBJ"),
                        os.path.join(ROOT, "muscle-body", "source", "zremesh anatomy muhammet.zip"))
            if os.path.exists(p)), os.path.join(ROOT, "assets", "muscle-body", "Body.OBJ"))
OUT = os.path.join(ROOT, "erk", "assets", "body_frames.zip")
OUT_CLASSIC = os.path.join(ROOT, "erk", "assets", "body_frames_classic.zip")
SRC_CLASSIC = os.path.join(ROOT, "assets", "muscle-body", "anatomy.OBJ")

KEYS = ["skin", "chest", "front_delts", "side_delts", "rear_delts", "biceps", "triceps", "forearms", "abs",
        "obliques", "traps", "lats", "upper_back", "lower_back", "glutes", "quads", "hamstrings", "adductors", "calves"]
NS = 13                                  # gölge basamağı (19 × 13 + 1 ≤ 256)
N_FR, W, H, PITCH = 72, 600, 820, 5
NECK_CUT_Y = 154.5                       # boyun kaslarının hemen üstü (başsız heykel görünümü)

# anatomy.OBJ (klasik kaslı model, başlı) için kas tohumları
SEEDS_CLASSIC = {
    "traps": [(6, 155, "back"), (11, 152, "back"), (16, 149, "back"), (4, 145, "back"), (9, 154, "front"),
              (14, 151, "front"), (0, 138, "back"), (3, 130, "back"), (8, 143, "back"), (19, 148, "back")],
    "front_delts": [(25, 140, "front"), (23, 136, "front"), (27, 143, "front")],
    "side_delts": [(31, 138, "out"), (30, 133, "out"), (30, 143, "out")],
    "rear_delts": [(26, 141, "back"), (27, 135, "back")],
    "chest": [(6, 138, "front"), (12, 140, "front"), (5, 130, "front"), (12, 129, "front"), (18, 135, "front"),
              (17, 140, "front"), (20, 131, "front")],
    "biceps": [(28, 124, "front"), (30, 117, "front"), (31, 112, "front")],
    "triceps": [(28, 125, "back"), (31, 118, "back"), (35, 121, "out"), (33, 112, "back"), (30, 128, "back")],
    "forearms": [(33, 103, "front"), (34, 96, "front"), (34, 101, "back"), (37, 98, "out"), (31, 99, "in"),
                 (35, 92, "back"), (33, 90, "front")],
    "abs": [(3, 123, "front"), (3, 116, "front"), (3, 108, "front"), (3, 100, "front"), (7, 121, "front"),
            (7, 112, "front"), (7, 104, "front"), (9, 117, "front"), (9, 109, "front"), (8, 101, "front")],
    "obliques": [(14, 116, "front"), (16, 110, "out"), (13, 106, "front"), (16, 118, "out"), (15, 124, "front"),
                 (15, 102, "out")],
    "lats": [(13, 125, "back"), (18, 121, "out"), (13, 116, "back"), (18, 128, "back"), (10, 113, "back"),
             (16, 115, "back"), (10, 121, "back"), (14, 109, "back"), (17, 112, "out"), (17, 124, "out"),
             (8, 116, "back"), (5, 117, "back"), (8, 111, "back")],
    "upper_back": [(8, 136, "back"), (16, 136, "back"), (11, 131, "back"), (21, 134, "back")],
    "lower_back": [(3, 104, "back"), (4, 98, "back"), (6, 109, "back")],
    "glutes": [(8, 92, "back"), (14, 90, "back"), (7, 85, "back"), (18, 93, "out"), (13, 84, "back")],
    "quads": [(12, 76, "front"), (15, 68, "front"), (11, 61, "front"), (19, 62, "out"), (9, 55, "front"),
              (14, 53, "front"), (19, 72, "out")],
    "adductors": [(4, 76, "in"), (6, 68, "in"), (5, 80, "front"), (7, 62, "in")],
    "hamstrings": [(12, 74, "back"), (14, 63, "back"), (10, 58, "back"), (8, 68, "back"), (17, 57, "back")],
    "calves": [(16, 37, "back"), (19, 34, "back"), (12, 34, "in"), (22, 33, "out"), (16, 28, "back"),
               (15, 43, "back"), (19, 42, "back"), (13, 41, "in"), (22, 40, "out")],
    "skin": [(0, 172, "front"), (0, 172, "back"), (6, 168, "out"), (0, 162, "front"), (0, 155, "front"),
             (4, 158, "front"), (0, 160, "back"), (1, 85, "front"), (4, 90, "front"), (16, 47, "front"),
             (20, 46, "out"), (11, 46, "in"), (16, 32, "front"), (17, 22, "front"), (18, 14, "front"),
             (19, 13, "back"), (22, 18, "out"), (16, 18, "in"), (21, 3, "front"), (20, 3, "back"),
             (32, 84, "front"), (33, 84, "back"), (36, 85, "out"), (29, 85, "in"), (10, 94, "front"),
             (15, 95, "front"), (19, 92, "front"), (19, 96, "out")],
}

# Body.OBJ (A-poz, 180 cm normalize, başsız kesim) için kas tohumları:
# [(x, y, yön)] sağ taraf; x ≠ 0 olanlar aynalanır. yön: front / back / out / in.
SEEDS_BODY = {
    "traps": [(4, 152, "back"), (10, 151, "back"), (16, 148, "back"), (4, 144, "back"), (9, 144, "back"),
              (15, 144, "back"), (0, 138, "back"), (3, 132, "back"), (8, 152, "front"), (13, 149, "front"),
              (18, 146, "back")],
    "front_delts": [(23, 142, "front"), (25, 138, "front"), (27, 135, "front"), (21, 144, "front")],
    "side_delts": [(28, 142, "out"), (30, 138, "out"), (31, 134, "out"), (26, 145, "out")],
    "rear_delts": [(24, 142, "back"), (27, 138, "back"), (29, 134, "back")],
    "chest": [(5, 139, "front"), (12, 140, "front"), (18, 138, "front"), (5, 131, "front"), (12, 130, "front"),
              (18, 131, "front"), (16, 135, "front")],
    "biceps": [(31, 129, "front"), (34, 124, "front"), (37, 119, "front"), (33, 123, "in")],
    "triceps": [(32, 129, "back"), (35, 124, "back"), (38, 119, "back"), (36, 126, "out"), (38, 122, "out")],
    "forearms": [(42, 113, "front"), (46, 107, "front"), (50, 102, "front"), (43, 113, "back"), (47, 107, "back"),
                 (50, 101, "back"), (45, 110, "out"), (49, 104, "out"), (44, 108, "in")],
    "abs": [(3, 124, "front"), (3, 116, "front"), (3, 108, "front"), (3, 100, "front"), (7, 122, "front"),
            (7, 114, "front"), (7, 106, "front"), (7, 99, "front")],
    "obliques": [(14, 122, "front"), (16, 116, "out"), (15, 110, "front"), (16, 108, "out"), (14, 102, "front"),
                 (16, 101, "out")],
    "lats": [(11, 128, "back"), (17, 126, "back"), (19, 123, "out"), (10, 120, "back"), (16, 118, "back"),
             (18, 116, "out"), (9, 112, "back"), (14, 111, "back"), (17, 110, "out"), (6, 116, "back")],
    "upper_back": [(8, 138, "back"), (15, 138, "back"), (11, 133, "back"), (19, 136, "back")],
    "lower_back": [(3, 105, "back"), (4, 99, "back"), (6, 107, "back"), (7, 101, "back")],
    "glutes": [(7, 92, "back"), (14, 91, "back"), (17, 90, "back"), (7, 84, "back"), (14, 83, "back"),
               (16, 84, "back")],
    "quads": [(11, 78, "front"), (16, 76, "front"), (19, 73, "out"), (11, 66, "front"), (17, 64, "out"),
              (10, 57, "front"), (15, 56, "front"), (18, 58, "out")],
    "adductors": [(5, 76, "in"), (6, 68, "in"), (6, 79, "front"), (7, 61, "in")],
    "hamstrings": [(11, 75, "back"), (16, 72, "back"), (11, 64, "back"), (15, 62, "back"), (10, 56, "back"),
                   (14, 56, "back")],
    "calves": [(13, 41, "back"), (17, 39, "back"), (19, 36, "out"), (10, 36, "in"), (13, 33, "back"),
               (16, 31, "back"), (13, 25, "back")],
    "skin": [(0, 153, "front"), (3, 153, "front"),
             (0, 88, "front"), (6, 91, "front"), (12, 92, "front"), (17, 94, "front"), (19, 95, "out"),
             (3, 83, "front"), (52, 94, "front"), (53, 94, "back"), (56, 92, "out"), (52, 87, "front"),
             (54, 87, "back"), (13, 48, "front"), (17, 48, "out"), (9, 48, "in"), (13, 48, "back"),
             (13, 34, "front"), (14, 24, "front"), (14, 15, "front"), (15, 14, "back"), (18, 16, "out"),
             (11, 16, "in"), (16, 4, "front"), (15, 4, "back"), (20, 4, "out")],
}


def load(path):
    if path.lower().endswith(".zip"):
        with zipfile.ZipFile(path) as zf:
            name = next(n for n in zf.namelist() if n.lower().endswith(".obj"))
            lines = io.TextIOWrapper(zf.open(name), encoding="utf-8", errors="replace")
            return _parse(lines)
    with open(path, encoding="utf-8", errors="replace") as fh:
        return _parse(fh)


def _parse(lines):
    V, F = [], []
    for line in lines:
        if line.startswith("v "):
            p = line.split()
            V.append((float(p[1]), float(p[2]), float(p[3])))
        elif line.startswith("f "):
            idx = [int(x.split("/")[0]) - 1 for x in line.split()[1:]]
            if len(idx) == 3:
                F.append(idx)
            elif len(idx) >= 4:
                F.append([idx[0], idx[1], idx[2]])
                F.append([idx[0], idx[2], idx[3]])
    return np.array(V, dtype=np.float64), np.array(F, dtype=np.int64)


def normalize(V):
    """Y yukarı, yüz +Z, ayak tabanı y=0, boy 180 cm, x ve z ortalı."""
    V = V.copy()
    ext = V.max(0) - V.min(0)
    up = int(np.argmax(ext))
    if up == 2:
        V = np.stack([V[:, 0], V[:, 2], -V[:, 1]], 1)
    elif up == 0:
        V = np.stack([V[:, 1], V[:, 0], V[:, 2]], 1)
    mn, mx = V.min(0), V.max(0)
    scale = 180.0 / (mx[1] - mn[1])
    V[:, 0] = (V[:, 0] - (mn[0] + mx[0]) / 2.0) * scale
    V[:, 1] = (V[:, 1] - mn[1]) * scale
    V[:, 2] = (V[:, 2] - (mn[2] + mx[2]) / 2.0) * scale
    feet = V[V[:, 1] < 6.0]
    if len(feet) and feet[:, 2].mean() < 0:
        V[:, 0] = -V[:, 0]
        V[:, 2] = -V[:, 2]
    return V


def cut_head(V, F, y_cut=NECK_CUT_Y):
    """y_cut üstündeki başı temizce keser ve boyun üstünü düz kapakla kapatır. → (V, F, cap_start)."""
    keep_f = (V[F, 1] <= y_cut).all(1)
    # Kesim düzlemini geçen üçgenlerin üst köşelerini y_cut'a indirerek pürüzsüz yatay kenar elde et
    cross = (V[F, 1] <= y_cut).any(1) & (~keep_f)
    F_keep = F[keep_f | cross].copy()
    V = V.copy()
    above = V[:, 1] > y_cut
    V[above, 1] = y_cut

    # Kullanılan köşeleri sıkıştır
    used = np.unique(F_keep)
    remap = np.full(len(V), -1, dtype=np.int64)
    remap[used] = np.arange(len(used))
    V = V[used]
    F_keep = remap[F_keep]

    # Üst kapak: y == y_cut üzerindeki sınır köşelerini açıya göre sıralayıp merkeze üçgenle bağla
    cap_start = len(F_keep)
    top_v = np.nonzero(V[:, 1] >= y_cut - 0.05)[0]
    if len(top_v) >= 3:
        cx, cz = V[top_v, 0].mean(), V[top_v, 2].mean()
        # Merkeze yakın iç köşeler değil, en dış çevreyi (her açı dilimindeki en uzak nokta) al
        ang = np.arctan2(V[top_v, 2] - cz, V[top_v, 0] - cx)
        rad = np.hypot(V[top_v, 0] - cx, V[top_v, 2] - cz)
        bins = 72
        bi = np.clip(((ang + math.pi) / (2 * math.pi) * bins).astype(np.int64), 0, bins - 1)
        ring = []
        for b in range(bins):
            m = np.nonzero(bi == b)[0]
            if len(m):
                ring.append(top_v[m[np.argmax(rad[m])]])
        if len(ring) >= 3:
            c_idx = len(V)
            V = np.vstack([V, [[cx, y_cut, cz]]])
            cap = [[c_idx, ring[(i + 1) % len(ring)], ring[i]] for i in range(len(ring))]
            F_keep = np.vstack([F_keep, np.array(cap, dtype=np.int64)])
    return V, F_keep, cap_start


def surface_point(V, x, y, how):
    m = np.abs(V[:, 1] - y) < 1.5
    if how in ("front", "back"):
        for r in (1.5, 3.0, 5.0, 8.0):
            mm = m & (np.abs(V[:, 0] - x) < r)
            if mm.any():
                break
        else:
            raise ValueError((x, y, how))
        idx = np.nonzero(mm)[0]
        return V[idx[np.argmax(V[idx, 2]) if how == "front" else np.argmin(V[idx, 2])]]
    for r in (4.0, 7.0, 10.0):
        idx = np.nonzero(m & (np.abs(V[:, 0] - x) < r))[0]
        if len(idx):
            break
    else:
        raise ValueError((x, y, how))
    zc = np.median(V[idx, 2])
    sub = idx[np.abs(V[idx, 2] - zc) < 4.0]
    if len(sub):
        idx = sub
    return V[idx[np.argmax(V[idx, 0]) if how == "out" else np.argmin(V[idx, 0])]]


def segment(V, F, seeds, cap_start=None):
    pts, lab = [], []
    for k, lst in seeds.items():
        for x, y, how in lst:
            for sx in ((1, -1) if x else (1,)):
                h = how if sx > 0 or how not in ("out", "in") else ("in" if how == "out" else "out")
                pts.append(surface_point(V, x * sx, y, h))
                lab.append(KEYS.index(k))
    pts, lab = np.array(pts), np.array(lab)
    C = V[F].mean(1)
    L = np.empty(len(C), np.int64)
    for a in range(0, len(C), 40000):
        d = ((C[a:a + 40000, None, :] - pts[None]) ** 2).sum(-1)
        L[a:a + 40000] = lab[d.argmin(1)]
    if cap_start is not None:
        L[cap_start:] = 0                 # boyun kapağı her zaman deri
    for _ in range(6):                    # sınırları yumuşat
        Hh = np.zeros((len(V), len(KEYS)), np.float32)
        for k in range(3):
            np.add.at(Hh, (F[:, k], L), 1.0)
        L = (Hh[F[:, 0]] + Hh[F[:, 1]] + Hh[F[:, 2]]).argmax(1)
        if cap_start is not None:
            L[cap_start:] = 0
    return L


def samples(V, F):
    """Üçgen başına 7 barisentrik örnek (büyük üçgenlerde bile boşluk kalmaz) + yumuşak köşe normalleri."""
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    VN = np.zeros_like(V)
    for k in range(3):
        np.add.at(VN, F[:, k], fn)
    VN /= np.linalg.norm(VN, axis=1, keepdims=True) + 1e-12
    Wt = np.array([
        [1 / 3, 1 / 3, 1 / 3],
        [0.72, 0.14, 0.14],
        [0.14, 0.72, 0.14],
        [0.14, 0.14, 0.72],
        [0.45, 0.45, 0.10],
        [0.45, 0.10, 0.45],
        [0.10, 0.45, 0.45],
    ], dtype=np.float64)
    P = np.einsum("sk,fkd->fsd", Wt, V[F]).reshape(-1, 3)
    N = np.einsum("sk,fkd->fsd", Wt, VN[F]).reshape(-1, 3)
    N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-12
    return P, N, np.repeat(np.arange(len(F)), len(Wt))


BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16.0 - 0.5


def frame(P, N, FACE, L, yaw, y_mid, scale):
    a, b = math.radians(yaw), math.radians(PITCH)
    ca, sa, cb, sb = math.cos(a), math.sin(a), math.cos(b), math.sin(b)
    x, y, z = P[:, 0], P[:, 1] - y_mid, P[:, 2]
    x1 = x * ca + z * sa
    z1 = -x * sa + z * ca
    y2 = y * cb - z1 * sb
    z2 = y * sb + z1 * cb
    nx, ny, nz = N[:, 0], N[:, 1], N[:, 2]
    nx1 = nx * ca + nz * sa
    nz1 = -nx * sa + nz * ca
    ny2 = ny * cb - nz1 * sb
    nz2 = ny * sb + nz1 * cb
    px = np.round(W / 2 + x1 * scale).astype(np.int64)
    py = np.round(H / 2 - y2 * scale).astype(np.int64)
    ok = (px >= 0) & (px < W) & (py >= 0) & (py < H)
    pix, dep = (py * W + px)[ok], z2[ok]
    order = np.lexsort((-dep, pix))
    pix_s = pix[order]
    first = np.r_[True, pix_s[1:] != pix_s[:-1]]
    sel = np.nonzero(ok)[0][order[first]]
    pp = pix_s[first]
    Lk = np.array([-0.45, 0.55, 0.70])
    Lk /= np.linalg.norm(Lk)
    n = np.stack([nx1[sel], ny2[sel], nz2[sel]], 1)
    key = np.clip(n @ Lk, 0, 1)
    fill = np.clip(n[:, 2], 0, 1)
    hv = Lk + np.array([0, 0, 1.0])
    hv /= np.linalg.norm(hv)
    spec = np.clip(n @ hv, 0, 1) ** 24
    sh = np.clip(0.10 + 0.60 * key + 0.30 * fill + 0.22 * spec, 0, 1)
    yy, xx = np.divmod(pp, W)
    q = np.clip(np.floor(sh * (NS - 1) + 0.5 + BAYER[yy % 4, xx % 4]), 0, NS - 1).astype(np.int64)
    idx = np.zeros(W * H, np.uint8)
    idx[pp] = (1 + L[FACE[sel]] * NS + q).astype(np.uint8)
    img = idx.reshape(H, W)
    for need in (6, 5, 4):                # modeldeki küçük delikleri komşu renkle kapat
        nb = np.stack([np.roll(np.roll(img, dy, 0), dx, 1) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx])
        fix = (img == 0) & ((nb > 0).sum(0) >= need)
        if fix.any():
            img[fix] = nb.max(0)[fix]
    return img


def _render_preview(P, N, FACE, L, y_mid, scale, out_path):
    """Ön / çapraz / arka: üst satır doğal gri (uygulama görünümü), alt satır renkli kas haritası."""
    # belirgin renkler (19 grup)
    palette = [
        (195, 195, 198),  # skin
        (230, 80, 75),    # chest
        (240, 150, 60),   # front_delts
        (245, 195, 65),   # side_delts
        (215, 120, 60),   # rear_delts
        (75, 185, 110),   # biceps
        (60, 155, 215),   # triceps
        (120, 195, 225),  # forearms
        (235, 115, 140),  # abs
        (195, 130, 210),  # obliques
        (165, 125, 220),  # traps
        (70, 180, 170),   # lats
        (110, 150, 220),  # upper_back
        (150, 180, 90),   # lower_back
        (220, 130, 95),   # glutes
        (235, 95, 85),    # quads
        (95, 175, 120),   # hamstrings
        (215, 175, 80),   # adductors
        (85, 150, 215),   # calves
    ]
    angles = (0, 35, 180)
    cw, ch = 300, 410
    canvas = Image.new("RGB", (cw * len(angles), ch * 2), (16, 16, 16))
    for i, yaw in enumerate(angles):
        idx = frame(P, N, FACE, L, yaw, y_mid, scale)
        m = idx > 0
        v = idx[m].astype(np.int32) - 1
        k = v // NS
        s = (v % NS) / (NS - 1.0)
        f_sh = 0.22 + 0.88 * s

        # üst satır: uygulama görünümü (deri açık gri, kaslar biraz daha koyu gri, göğüs+omuz vurgulu örnek)
        rgb1 = np.full((H, W, 3), 16, dtype=np.uint8)
        base = np.where(k == 0, 204.0, 156.0)
        lum = np.clip(base * f_sh, 0, 255).astype(np.uint8)
        rgb1[m, 0] = lum
        rgb1[m, 1] = lum
        rgb1[m, 2] = np.clip(lum.astype(np.int32) + 4, 0, 255).astype(np.uint8)
        canvas.paste(Image.fromarray(rgb1, "RGB").resize((cw, ch), Image.Resampling.LANCZOS), (i * cw, 0))

        # alt satır: 18 kas bölgesi renkli kontrol
        rgb2 = np.full((H, W, 3), 16, dtype=np.uint8)
        pal = np.array(palette, dtype=np.float64)[k]
        rgb2[m] = np.clip(pal * f_sh[:, None], 0, 255).astype(np.uint8)
        canvas.paste(Image.fromarray(rgb2, "RGB").resize((cw, ch), Image.Resampling.LANCZOS), (i * cw, ch))

    canvas.save(out_path)
    print("preview saved:", out_path)


def main():
    global W, H
    args = sys.argv[1:]
    preview = None
    classic = "--classic" in args
    if classic:
        args.remove("--classic")
    if "--preview" in args:
        pi = args.index("--preview")
        preview = args[pi + 1]
        args = args[:pi] + args[pi + 2:]
    src = args[0] if args else (SRC_CLASSIC if classic else SRC)
    out_zip = OUT_CLASSIC if classic else OUT
    t0 = time.time()
    V, F = load(src)
    if classic:
        W, H = 520, 860
        cap_start = None
        seeds = SEEDS_CLASSIC
    else:
        V = normalize(V)
        V, F, cap_start = cut_head(V, F, NECK_CUT_Y)
        seeds = SEEDS_BODY
    print("model", V.shape, F.shape, round(time.time() - t0, 1), "s")
    L = segment(V, F, seeds, cap_start=cap_start)
    print("muscles", dict(zip(KEYS, np.bincount(L, minlength=len(KEYS)).tolist())))
    P, N, FACE = samples(V, F)

    if classic:
        y_mid, scale = 91.0, (H - 20) / 186.0
    else:
        y_mid = float(V[:, 1].max() + V[:, 1].min()) / 2.0
        max_r = float(np.hypot(V[:, 0], V[:, 2]).max())
        scale = min((H - 28) / (V[:, 1].max() - V[:, 1].min() + 4.0), (W - 24) / (2.0 * max_r + 2.0))

    if preview:
        _render_preview(P, N, FACE, L, y_mid, scale, preview)
        return

    os.makedirs(os.path.dirname(out_zip), exist_ok=True)
    total = 0
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_STORED) as zf:
        zf.writestr("meta.json", json.dumps({"keys": KEYS, "shades": NS, "frames": N_FR, "w": W, "h": H,
                                             "step": 360 / N_FR, "source": os.path.basename(src)}))
        for i in range(N_FR):
            im = Image.fromarray(frame(P, N, FACE, L, i * 360.0 / N_FR, y_mid, scale), "P")
            im.putpalette([0, 0, 0] + [v for k in range(255) for v in (k, k, k)])
            b = io.BytesIO()
            im.save(b, "PNG", optimize=True, transparency=0)
            zf.writestr("f%02d.png" % i, b.getvalue())
            total += len(b.getvalue())
    print("written", out_zip, total // 1024, "KB", round(time.time() - t0, 1), "s")


if __name__ == "__main__":
    main()
