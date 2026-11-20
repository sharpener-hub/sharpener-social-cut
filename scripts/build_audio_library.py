#!/usr/bin/env python3
"""สร้าง assets/audio-library.html จาก data/audio.generated.json + data/audio.json + assets/audio-library.template.html
บังคับกรอกที่มา/ไลเซนส์ทุกไฟล์ และไฟล์ต้องมีอยู่จริง:  python3 scripts/build_audio_library.py
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
REQ = ("id", "kind", "th", "file", "duration_s", "license", "source", "redistribution")


def load_items():
    gen = json.loads((ROOT / "data" / "audio.generated.json").read_text(encoding="utf-8"))["items"]
    man = json.loads((ROOT / "data" / "audio.json").read_text(encoding="utf-8"))
    allowed = set(man["allowed_licenses"])
    items, errs, ids = [], [], set()
    for it in gen + man["items"]:
        miss = [k for k in REQ if it.get(k) in (None, "")]
        if miss:
            errs.append("%s: ขาดฟิลด์ %s" % (it.get("id", "?"), ", ".join(miss)))
            continue
        if it["id"] in ids:
            errs.append("%s: id ซ้ำ" % it["id"])
        ids.add(it["id"])
        if it["kind"] not in ("sfx", "bed"):
            errs.append("%s: kind ต้องเป็น sfx หรือ bed" % it["id"])
        if it["license"] not in allowed:
            errs.append("%s: ไลเซนส์ '%s' ไม่อยู่ในรายการที่อนุญาต" % (it["id"], it["license"]))
        if it["license"] == "CC-BY" and not it.get("attribution"):
            errs.append("%s: CC-BY ต้องมี attribution" % it["id"])
        if not (ROOT / "assets" / it["file"]).exists():
            errs.append("%s: ไม่พบไฟล์ assets/%s" % (it["id"], it["file"]))
        if it["redistribution"] is not True:
            errs.append("%s: redistribution ไม่ใช่ true จึงห้ามรวมในชุดที่แจก" % it["id"])
        items.append(it)
    return items, errs


def build():
    items, errs = load_items()
    if errs:
        raise SystemExit("สร้างไม่สำเร็จ:\n  " + "\n  ".join(errs))
    tpl = (ROOT / "assets" / "audio-library.template.html").read_text(encoding="utf-8")
    js = json.dumps(items, ensure_ascii=False).replace("</", "<\\/")
    out = ROOT / "assets" / "audio-library.html"
    out.write_text(tpl.replace("{{DATA}}", js), encoding="utf-8")
    return out, len(items)


if __name__ == "__main__":
    o, n = build()
    print("สร้างแล้ว: %s (%d ไฟล์เสียง)" % (o, n))
    sys.exit(0)
