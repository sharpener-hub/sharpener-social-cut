#!/usr/bin/env python3
"""เปิดหน้า HTML ของสกิลในเบราว์เซอร์ของผู้ใช้ (ทำงานในเครื่องผู้ใช้ ไม่ต้องใช้เน็ต)

ใช้:
  python3 scripts/open_page.py gallery   # หน้าเลือกเอฟเฟกต์/สไตล์/สี
  python3 scripts/open_page.py audio     # หน้าคลังเสียง/เพลง
  python3 scripts/open_page.py gallery --print-path   # แค่พิมพ์ path ไม่เปิด
"""
import pathlib
import sys
import webbrowser

ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGES = {"gallery": ROOT / "assets" / "gallery.html", "audio": ROOT / "assets" / "audio-library.html"}


def main(argv):
    if len(argv) < 2 or argv[1] not in PAGES:
        print(__doc__, file=sys.stderr)
        return 2
    p = PAGES[argv[1]]
    if not p.exists():
        print("ไม่พบไฟล์ %s ให้รัน scripts/build_gallery.py หรือ scripts/build_audio_library.py ก่อน" % p, file=sys.stderr)
        return 1
    print(p)
    if "--print-path" in argv:
        return 0
    ok = webbrowser.open(p.as_uri())
    if not ok:
        print("เปิดเบราว์เซอร์อัตโนมัติไม่ได้ ให้ดับเบิลคลิกไฟล์ด้านบนเอง", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
