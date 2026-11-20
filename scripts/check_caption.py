#!/usr/bin/env python3
"""ตรวจแคปชันก่อนโพสต์: ความยาว แฮชแท็ก คำเสี่ยง และอายุของข้อมูลกฎ

ใช้:
  python3 check_caption.py --platform instagram --file captions/instagram.txt
  python3 check_caption.py --dir captions/            # ตรวจ instagram.txt tiktok.txt facebook.txt
  python3 check_caption.py --platform tiktok --file x.txt --method in_app

รหัสออก: 0 ผ่าน, 1 ไม่ผ่าน (เกินเพดาน/มีคำ severity=block), 2 ใช้งานผิด
ตัวเลขทั้งหมดอ่านจาก data/limits.json (ไม่ฝังในโค้ด)
"""
import argparse
import datetime
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
LIMITS = ROOT / "data" / "limits.json"
BANNED = ROOT / "data" / "banned-terms.json"

# \w ไม่ครอบคลุมสระ/วรรณยุกต์ไทย (หมวด Mn) จึงใส่ช่วง Thai ไว้เอง
HASHTAG = re.compile(r"(?<![\w#])#([\w฀-๿]+)", re.UNICODE)


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def measure(text):
    """คืนความยาวแบบอนุรักษ์: ค่าสูงสุดระหว่างจำนวน code point กับ UTF-16 unit
    (อีโมจิและอักขระนอก BMP นับเป็น 2 ใน UTF-16 ซึ่งบางแพลตฟอร์มใช้)"""
    t = text.replace("\r\n", "\n")
    cp = len(t)
    u16 = len(t.encode("utf-16-le")) // 2
    return {"code_points": cp, "utf16": u16, "effective": max(cp, u16)}


def hashtags(text):
    seen, out = set(), []
    for m in HASHTAG.finditer(text):
        tag = m.group(1)
        key = tag.casefold()
        if key not in seen:
            seen.add(key)
            out.append("#" + tag)
    return out


def staleness(limits, today):
    lv = limits.get("last_verified")
    days = limits.get("stale_after_days", 60)
    if not lv:
        return "ข้อมูลกฎใน limits.json ไม่มีวันที่ตรวจ ตรวจกฎแพลตฟอร์มล่าสุดก่อนใช้"
    age = (today - datetime.date.fromisoformat(lv)).days
    if age > days:
        return ("ข้อมูลกฎใน limits.json ตรวจล่าสุดเมื่อ %s (%d วันที่แล้ว เกิน %d วัน) "
                "ตรวจเพดานล่าสุดแล้วอัปเดตไฟล์ก่อนส่งงานลูกค้า" % (lv, age, days))
    return None


def _squash(s):
    return "".join(s.casefold().split())


def active_categories(banned, categories):
    """general เปิดเสมอ ที่เหลือเปิดตามที่เลือก"""
    cats = {"general"}
    cats.update(categories or [])
    return cats


def banned_hits(text, platform, banned, categories=None):
    hits = []
    low = _squash(text)
    cats = active_categories(banned, categories)
    for e in banned.get("entries", []):
        plats = e.get("platforms", ["all"])
        if "all" not in plats and platform not in plats:
            continue
        ecats = e.get("categories") or ["general"]
        if not cats.intersection(ecats):
            continue
        term = _squash(e.get("term", ""))
        if term and term in low:
            hits.append(e)
    return hits


def check(platform, text, method="safe", today=None, limits=None, banned=None, categories=None):
    limits = limits or load(LIMITS)
    banned = banned or load(BANNED)
    today = today or datetime.date.today()
    cfg = limits["platforms"].get(platform)
    if cfg is None:
        raise KeyError("ไม่รู้จักแพลตฟอร์ม: %s (มี: %s)" % (platform, ", ".join(limits["platforms"])))

    errors, warnings, info = [], [], []

    # ความยาว
    cap = cfg["caption_max_in_app"] if method == "in_app" else cfg["caption_max"]
    m = measure(text)
    if m["effective"] > cap:
        errors.append("แคปชันยาว %d ตัว เกินเพดาน %d ของ %s (%s)" % (m["effective"], cap, platform, method))
    elif m["effective"] > cap * 0.95:
        warnings.append("แคปชันยาว %d ตัว ใกล้เพดาน %d" % (m["effective"], cap))
    trunc = cfg.get("feed_truncate_visible")
    if trunc and m["effective"] > trunc:
        info.append("ฟีดจะแสดงแค่ประมาณ %d ตัวแรก ส่วนที่เหลือซ่อนหลัง 'ดูเพิ่มเติม' ให้ฮุกอยู่ช่วงต้น" % trunc)

    # แฮชแท็ก
    tags = hashtags(text)
    caps = [limits.get("house_rules", {}).get("hashtags_max"), cfg.get("hashtags_max_official")]
    caps = [c for c in caps if c is not None]
    tmax = min(caps) if caps else None
    if tmax is not None and len(tags) > tmax:
        errors.append("มี %d แฮชแท็ก เกินเพดาน %d" % (len(tags), tmax))

    # คำเสี่ยง
    if not banned.get("entries"):
        warnings.append("ลิสต์คำเสี่ยง (banned-terms.json) ยังว่าง ไม่ได้ตรวจคำต้องห้าม ต้องตรวจกฎโฆษณาและกฎแพลตฟอร์มเอง")
    elif banned.get("status") == "unverified_warn_only":
        warnings.append("ลิสต์คำเสี่ยงเป็นข้อสันนิษฐานที่ยังไม่ยืนยัน (เตือนอย่างเดียว) ต้องตรวจกฎหมายและกฎแพลตฟอร์มล่าสุดเอง")
    else:
        known = set(banned.get("categories", {}))
        chosen = set(categories or [])
        unknown = chosen - known
        if unknown:
            warnings.append("ไม่รู้จักหมวด: %s (มี: %s)" % (", ".join(sorted(unknown)), ", ".join(sorted(known))))
        if not chosen:
            info.append("ตรวจเฉพาะกฎโฆษณาทั่วไป ยังไม่ได้เลือกหมวดสินค้า (--category food|cosmetic|clinic)")
        else:
            info.append("หมวดที่ตรวจ: general + " + ", ".join(sorted(chosen - unknown)))
        for c in sorted(chosen - unknown):
            for rl in banned.get("rules", {}).get(c, []):
                tag = " [แหล่งรอง ยังไม่ได้อ่านตัวบท]" if rl.get("verified") is False else ""
                info.append("กฎหมวด %s: %s (%s)%s" % (c, rl["text"], rl.get("loc", ""), tag))
        info.append("ลิสต์คำเป็นตัวอย่างจากเอกสารทางการ ไม่ครบทุกคำ และแทนการขออนุญาตโฆษณาไม่ได้ ผู้โพสต์ต้องตรวจเอง")
    for e in banned_hits(text, platform, banned, categories):
        msg = "พบคำเสี่ยง '%s' (%s): %s [%s]" % (e["term"], e.get("layer", "?"), e.get("reason", ""), e.get("source", ""))
        (errors if e.get("severity") == "block" else warnings).append(msg)

    stale = staleness(limits, today)
    if stale:
        warnings.append(stale)

    return {
        "platform": platform,
        "method": method,
        "length": m,
        "cap": cap,
        "hashtags": tags,
        "hashtags_max": tmax,
        "errors": errors,
        "warnings": warnings,
        "info": info,
        "ok": not errors,
    }


def render(r):
    lines = ["[%s] %s" % (r["platform"], "ผ่าน" if r["ok"] else "ไม่ผ่าน"),
             "  ความยาว %d/%d  แฮชแท็ก %d/%s" % (
                 r["length"]["effective"], r["cap"], len(r["hashtags"]),
                 r["hashtags_max"] if r["hashtags_max"] is not None else "-")]
    lines += ["  ผิด: " + x for x in r["errors"]]
    lines += ["  เตือน: " + x for x in r["warnings"]]
    lines += ["  หมายเหตุ: " + x for x in r["info"]]
    return "\n".join(lines)


CREDIT = "ตรวจด้วย Sharpener Social Cut โดย Sharpener Creative Hub"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--platform")
    ap.add_argument("--file")
    ap.add_argument("--dir")
    ap.add_argument("--method", choices=["safe", "in_app"], default="safe")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--category", action="append", default=[],
                    help="หมวดสินค้า: food, cosmetic, clinic (ใส่ซ้ำหรือคั่นด้วย , ได้) general เปิดเสมอ")
    a = ap.parse_args(argv)
    a.category = [c.strip() for x in a.category for c in x.split(",") if c.strip()]

    jobs = []
    if a.dir:
        d = pathlib.Path(a.dir)
        for p in load(LIMITS)["platforms"]:
            f = d / (p + ".txt")
            if f.exists():
                jobs.append((p, f))
        if not jobs:
            print("ไม่พบไฟล์ <platform>.txt ในโฟลเดอร์ %s" % a.dir, file=sys.stderr)
            return 2
    elif a.platform and a.file:
        jobs.append((a.platform, pathlib.Path(a.file)))
    else:
        ap.print_usage(sys.stderr)
        return 2

    results = []
    for plat, f in jobs:
        try:
            text = f.read_text(encoding="utf-8")
            results.append(check(plat, text, a.method, categories=a.category))
        except (OSError, KeyError) as e:
            print("ข้อผิดพลาด: %s" % e, file=sys.stderr)
            return 2

    if a.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        print("\n".join(render(r) for r in results))
        print("\n" + CREDIT)
    return 0 if all(r["ok"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
