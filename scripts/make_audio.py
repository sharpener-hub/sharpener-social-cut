#!/usr/bin/env python3
"""สร้างเสียงเอฟเฟกต์และเพลงพื้นหลังแบบสังเคราะห์ด้วยโค้ด (ต้นฉบับของ Sharpener ไม่ได้ใช้ตัวอย่างเสียงของใคร)
ผลลัพธ์: assets/audio/*.mp3 และ data/audio.generated.json
ต้องมี numpy และ ffmpeg:  python3 scripts/make_audio.py
เป็นเสียงสังเคราะห์พื้นฐาน เหมาะเป็นพื้นหลังเบาๆ ใต้เสียงพูดและเสียงเอฟเฟกต์ประกอบ ไม่ใช่เพลงสตูดิโอ
"""
import json
import pathlib
import subprocess
import sys
import tempfile
import wave

import numpy as np

SR = 44100
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "audio"


# ---------- ตัวช่วย ----------
def ntime(d):
    return int(SR * d)


def rng(seed):
    return np.random.default_rng(seed)


def hz(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def decay(n, tau):
    return np.exp(-np.arange(n) / SR / tau)


def sweep(f0, f1, d, expo=True):
    n = ntime(d)
    x = np.linspace(0, 1, n)
    f = f0 * (f1 / f0) ** x if expo else f0 + (f1 - f0) * x
    return np.sin(2 * np.pi * np.cumsum(f) / SR)


def lowpass(x, k):
    return np.convolve(x, np.ones(k) / k, mode="same")


def fade(x, a=0.004, b=0.01):
    x = x.copy()
    na, nb = ntime(a), ntime(b)
    if na:
        x[:na] *= np.linspace(0, 1, na)
    if nb:
        x[-nb:] *= np.linspace(1, 0, nb)
    return x


def norm(x, peak):
    m = np.max(np.abs(x))
    return x * (peak / m) if m > 0 else x


def place(buf, sig, start_s):
    i = ntime(start_s)
    j = min(len(buf), i + len(sig))
    if i < len(buf):
        buf[i:j] += sig[: j - i]


def fold(buf, length):
    """ทำให้ลูปต่อเนื่อง: เอาหางเสียงที่ล้นไปรวมกับต้นไฟล์"""
    out = buf[:length].copy()
    tail = buf[length:]
    out[: len(tail)] += tail
    return out


# ---------- เสียงเอฟเฟกต์ ----------
def sfx_whoosh(d=0.8, seed=1):
    n = ntime(d)
    noise = rng(seed).standard_normal(n)
    low = lowpass(noise, 120)
    high = noise - lowpass(noise, 8)
    x = np.linspace(0, 1, n)
    mix = np.sin(np.pi * x) ** 1.5
    sig = low * 3.0 * (1 - mix) + high * 0.5 * mix
    return fade(sig * np.sin(np.pi * x) ** 2, 0.01, 0.05)


def sfx_swipe():
    return sfx_whoosh(0.28, 2)


def sfx_pop():
    n = ntime(0.14)
    return fade(sweep(700, 220, 0.14) * decay(n, 0.04), 0.001, 0.02)


def sfx_click():
    n = ntime(0.06)
    burst = rng(3).standard_normal(n) * decay(n, 0.004)
    tone = sweep(2200, 1500, 0.06) * decay(n, 0.012)
    return fade(burst * 0.7 + tone * 0.6, 0.0005, 0.01)


def sfx_ding():
    d = 1.6
    n = ntime(d)
    out = np.zeros(n)
    for r, a, tau in ((1, 1.0, 0.7), (2.76, 0.5, 0.35), (5.4, 0.25, 0.2), (8.93, 0.12, 0.12)):
        t = np.arange(n) / SR
        out += a * np.sin(2 * np.pi * 880 * r * t) * decay(n, tau)
    return fade(out, 0.002, 0.05)


def sfx_success():
    d = 1.3
    buf = np.zeros(ntime(d))
    for i, m in enumerate((72, 76, 79, 84)):
        n = ntime(0.5)
        t = np.arange(n) / SR
        note = (np.sin(2 * np.pi * hz(m) * t) + 0.3 * np.sin(2 * np.pi * hz(m) * 2 * t)) * decay(n, 0.18)
        place(buf, fade(note, 0.003, 0.02), 0.11 * i)
    return buf


def sfx_riser():
    d = 2.2
    n = ntime(d)
    x = np.linspace(0, 1, n)
    noise = rng(4).standard_normal(n)
    low = lowpass(noise, 60)
    high = noise - lowpass(noise, 6)
    sig = low * 2.0 * (1 - x) + high * 0.4 * x
    tone = sweep(180, 1400, d) * 0.6
    return fade((sig + tone) * (x ** 2.2), 0.01, 0.01)


def sfx_impact():
    d = 1.2
    n = ntime(d)
    thump = sweep(95, 34, d) * decay(n, 0.28)
    burst = lowpass(rng(5).standard_normal(n), 14) * decay(n, 0.05) * 3.0
    return fade(thump + burst, 0.001, 0.05)


def sfx_typewriter():
    d = 1.1
    buf = np.zeros(ntime(d))
    r = rng(6)
    t0 = 0.0
    while t0 < d - 0.1:
        c = sfx_click() * (0.6 + 0.4 * r.random())
        place(buf, c, t0)
        t0 += 0.06 + 0.07 * r.random()
    return buf


def sfx_notify():
    buf = np.zeros(ntime(0.5))
    for i, f in enumerate((784, 1047)):
        n = ntime(0.2)
        t = np.arange(n) / SR
        place(buf, fade(np.sin(2 * np.pi * f * t) * decay(n, 0.09), 0.003, 0.02), 0.13 * i)
    return buf


def sfx_glitch():
    r = rng(7)
    parts = []
    for _ in range(11):
        n = ntime(0.03 + 0.03 * r.random())
        f = 120 * 2 ** (r.integers(0, 40) / 6)
        t = np.arange(n) / SR
        s = np.sign(np.sin(2 * np.pi * f * t)) * 0.5
        parts.append(fade(s, 0.0005, 0.002))
        parts.append(np.zeros(ntime(0.005)))
    return np.concatenate(parts)


SFX = [
    # id, ไฟล์, ชื่อไทย, ฟังก์ชัน, ใช้เมื่อ, peak
    ("whoosh", "sfx-whoosh", "วูช (เปลี่ยนฉาก)", sfx_whoosh, "เปลี่ยนฉาก / ภาพเลื่อนเข้า", 0.7),
    ("swipe", "sfx-swipe", "ปัดสั้น", sfx_swipe, "ข้อความหรือการ์ดเลื่อนเข้าเร็วๆ", 0.7),
    ("pop", "sfx-pop", "ป๊อป", sfx_pop, "สติกเกอร์ ป้ายเด้ง", 0.7),
    ("click", "sfx-click", "คลิก", sfx_click, "กดปุ่ม ติ๊กถูก", 0.7),
    ("ding", "sfx-ding", "ติ๊ง (กระดิ่ง)", sfx_ding, "ไฮไลต์ เน้นประเด็น", 0.6),
    ("success", "sfx-success", "สำเร็จ", sfx_success, "จบขั้นตอน ผลลัพธ์พร้อม", 0.6),
    ("riser", "sfx-riser", "ไรเซอร์ (เร้าอารมณ์)", sfx_riser, "ก่อนเฉลย / ก่อนฮุกใหญ่", 0.7),
    ("impact", "sfx-impact", "กระแทก", sfx_impact, "ตอนข้อความพุ่งเข้า ซูมกระแทก", 0.8),
    ("typewriter", "sfx-typewriter", "พิมพ์ดีด", sfx_typewriter, "ข้อความทยอยขึ้นทีละตัว", 0.6),
    ("notify", "sfx-notify", "แจ้งเตือน", sfx_notify, "ข้อความเด้ง ตัวเลขใหม่", 0.6),
    ("glitch", "sfx-glitch", "กลิตช์", sfx_glitch, "สไตล์ VHS / ไซเบอร์", 0.5),
]


# ---------- เพลงพื้นหลัง (ลูปต่อเนื่อง) ----------
def bars_len(bpm, bars):
    return ntime(bars * 4 * 60.0 / bpm)


def bed_calm_pad():
    bpm, bars = 70, 8
    L = bars_len(bpm, bars)
    buf = np.zeros(L + ntime(3))
    bar = 4 * 60.0 / bpm
    chords = [(57, 60, 64, 67), (53, 57, 60, 64), (48, 52, 55, 59), (55, 59, 62, 64)]
    for i, ch in enumerate(chords):
        start = i * 2 * bar
        dur = 2 * bar + 1.2
        n = ntime(dur)
        t = np.arange(n) / SR
        env = np.minimum(1, t / 0.9) * np.minimum(1, (dur - t) / 1.2)
        env = np.clip(env, 0, 1) ** 1.2
        for m in ch:
            for det in (0.997, 1.003):
                f = hz(m) * det
                voice = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t) + 0.12 * np.sin(2 * np.pi * 3 * f * t)
                place(buf, voice * env * 0.12, start)
        bass = np.sin(2 * np.pi * hz(ch[0] - 12) * t) * env * 0.35
        place(buf, bass, start)
    return fold(buf, L)


def bed_bright_pluck():
    bpm, bars = 108, 8
    L = bars_len(bpm, bars)
    buf = np.zeros(L + ntime(2))
    beat = 60.0 / bpm
    prog = [(60, (60, 64, 67)), (55, (55, 59, 62)), (57, (57, 60, 64)), (53, (53, 57, 60))]
    for b in range(bars):
        root, tri = prog[(b // 2) % 4]
        for e in range(8):                     # โน้ต 8th
            m = tri[(0, 1, 2, 1, 0, 1, 2, 1)[e]] + 12
            n = ntime(0.5)
            t = np.arange(n) / SR
            f = hz(m)
            pl = sum(np.sin(2 * np.pi * f * k * t) / (k * k) for k in (1, 3, 5)) * decay(n, 0.16)
            place(buf, fade(pl, 0.004, 0.01) * 0.22, (b * 4 + e / 2) * beat)
        for q in range(4):                      # คิก
            n = ntime(0.25)
            place(buf, sweep(130, 48, 0.25) * decay(n, 0.09) * 0.55, (b * 4 + q) * beat)
        for q in range(4):                      # ไฮแฮต ตีจังหวะหลัง
            n = ntime(0.08)
            h = rng(100 + b * 4 + q).standard_normal(n)
            h = (h - lowpass(h, 5)) * decay(n, 0.02)
            place(buf, h * 0.12, (b * 4 + q + 0.5) * beat)
        place(buf, np.sin(2 * np.pi * hz(root - 24) * np.arange(ntime(2 * beat)) / SR) * decay(ntime(2 * beat), 0.8) * 0.4, b * 4 * beat)
    return fold(buf, L)


def bed_tech_pulse():
    bpm, bars = 100, 8
    L = bars_len(bpm, bars)
    buf = np.zeros(L + ntime(1))
    beat = 60.0 / bpm
    roots = [45, 45, 41, 43]                    # A F G
    for b in range(bars):
        root = roots[(b // 2) % 4]
        for e in range(8):
            n = ntime(0.26)
            t = np.arange(n) / SR
            f = hz(root - 12 + (12 if e % 4 == 3 else 0))
            v = (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t)) * decay(n, 0.11)
            place(buf, fade(v, 0.003, 0.01) * 0.5, (b * 4 + e / 2) * beat)
        for s in range(16):
            n = ntime(0.05)
            h = rng(300 + b * 16 + s).standard_normal(n)
            h = (h - lowpass(h, 4)) * decay(n, 0.012)
            place(buf, h * (0.1 if s % 2 else 0.05), (b * 4 + s / 4) * beat)
        for q in (0, 2):
            n = ntime(0.2)
            place(buf, sweep(110, 42, 0.2) * decay(n, 0.07) * 0.5, (b * 4 + q) * beat)
        if b % 2 == 0:
            n = ntime(2 * beat * 4)
            t = np.arange(n) / SR
            env = np.minimum(1, t / 0.4) * np.minimum(1, (n / SR - t) / 0.8)
            pad = sum(np.sin(2 * np.pi * hz(root + 12 + iv) * t) for iv in (0, 7, 12)) * env * 0.05
            place(buf, pad, b * 4 * beat)
    return fold(buf, L)


def bed_warm_keys():
    bpm, bars = 80, 8
    L = bars_len(bpm, bars)
    buf = np.zeros(L + ntime(3))
    beat = 60.0 / bpm
    chords = [(50, 57, 60, 64), (55, 59, 62, 65), (48, 55, 59, 64), (57, 60, 64, 67)]
    for b in range(bars):
        ch = chords[(b // 2) % 4]
        for e in range(8):
            m = ch[(0, 1, 2, 3, 2, 1, 2, 3)[e]] + (12 if e in (3, 7) else 0)
            n = ntime(1.8)
            t = np.arange(n) / SR
            f = hz(m)
            env = decay(n, 0.55)
            idx = 1.1 * decay(n, 0.25)
            v = np.sin(2 * np.pi * f * t + idx * np.sin(2 * np.pi * f * 2 * t)) * env
            place(buf, fade(v, 0.004, 0.02) * 0.2, (b * 4 + e / 2) * beat)
        n = ntime(8 * beat)
        t = np.arange(n) / SR
        place(buf, np.sin(2 * np.pi * hz(ch[0] - 12) * t) * decay(n, 3.5) * 0.3, (b * 4) * beat)
    return fold(buf, L)


BEDS = [
    ("calm-pad", "bed-calm-pad", "สงบ นุ่มนวล (แพด)", bed_calm_pad, ["สงบ", "ให้ความรู้", "สุขภาพ/สปา"], 0.4),
    ("bright-pluck", "bed-bright-pluck", "สดใส จังหวะเบา", bed_bright_pluck, ["สดใส", "สินค้า", "ไลฟ์สไตล์"], 0.4),
    ("tech-pulse", "bed-tech-pulse", "เทคโนโลยี พัลส์เบส", bed_tech_pulse, ["ล้ำสมัย", "สอนเทค", "ธุรกิจ"], 0.4),
    ("warm-keys", "bed-warm-keys", "อบอุ่น คีย์บอร์ด", bed_warm_keys, ["อบอุ่น", "เล่าเรื่อง", "คาเฟ่"], 0.4),
]


# ---------- เขียนไฟล์ ----------
def write_wav(path, x):
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def to_mp3(wav, mp3, kbps):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-codec:a", "libmp3lame",
                    "-b:a", "%dk" % kbps, "-ac", "1", str(mp3)], check=True)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    items = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        for kind, rows in (("sfx", SFX), ("bed", BEDS)):
            for row in rows:
                if kind == "sfx":
                    id_, fname, th, fn, use, peak = row
                    tags = [use]
                else:
                    id_, fname, th, fn, tags, peak = row
                    use = "เพลงพื้นหลังลูปได้ต่อเนื่อง"
                x = norm(fn(), peak)
                wav = tmp / (fname + ".wav")
                write_wav(wav, x)
                mp3 = OUT / (fname + ".mp3")
                to_mp3(wav, mp3, 64 if kind == "sfx" else 96)
                items.append({
                    "id": id_, "kind": kind, "th": th, "file": "audio/" + fname + ".mp3",
                    "duration_s": round(len(x) / SR, 2), "tags": tags, "use": use,
                    "loop": kind == "bed",
                    "license": "original", "redistribution": True,
                    "source": "สร้างโดย Sharpener ด้วย scripts/make_audio.py (เสียงสังเคราะห์ ไม่ใช้ตัวอย่างเสียงของผู้อื่น)",
                })
    (ROOT / "data" / "audio.generated.json").write_text(
        json.dumps({"generated_by": "scripts/make_audio.py", "items": items}, ensure_ascii=False, indent=2), encoding="utf-8")
    print("สร้าง %d ไฟล์ใน %s" % (len(items), OUT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
