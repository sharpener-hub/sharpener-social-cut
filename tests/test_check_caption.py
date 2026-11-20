import datetime
import json
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
import check_caption as cc  # noqa: E402

TODAY = datetime.date(2026, 11, 19)
LIMITS = cc.load(cc.LIMITS)
EMPTY = {"entries": []}


def run(platform, text, method="safe", banned=None, today=TODAY, limits=None):
    return cc.check(platform, text, method, today, limits or LIMITS, banned or EMPTY)


class Hashtags(unittest.TestCase):
    def test_thai_tag_with_vowels(self):
        self.assertEqual(cc.hashtags("ลองดู #ตัดคลิป #AI_ตัด"), ["#ตัดคลิป", "#AI_ตัด"])

    def test_duplicates_and_case(self):
        self.assertEqual(len(cc.hashtags("#AI #ai #Ai")), 1)

    def test_not_a_tag(self):
        self.assertEqual(cc.hashtags("ราคา C# และ a#b"), [])

    def test_five_ok_six_fail(self):
        five = " ".join("#t%d" % i for i in range(5))
        six = " ".join("#t%d" % i for i in range(6))
        for p in ("instagram", "tiktok", "facebook"):
            self.assertTrue(run(p, five)["ok"], p)
            self.assertFalse(run(p, six)["ok"], p)


class Length(unittest.TestCase):
    def test_instagram_boundary(self):
        self.assertTrue(run("instagram", "ก" * 2200)["ok"])
        self.assertFalse(run("instagram", "ก" * 2201)["ok"])

    def test_tiktok_method(self):
        t = "ก" * 3000
        self.assertFalse(run("tiktok", t, "safe")["ok"])
        self.assertTrue(run("tiktok", t, "in_app")["ok"])
        self.assertFalse(run("tiktok", "ก" * 4001, "in_app")["ok"])

    def test_facebook_not_8000(self):
        self.assertTrue(run("facebook", "ก" * 8001)["ok"])
        self.assertFalse(run("facebook", "ก" * 63207)["ok"])

    def test_emoji_counts_as_two_utf16(self):
        r = run("instagram", "😀" * 1101)       # 1101 code points, 2202 UTF-16 units
        self.assertEqual(r["length"]["code_points"], 1101)
        self.assertEqual(r["length"]["utf16"], 2202)
        self.assertFalse(r["ok"])

    def test_crlf_counted_once(self):
        self.assertEqual(cc.measure("a\r\nb")["code_points"], 3)

    def test_facebook_truncation_info(self):
        self.assertTrue(run("facebook", "ก" * 600)["info"])


class Banned(unittest.TestCase):
    ENTRIES = {"entries": [
        {"term": "หายขาด", "layer": "thai_law", "platforms": ["all"], "severity": "block",
         "reason": "ทดสอบ", "source": "test", "last_verified": "2026-11-19"},
        {"term": "Free Money", "layer": "platform_risk", "platforms": ["tiktok"], "severity": "warn",
         "reason": "ทดสอบ", "source": "test", "last_verified": "2026-11-19"},
    ]}

    def test_block_fails(self):
        r = run("instagram", "ใช้แล้วหายขาด", banned=self.ENTRIES)
        self.assertFalse(r["ok"])

    def test_platform_scope_and_case(self):
        self.assertTrue(run("tiktok", "get FREE money", banned=self.ENTRIES)["ok"])
        self.assertTrue(any("Free Money" in w for w in run("tiktok", "get FREE money", banned=self.ENTRIES)["warnings"]))
        self.assertFalse(any("Free Money" in w for w in run("instagram", "get FREE money", banned=self.ENTRIES)["warnings"]))

    def test_empty_list_warns(self):
        self.assertTrue(any("ว่าง" in w for w in run("instagram", "สวัสดี")["warnings"]))


class RealBannedFile(unittest.TestCase):
    real = json.loads((cc.BANNED).read_text(encoding="utf-8"))

    def test_all_warn_only_with_source(self):
        self.assertTrue(self.real["entries"])
        for e in self.real["entries"]:
            self.assertEqual(e["severity"], "warn", e["term"])
            self.assertTrue(e["reason"] and e["source"], e["term"])

    def test_real_list_warns_not_blocks(self):
        r = cc.check("tiktok", "ดีที่สุด รับประกัน 100% ใช้แล้วหายขาด", "safe", TODAY, LIMITS, self.real)
        self.assertTrue(r["ok"])
        self.assertTrue(any("ดีที่สุด" in w for w in r["warnings"]))

    def test_categories_filter(self):
        def w(text, cats):
            r = cc.check("tiktok", text, "safe", TODAY, LIMITS, self.real, categories=cats)
            self.assertTrue(r["ok"])
            return " ".join(r["warnings"])
        self.assertNotIn("ลดน้ำหนัก", w("ลดน้ำหนักได้จริง", None))
        self.assertIn("ลดน้ำหนัก", w("ลดน้ำหนักได้จริง", ["food"]))
        self.assertNotIn("ลดน้ำหนัก", w("ลดน้ำหนักได้จริง", ["cosmetic"]))
        self.assertIn("ดีที่สุด", w("ดีที่สุด", None))          # general เปิดเสมอ
        self.assertIn("ไม่รู้จักหมวด", w("สวัสดี", ["xyz"]))

    def test_rules_shown_and_round2(self):
        r = cc.check("tiktok", "สวัสดี", "safe", TODAY, LIMITS, self.real, categories=["infant", "alcohol"])
        txt = " ".join(r["info"])
        self.assertIn("มาตรา 14", txt)
        self.assertIn("แหล่งรอง", txt)
        r = cc.check("tiktok", "แจกตัวอย่างนมผง", "safe", TODAY, LIMITS, self.real, categories=["infant"])
        self.assertTrue(r["ok"] and any("แจกตัวอย่าง" in w for w in r["warnings"]))

    def test_whitespace_insensitive(self):
        r = cc.check("tiktok", "ลด   น้ำ หนัก", "safe", TODAY, LIMITS, self.real, categories=["food"])
        self.assertTrue(any("ลดน้ำหนัก" in x for x in r["warnings"]))

    def test_every_entry_has_known_category_and_source(self):
        cats = set(self.real["categories"])
        for e in self.real["entries"]:
            self.assertTrue(set(e["categories"]) <= cats, e["term"])
            self.assertIn(e["src"], self.real["sources"], e["term"])
            self.assertGreaterEqual(len("".join(e["term"].split())), 3, e["term"])


class Stale(unittest.TestCase):
    def test_stale_warns_not_fails(self):
        r = run("instagram", "สวัสดี", today=datetime.date(2027, 3, 1))
        self.assertTrue(r["ok"])
        self.assertTrue(any("เกิน" in w for w in r["warnings"]))

    def test_fresh_no_stale_warning(self):
        self.assertFalse(any("เกิน" in w for w in run("instagram", "สวัสดี")["warnings"]))

    def test_unknown_platform(self):
        with self.assertRaises(KeyError):
            run("x", "hi")


if __name__ == "__main__":
    unittest.main()
