"""Standalone test: python -m unittest discover -s tests -p test_watari_config.py"""
import importlib.util
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("generator",ROOT/"scripts/make-watari-mediamtx-config.py")
gen=importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)

class TestWatariConfig(unittest.TestCase):
    def test_baseline_unchanged_and_read_only(self):
        base=gen.BASE.read_text()
        pwd="secret"*8
        result=gen.generate(base,"misa_reader",pwd)
        self.assertIn("rtspAddress: 127.0.0.1:8554",base)
        self.assertIn("rtspAddress: 0.0.0.0:8554",result)
        self.assertIn("user: \"misa_reader\"",result)
        entry=result.split("  - user: \"misa_reader\"")[1].split("\npaths:")[0]
        self.assertIn("action: read",entry)
        self.assertIn("path: live/camera-1",entry)
        self.assertNotIn("publish",entry)
        self.assertNotIn(pwd,result)
        self.assertIn("apiAddress: 127.0.0.1:9997",result)
        self.assertIn("hlsAddress: 127.0.0.1:8888",result)

    def test_reject_unsafe(self):
        for user,pwd in [("any","x"*32),("bad\nuser","x"*32),("misa","short")]:
            with self.assertRaises(ValueError):
                gen.generate(gen.BASE.read_text(),user,pwd)

if __name__=="__main__":
    unittest.main()
