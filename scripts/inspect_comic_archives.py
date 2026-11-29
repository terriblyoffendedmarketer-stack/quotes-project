# inspect_comic_archives.py — Reports how each comic (.cbr/.cbz) on Drive is packed: RAR4/RAR5/ZIP,
# solid or not, and the compression method of the first few pages.
# Why: the Reading Nook reads comics page-by-page with HTTP Range requests. That only works for ZIPs
# and for non-solid RAR4 archives whose pages are STORED (method 0x30); compressed RAR needs unrar.
# Usage: python3 scripts/inspect_comic_archives.py
# Requires: rclone remote `gdrive:` (reads only the first 256 KB of each file).
import struct
import subprocess

def head(path, n=262144):
    return subprocess.run(["rclone", "cat", "--count", str(n), f"gdrive:Books/{path}"],
                          capture_output=True).stdout

def rar4(b):
    pos, out, solid = 7, [], False
    while pos + 7 <= len(b) and len(out) < 4:
        _crc, typ, flags, size = struct.unpack_from("<HBHH", b, pos)
        if typ == 0x73:                      # archive header
            solid = bool(flags & 0x08)
            pos += size
            continue
        if typ != 0x74:                      # not a file header: skip (with ADD_SIZE if flagged)
            add = struct.unpack_from("<I", b, pos + 7)[0] if flags & 0x8000 else 0
            pos += size + add
            continue
        pack, = struct.unpack_from("<I", b, pos + 7)
        method = b[pos + 25]
        nlen, = struct.unpack_from("<H", b, pos + 26)
        name_at = pos + 32 + (8 if flags & 0x100 else 0)
        name = b[name_at:name_at + nlen].split(b"\0")[0].decode("latin-1")
        out.append(f"{name[-40:]} method=0x{method:02x}{' ENCRYPTED' if flags & 4 else ''}")
        pos += size + pack
    return solid, out

files = subprocess.run(["rclone", "lsf", "gdrive:Books", "-R", "--files-only", "--include", "*.cb?"],
                       capture_output=True, text=True).stdout.splitlines()
for f in files:
    b = head(f)
    if b[:7] == b"Rar!\x1a\x07\x00":
        solid, entries = rar4(b)
        print(f"RAR4 solid={solid}  {f}\n    " + "\n    ".join(entries))
    elif b[:8] == b"Rar!\x1a\x07\x01\x00":
        print(f"RAR5  {f}")
    elif b[:2] == b"PK":
        print(f"ZIP   {f}")
    else:
        print(f"????  {f}  {b[:8].hex()}")
