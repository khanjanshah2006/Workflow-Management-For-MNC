"""Generate the exact-length inputs and upload files used by the system test cases.

Run from the repository root:  python3 docs/testing/black-box/test-data/make_test_files.py
"""
import os
import struct
import zlib

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "files")
MiB = 1024 * 1024


def text(n, seed="TEST reason for leave request boundary check. "):
    return (seed * (n // len(seed) + 1))[:n]


STRINGS = {
    "leave-reason-9.txt": "Doctor vi",
    "leave-reason-10.txt": "Doctor vis",
    "leave-reason-11.txt": "Doctor visi",
    "leave-reason-1999.txt": text(1999),
    "leave-reason-2000.txt": text(2000),
    "leave-reason-2001.txt": text(2001),
    "leave-reason-2500.txt": text(2500),
    "comment-2000.txt": text(2000, "TEST comment length boundary check. "),
    "comment-2001.txt": text(2001, "TEST comment length boundary check. "),
    "comment-300.txt": text(300, "TEST comment for team lead visibility. "),
    "phone-51.txt": "9" * 51,
}

PDFS = {
    "upload-small-0.1MB.pdf": 100_000,
    "upload-4.9MB.pdf": 4_900_000,         # below 5 MB however MB is counted
    "upload-5MB-decimal.pdf": 5_000_000,   # exactly 5 MB if 1 MB = 1,000,000 bytes
    "upload-5MiB-binary.pdf": 5 * MiB,     # exactly 5 MB if 1 MB = 1,048,576 bytes
    "upload-5.1MB.pdf": int(5.1 * MiB),    # above 5 MB however MB is counted
    "upload-2MB.pdf": 2 * MiB,             # ST-ADM-15 (limit lowered to 1 MB)
}


def make_pdf(path, size):
    """A valid one-page PDF padded to exactly `size` bytes with an unused stream."""
    label = os.path.basename(path).encode()
    content = b"BT /F1 24 Tf 72 760 Td (WorkSphere TEST upload: " + label + b") Tj ET"
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R "
        b"/Resources << /Font << /F1 << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> >> >> >>",
        b"<< /Length %d >>\nstream\n" % len(content) + content + b"\nendstream",
    ]

    def build(pad):
        allobjs = objs + [b"<< /Length %d >>\nstream\n" % pad + b"\0" * pad + b"\nendstream"]
        out, offsets = bytearray(b"%PDF-1.4\n"), []
        for i, ob in enumerate(allobjs, 1):
            offsets.append(len(out))
            out += b"%d 0 obj\n" % i + ob + b"\nendobj\n"
        xref = len(out)
        out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(allobjs) + 1)
        for off in offsets:
            out += b"%010d 00000 n \n" % off
        out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(allobjs) + 1, xref)
        return bytes(out)

    pad = max(0, size - len(build(0)))
    for _ in range(5):
        pad += size - len(build(pad))
    data = build(pad)
    assert len(data) == size, (path, len(data), size)
    with open(path, "wb") as f:
        f.write(data)


def make_png(path, w=64, h=64):
    raw = b"".join(b"\x00" + bytes([30, 90, 180]) * w for _ in range(h))

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    os.makedirs(OUT, exist_ok=True)
    for name, value in STRINGS.items():
        with open(os.path.join(OUT, name), "w") as f:
            f.write(value)
    for name, size in PDFS.items():
        make_pdf(os.path.join(OUT, name), size)
    make_png(os.path.join(OUT, "upload-small.png"))
    # A text file with an .exe name, for the file-type test. It is not a program.
    with open(os.path.join(OUT, "upload-test.exe"), "wb") as f:
        f.write(b"MZ TEST dummy file for file-type validation. Not a program.\n")
    print(f"Wrote {len(STRINGS) + len(PDFS) + 2} files to {OUT}")


if __name__ == "__main__":
    main()
