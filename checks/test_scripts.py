"""辞書づくりと評価のスクリプトのテスト（標準ライブラリだけで動く）:  python checks/test_scripts.py"""
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


class Scripts(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name)

    def run_script(self, script, *args, **kw):
        r = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / script), *map(str, args)], cwd=self.dir, capture_output=True, text=True, encoding="utf-8", timeout=60, **kw)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def merge(self, ut):
        for name in ("export", "ut"):
            (self.dir / name).mkdir()
        (self.dir / "export/テ.tsv").write_text("テイシキ\t定式\t1288\t1288\t501\t-10.0\n", encoding="utf-8")
        (self.dir / "ut/jawiki.txt").write_text("".join(f"{r}\t0\t0\t{c}\t{w}\n" for r, c, w in ut), encoding="utf-8")
        self.run_script("dict/merge.py", "export", "ut", "out")
        rows = [x.split("\t") for f in (self.dir / "out").glob("*.tsv") for x in f.read_text(encoding="utf-8").splitlines()]
        return {r[1]: r for r in rows}

    def test_short_readings_rank_lower(self):
        """読みの短い追加語は、普通の文に割り込まないよう下げる（ef64d3d: 「ていしき」が人名になった）"""
        rows = self.merge([("ていし", 8000, "鄭士"), ("ていしきかいせき", 8000, "定式解析")])
        self.assertLess(float(rows["鄭士"][5]), float(rows["定式解析"][5]) - 2)
        self.assertLess(float(rows["定式解析"][5]), -10.0, "元の語より出にくい")

    def test_existing_words_are_kept_once(self):
        rows = self.merge([("ていしき", 1, "定式")])
        self.assertEqual(rows["定式"][5], "-10.0")
        self.assertEqual(len(rows), 1)

    def test_score_reads_evaluate_output(self):
        """evaluate の出力は items の中に入っている（08032dd）"""
        items = [{"max_rank": 0, "left_context": "前"}, {"max_rank": 2}, {"max_rank": -1}, {"max_rank": 0}]
        (self.dir / "r.json").write_text(json.dumps({"items": items}), encoding="utf-8")
        self.assertIn("| x | 50.0% | 75.0% | 100.0% | 33.3% |", self.run_script("eval/score.py", "x", "r.json"))

    def test_corpus_skips_titles_and_tables(self):
        text = "<doc id=1>\n記事の名前はここに書いてある\n\nこれは本文の文章です。short\n</doc>\n"
        self.run_script("dict/wiki_corpus.py", "out.txt", "1", input=text)
        self.assertEqual((self.dir / "out.txt").read_text(encoding="utf-8"), "これは本文の文章です。\n")


if __name__ == "__main__":
    unittest.main()
