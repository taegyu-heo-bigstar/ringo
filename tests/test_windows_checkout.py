"""Check Linux runtime files in a real core.autocrlf=true checkout."""
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


class WindowsCheckoutTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory(prefix="ringo-autocrlf-")
        cls.addClassCleanup(directory.cleanup)
        cls.checkout = Path(directory.name) / "ringo"
        subprocess.run(
            ["git", "-c", "core.autocrlf=true", "-c", "core.eol=crlf",
             "clone", "--quiet", "--local", "--no-hardlinks", str(REPO), str(cls.checkout)],
            check=True,
        )

    def test_linux_runtime_files_use_lf(self):
        paths = ["infrastructure/nginx/gateway.sh", "scripts/discovery-compose.sh"]
        paths.extend(p.relative_to(self.checkout).as_posix()
                     for pattern in ("infrastructure/nginx/*.conf",
                                     "infrastructure/nginx/*.inc",
                                     "infrastructure/mediamtx/*.yml")
                     for p in self.checkout.glob(pattern))
        for path in paths:
            with self.subTest(path=path):
                attrs = subprocess.check_output(
                    ["git", "check-attr", "eol", "--", path],
                    cwd=self.checkout, text=True,
                )
                self.assertEqual(attrs.strip(), f"{path}: eol: lf")
                self.assertNotIn(b"\r", (self.checkout / path).read_bytes())

    def test_shell_scripts_parse(self):
        for shell, path in (("sh", "infrastructure/nginx/gateway.sh"),
                            ("bash", "scripts/discovery-compose.sh")):
            with self.subTest(path=path):
                subprocess.run([shell, "-n", path], cwd=self.checkout, check=True)
