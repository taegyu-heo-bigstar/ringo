"""Copy local hls.js and generate simple project icons without extra Python packages."""
from pathlib import Path
import shutil
import struct
import zlib
import json
import argparse
import sys

CLIENT = Path(__file__).resolve().parents[1]
ROOT = CLIENT.parents[1]
FRONT = CLIENT / "dist"

def chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)

def icon(size):
    pixels = bytearray()
    for row in range(size):
        pixels.append(0)
        for col in range(size):
            x = (col + .5) / size
            y = (row + .5) / size
            lobe = ((x-.40)/.22)**2 + ((y-.57)/.27)**2 < 1 or ((x-.60)/.22)**2 + ((y-.57)/.27)**2 < 1
            stem = .48 < x < .52 and .23 < y < .36
            leaf = ((x-.59)/.11)**2 + ((y-.24)/.06)**2 < 1
            color = (170,26,34) if lobe else ((95,130,68) if leaf else ((139,92,55) if stem else (18,18,18)))
            pixels.extend(color)
    header = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(pixels, 9)) + chunk(b"IEND", b"")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepare-runtime", action="store_true")
    args = parser.parse_args()
    source = CLIENT / "node_modules" / "hls.js" / "dist" / "hls.min.js"
    if not source.is_file():
        raise SystemExit("Run npm install --prefix apps/client first.")
    if FRONT.exists():
        shutil.rmtree(FRONT)
    shutil.copytree(CLIENT / "public", FRONT)
    shutil.copytree(CLIENT / "src", FRONT / "js", ignore=shutil.ignore_patterns("styles"))
    shutil.copytree(CLIENT / "src" / "styles", FRONT / "css")
    contract = json.loads((ROOT / "contracts" / "fault-codes.json").read_text(encoding="utf-8"))
    codes = contract["codes"]
    generated = FRONT / "js" / "contracts"
    generated.mkdir(parents=True)
    (generated / "fault-codes.js").write_text(
        "export const CLIENT_CODES = Object.freeze(" + json.dumps([code for code, entry in codes.items() if entry["client_reportable"]]) + ");\n"
        + "export const CATALOG = Object.freeze(" + json.dumps({code: entry["severity"] for code, entry in codes.items()}) + ");\n", encoding="utf-8")
    (FRONT / "package.json").write_text('{"type":"module"}'+ "\n", encoding="utf-8")
    (FRONT / "vendor").mkdir(exist_ok=True)
    shutil.copyfile(source, FRONT / "vendor" / "hls.min.js")
    license_path = CLIENT / "node_modules" / "hls.js" / "LICENSE"
    if license_path.exists():
        shutil.copyfile(license_path, FRONT / "vendor" / "hls-LICENSE.txt")
    qr = CLIENT / "node_modules" / "jsqr"
    shutil.copyfile(qr / "dist" / "jsQR.js", FRONT / "vendor" / "jsQR.js")
    if (qr / "LICENSE").exists():
        shutil.copyfile(qr / "LICENSE", FRONT / "vendor" / "jsQR-LICENSE.txt")
    (FRONT / "icons").mkdir(exist_ok=True)
    for size in (192, 512):
        (FRONT / "icons" / f"icon-{size}.png").write_bytes(icon(size))
    sys.path.insert(0, str(ROOT / "scripts"))
    from version_build import make
    version = (ROOT / "VERSION").read_text().strip()
    info = make("gateway", version, built=False)
    index = FRONT / "index.html"
    template = index.read_text(encoding="utf-8")
    if template.count("{{PRODUCT_VERSION}}") != 1:
        raise SystemExit("Expected one gateway version placeholder")
    index.write_text(template.replace("{{PRODUCT_VERSION}}", info["version"]), encoding="utf-8")
    (FRONT / "version.json").write_text(json.dumps(info)+"\n")
    # These files are public web assets, served by an unprivileged Nginx worker.
    FRONT.chmod(0o755)
    for asset in FRONT.rglob("*"):
        asset.chmod(0o755 if asset.is_dir() else 0o644)
    if args.prepare_runtime:
        (ROOT / "runtime" / "logs").mkdir(parents=True, exist_ok=True)
    print("Local frontend assets prepared.")

if __name__ == "__main__":
    main()
