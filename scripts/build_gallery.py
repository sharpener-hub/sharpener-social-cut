#!/usr/bin/env python3
"""สร้าง assets/gallery.html จาก data/gallery.json + assets/tiles.css + assets/gallery.template.html
ใช้หลังแก้ gallery.json หรือ tiles.css:  python3 scripts/build_gallery.py
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent


def build():
    data = json.loads((ROOT / "data" / "gallery.json").read_text(encoding="utf-8"))
    css = (ROOT / "assets" / "tiles.css").read_text(encoding="utf-8")
    tpl = (ROOT / "assets" / "gallery.template.html").read_text(encoding="utf-8")
    payload = {k: data[k] for k in ("effects", "motions", "styles", "palettes")}
    # กัน </script> ในข้อมูลปิดแท็กก่อนเวลา
    js = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    html = tpl.replace("{{TILES_CSS}}", css).replace("{{DATA}}", js)
    out = ROOT / "assets" / "gallery.html"
    out.write_text(html, encoding="utf-8")
    return out


if __name__ == "__main__":
    print("สร้างแล้ว: %s" % build())
    sys.exit(0)
