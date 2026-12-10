"""Copy local hls.js and generate simple project icons without extra Python packages."""
from pathlib import Path
import shutil
import struct
import zlib

ROOT = Path(__file__).resolve().parents[1]
FRONT = ROOT / "frontend"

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
    source = FRONT / "node_modules" / "hls.js" / "dist" / "hls.min.js"
    if not source.is_file():
        raise SystemExit("Run npm install --prefix frontend first.")
    (FRONT / "vendor").mkdir(exist_ok=True)
    shutil.copyfile(source, FRONT / "vendor" / "hls.min.js")
    license_path = FRONT / "node_modules" / "hls.js" / "LICENSE"
    if license_path.exists():
        shutil.copyfile(license_path, FRONT / "vendor" / "hls-LICENSE.txt")
    (FRONT / "icons").mkdir(exist_ok=True)
    for size in (192, 512):
        (FRONT / "icons" / f"icon-{size}.png").write_bytes(icon(size))
    (ROOT / "runtime" / "logs").mkdir(parents=True, exist_ok=True)
    print("Local frontend assets prepared.")

if __name__ == "__main__":
    main()
