"""Safe image loading: paths from the CSV are untrusted (no escaping the base folder, size/type checks)."""
import base64, os

_MAGIC = {b"\x89PNG\r\n\x1a\n": "image/png", b"\xff\xd8\xff": "image/jpeg", b"GIF87a": "image/gif", b"GIF89a": "image/gif"}

def _sniff(head: bytes):
    for m, t in _MAGIC.items():
        if head.startswith(m): return t
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP": return "image/webp"
    return None

def load_images(spec, cell, sep=";"):
    """Returns (images, problems). images: [{'name','media_type','data'(base64)}]."""
    base = os.path.realpath(spec.image_base_dir)
    paths = [p.strip() for p in str(cell or "").split(sep) if p.strip()]
    imgs, problems = [], []
    if len(paths) > spec.max_images_per_row:
        problems.append(f"{len(paths)} images listed, limit is {spec.max_images_per_row}")
        paths = paths[:spec.max_images_per_row]
    for rel in paths:
        full = os.path.realpath(os.path.join(base, rel))
        if os.path.commonpath([base, full]) != base:
            problems.append(f"{rel!r}: path escapes the image folder (blocked)"); continue
        if not os.path.isfile(full):
            problems.append(f"{rel!r}: file not found"); continue
        size = os.path.getsize(full)
        if size > spec.max_image_bytes or size == 0:
            problems.append(f"{rel!r}: size {size} bytes not allowed (max {spec.max_image_bytes})"); continue
        with open(full, "rb") as f: data = f.read()
        mt = _sniff(data[:16])
        if not mt:
            problems.append(f"{rel!r}: not a real PNG/JPEG/GIF/WEBP image (file contents do not match)"); continue
        imgs.append({"name": os.path.basename(full), "media_type": mt, "data": base64.b64encode(data).decode()})
    return imgs, problems

def make_png(width=64, height=64, rgb=(220, 30, 30)) -> bytes:
    """Tiny solid-colour PNG using only the standard library (used by self-tests)."""
    import struct, zlib
    raw = b"".join(b"\x00" + bytes(rgb) * width for _ in range(height))
    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
