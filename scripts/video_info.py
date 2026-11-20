#!/usr/bin/env python3
"""อ่านขนาดวิดีโอด้วย ffprobe แล้วบอกว่าเป็นแนวตั้ง/นอน/จัตุรัส และขนาดปกที่ต้องทำให้สัดส่วนเดียวกัน

ใช้: python3 video_info.py clip.mp4
"""
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
LIMITS = ROOT / "data" / "limits.json"


def classify(w, h):
    r = w / h
    if abs(r - 1) < 0.05:
        return "square"
    if r < 1:
        return "portrait" if r > 0.7 else "vertical"   # 4:5 = 0.8, 9:16 = 0.5625
    return "horizontal"


def probe(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height:stream_side_data=rotation",
         "-of", "json", str(path)],
        capture_output=True, text=True, check=True).stdout
    s = json.loads(out)["streams"][0]
    w, h = int(s["width"]), int(s["height"])
    for sd in s.get("side_data_list", []):
        if "rotation" in sd and abs(int(sd["rotation"])) % 180 == 90:
            w, h = h, w          # วิดีโอจากมือถือที่หมุนผ่านแท็ก
    return w, h


def main(argv):
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        w, h = probe(argv[1])
    except (OSError, subprocess.CalledProcessError, KeyError, IndexError) as e:
        print("อ่านวิดีโอไม่ได้: %s" % e, file=sys.stderr)
        return 2
    kind = classify(w, h)
    spec = json.loads(LIMITS.read_text(encoding="utf-8"))["aspect_ratios"][kind]
    print(json.dumps({"width": w, "height": h, "orientation": kind,
                      "ratio": spec["ratio"], "cover_size": spec["cover"]},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
