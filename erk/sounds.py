"""Hatırlatma sesleri: dışarıdan dosya yok, WAV'lar burada sentezlenir (APP_DIR\\sounds) ve winsound ile çalınır.
Testte / offscreen'de (QT_QPA_PLATFORM=offscreen) ya da ERK_MUTE=1 iken çalınmaz, yalnızca dosya üretilir.

Sürüm 4 (stereo): hepsi FM kalimba ailesi (kullanıcı tiz sesleri sevmedi), sağa-sola yayılım ve küçük bir oda yankısı (Schroeder).
numpy pakete girmediği için saf Python; her ses bir kez üretilip diske yazılır (dosya adında VERSION)."""
import math
import os
import struct
import wave

from .config import APP_DIR

RATE = 44100
VERSION = 5                     # sentez değişince artır: eski önbellek dosyaları yeniden üretilir
SOUNDS = ("chime", "soft", "drop", "rise", "alarm", "system", "none")
SYNTH = ("chime", "soft", "drop", "rise", "alarm")
SOUND_DIR = os.path.join(APP_DIR, "sounds")
TAU = 2 * math.pi


# ------------------------------------------------------------ ses kaynakları (mono örnek listeleri)
def _fm(freq, dur, ratio, index, decay, idecay, attack=0.002):
    """FM ses: taşıyıcı freq, modülatör freq*ratio; parlaklık (index) sesten hızlı söner → zil / kalimba."""
    n = int(RATE * dur)
    fm = freq * ratio
    out = [0.0] * n
    for i in range(n):
        tt = i / RATE
        env = math.exp(-decay * tt) * min(1.0, tt / attack)
        out[i] = env * math.sin(TAU * freq * tt + index * math.exp(-idecay * tt) * math.sin(TAU * fm * tt))
    return out


def _kalimba(freq, dur):
    """Sıcak, yuvarlak tıngırtı: oran 4'te çok kısa parlaklık, gövde uzun söner."""
    a = _fm(freq, dur, 4.0, 1.1, 4.5, 30.0, attack=0.004)
    b = _fm(freq * 0.5, dur, 1.0, 0.3, 5.5, 10.0, attack=0.006)     # alt oktav gövde
    return [x + 0.35 * y for x, y in zip(a, b)]



# ------------------------------------------------------------ karıştırma, yayılım, yankı
def _place(parts, total):
    """parts = [(başlangıç sn, örnekler, kazanç, pan -1..1)] → (L, R)."""
    n = int(RATE * total)
    L, R = [0.0] * n, [0.0] * n
    for start, samples, gain, pan in parts:
        o = int(RATE * start)
        gl = gain * math.cos((pan + 1) * math.pi / 4)        # eşit güçte pan
        gr = gain * math.sin((pan + 1) * math.pi / 4)
        for i, v in enumerate(samples):
            j = o + i
            if j >= n:
                break
            L[j] += v * gl
            R[j] += v * gr
    return L, R


def _comb(x, d, fb, damp):
    y = [0.0] * len(x)
    buf = [0.0] * d
    k = 0
    lp = 0.0
    for i, v in enumerate(x):
        out = buf[k]
        lp = out * (1 - damp) + lp * damp
        buf[k] = v + lp * fb
        k = k + 1 if k + 1 < d else 0
        y[i] = out
    return y


def _allpass(x, d, g=0.5):
    y = [0.0] * len(x)
    buf = [0.0] * d
    k = 0
    for i, v in enumerate(x):
        b = buf[k]
        out = -v + b
        buf[k] = v + b * g
        k = k + 1 if k + 1 < d else 0
        y[i] = out
    return y


def _reverb(x, room, spread):
    """Küçük Schroeder yankısı (Freeverb gecikmeleri, 44.1 kHz). spread: sağ kanal için gecikme kayması."""
    combs = (1116, 1188, 1277, 1356)
    acc = [0.0] * len(x)
    for d in combs:
        c = _comb(x, d + spread, room, 0.3)
        for i, v in enumerate(c):
            acc[i] += v
    for d in (556, 341):
        acc = _allpass(acc, d + spread)
    return [v * 0.18 for v in acc]


def _lowpass(x, cutoff):
    """İki kademe tek kutuplu alçak geçiren: üst tonların keskinliğini alır."""
    k = 1 - math.exp(-TAU * cutoff / RATE)
    for _ in range(2):
        y, prev = [0.0] * len(x), 0.0
        for i, v in enumerate(x):
            prev += k * (v - prev)
            y[i] = prev
        x = y
    return x


def _finish(L, R, wet, room=0.78):
    """Yankı ekle, uçları yumuşat, en yüksek örneği 1'e göre ölçekle (kanal oranı korunur)."""
    if wet > 0:
        rl, rr = _reverb(L, room, 0), _reverb(R, room, 23)
        L = [a + wet * b for a, b in zip(L, rl)]
        R = [a + wet * b for a, b in zip(R, rr)]
    L, R = _lowpass(L, 3500.0), _lowpass(R, 3500.0)
    n = len(L)
    fade = int(RATE * 0.08)
    for i in range(fade):                                     # sondaki yankı kuyruğu tıkırdamasın
        g = i / fade
        L[n - 1 - i] *= g
        R[n - 1 - i] *= g
    peak = max(1e-9, max(max(abs(v) for v in L), max(abs(v) for v in R)))
    return [v / peak for v in L], [v / peak for v in R]


def synth_stereo(name):
    """(L, R) örnek listeleri, tepe = 1 (ses düzeyi yazarken uygulanır)."""
    # Kullanıcı en az rahatsız edeni Kalimba (soft) buldu: hepsi aynı aileden, pes ve yumuşak.
    # Diğer dördü kısa (≤ 0,8 sn), bir oktav pes, az notalı, az yankılı (kullanıcı isteği).
    if name == "chime":       # iki nota Do3 → Sol3, soldan sağa
        L, R = _place([(0.0, _kalimba(130.8, 0.7), 0.65, -0.3), (0.11, _kalimba(196.0, 0.65), 0.6, 0.3)], 0.8)
        return _finish(L, R, 0.15)
    if name == "soft":        # sıcak kalimba ikilisi Mi4 + Si4, ortada, az yankı
        L, R = _place([(0.0, _kalimba(329.6, 1.3), 0.7, -0.15), (0.045, _kalimba(493.9, 1.1), 0.45, 0.2)], 1.5)
        return _finish(L, R, 0.35)
    if name == "drop":        # tek, derin nota La2 (en sakini)
        L, R = _place([(0.0, _kalimba(110.0, 0.6), 0.8, 0.0)], 0.65)
        return _finish(L, R, 0.12)
    if name == "rise":        # tamamlandı hissi: iki nota Do3 → Mi3
        L, R = _place([(0.0, _kalimba(130.8, 0.6), 0.6, -0.3), (0.09, _kalimba(164.8, 0.65), 0.65, 0.3)], 0.75)
        return _finish(L, R, 0.15)
    if name == "alarm":       # önemli işler: Sol3 + Re4 ikilisi bir kez, diğerlerinden belirgin
        L, R = _place([(0.0, _kalimba(196.0, 0.7), 0.7, -0.2), (0.04, _kalimba(293.7, 0.65), 0.55, 0.2)], 0.8)
        return _finish(L, R, 0.15, room=0.7)
    return [], []


def synth(name, volume=0.7):
    """Mono örnek listesi (-1..1); eski çağrılar için."""
    L, R = synth_stereo(name)
    a = max(0.0, min(1.0, volume)) * 0.9
    return [a * (x + y) / 2 for x, y in zip(L, R)]


# ------------------------------------------------------------ dosya ve çalma
def path_for(name, volume):
    v = int(round(max(0.0, min(1.0, volume)) * 100))
    return os.path.join(SOUND_DIR, f"{name}-v{VERSION}-{v}.wav")


def ensure(name, volume=0.7):
    """Sesi diske yazar (yoksa) ve yolunu döndürür; system / none için None."""
    if name not in SYNTH:
        return None
    p = path_for(name, volume)
    if os.path.exists(p):
        return p
    os.makedirs(SOUND_DIR, exist_ok=True)
    L, R = synth_stereo(name)
    a = max(0.0, min(1.0, volume)) * 0.9 * 32767
    frames = bytearray()
    for x, y in zip(L, R):
        frames += struct.pack("<hh", int(x * a), int(y * a))
    tmp = p + ".tmp"
    with wave.open(tmp, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(bytes(frames))
    os.replace(tmp, p)
    _prune(name, p)
    return p


def _prune(name, keep):
    """Aynı sesin eski sürüm dosyalarını sil (APP_DIR\\sounds yalnızca önbellek)."""
    try:
        for f in os.listdir(SOUND_DIR):
            full = os.path.join(SOUND_DIR, f)
            if f.startswith(name + "-") and f.endswith(".wav") and f"-v{VERSION}-" not in f and full != keep:
                os.remove(full)
    except OSError:
        pass


def muted():
    return os.environ.get("ERK_MUTE") == "1" or os.environ.get("QT_QPA_PLATFORM") == "offscreen"


def play(name, volume=0.7):
    """Çalar (arka planda). Çalınacak bir şey yoksa ya da sessizse False."""
    if name == "none":
        return False
    p = ensure(name, volume)
    if muted():
        return False
    try:
        import winsound
        if name == "system" or p is None:
            winsound.PlaySound("SystemNotification", winsound.SND_ALIAS | winsound.SND_ASYNC)
        else:
            winsound.PlaySound(p, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        return True
    except (ImportError, RuntimeError, OSError):
        return False
