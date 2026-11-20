import json, pathlib, re, subprocess, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def lum(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in c]
    return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]


def ratio(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + .05) / (lb + .05)


class Gallery(unittest.TestCase):
    d = json.loads((ROOT / "data" / "gallery.json").read_text(encoding="utf-8"))

    def test_unique_ids(self):
        for k in ("effects", "motions", "styles", "palettes"):
            ids = [x["id"] for x in self.d[k]]
            self.assertEqual(len(ids), len(set(ids)), k)

    def test_palette_hex_and_contrast(self):
        for p in self.d["palettes"]:
            for f in ("bg", "text", "primary", "accent", "soft"):
                self.assertRegex(p[f], HEX, "%s.%s" % (p["id"], f))
            self.assertGreaterEqual(ratio(p["text"], p["bg"]), 4.5, p["id"] + " text/bg")
            self.assertGreaterEqual(ratio(p["primary"], p["bg"]), 3.0, p["id"] + " primary/bg")

    def test_items_have_ai_hint(self):
        for k in ("effects", "motions", "styles"):
            for x in self.d[k]:
                self.assertTrue(x.get("ai"), x["id"])


class Audio(unittest.TestCase):
    def test_manifest_valid_and_files_decode(self):
        import build_audio_library as b
        items, errs = b.load_items()
        self.assertEqual(errs, [])
        self.assertGreaterEqual(len(items), 15)
        for it in items:
            r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                str(ROOT / "assets" / it["file"])], capture_output=True, text=True)
            self.assertGreater(float(r.stdout), 0.05, it["id"])

    def test_missing_license_rejected(self):
        import build_audio_library as b
        orig = b.json.loads
        man = {"allowed_licenses": ["original"], "items": [{"id": "x", "kind": "sfx", "th": "x", "file": "audio/none.mp3", "duration_s": 1, "license": "", "source": "", "redistribution": True}]}
        gen = {"items": []}
        calls = iter([gen, man])
        b.json.loads = lambda s: next(calls)
        try:
            _, errs = b.load_items()
        finally:
            b.json.loads = orig
        self.assertTrue(errs)


if __name__ == "__main__":
    unittest.main()
