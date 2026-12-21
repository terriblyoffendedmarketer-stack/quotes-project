# embed_covers.py — Puts each book's shelf cover INTO its EPUB on Google Drive, so every reader app shows it
# Usage: python3 scripts/embed_covers.py                    # dry run: list EPUBs whose own cover differs from the shelf
#        python3 scripts/embed_covers.py --apply --limit 3  # embed in 3 books (smoke test)
#        python3 scripts/embed_covers.py --apply            # embed in every EPUB that needs it
#        python3 scripts/embed_covers.py --only "<title words>" [--apply]
#        python3 scripts/embed_covers.py --local <file.epub> <cover.jpg> <out.epub>   # one local file, no Drive
# Requires: rclone remote gdrive: (full scope), Python 3 + Pillow (Homebrew python3 has it).
#           Run after source_covers.py / build (it reads bookshelf/data.json). Daily: refresh_bookshelf.sh --tidy.
#
# Which books (user's rule, 2026-12-21): a cover is written into a file ONLY when the file has no cover image
#   of its own. A file that has one keeps it, even when the shelf shows another edition or a hand-picked cover.
#   Exception: REPLACE_OWN below, files checked by eye to carry ANOTHER book's cover.
#   Candidates checked: covers set by hand (cover_source user / hand-checked) + "no file cover" books.
#   Typographic jackets (no image) and PDFs/comics are left alone: nothing to embed / no cover slot.
# How: the book's existing cover image entry gets the new picture (same file name and format, so every page
#   that shows it keeps working; an SVG cover page's viewBox is updated to the new shape). A book with no cover
#   gets one added to the manifest (EPUB 3 cover-image + EPUB 2 <meta name="cover">). Text is never touched.
# Safety: every other file in the book stays byte-for-byte identical, mimetype first + stored, OPF still parses,
#   the new cover decodes; a book changed on Drive mid-run is not overwritten. Uploads update the SAME Drive
#   file (same id), and Drive keeps the old version 30 days (right-click > Manage versions). Record of what was
#   embedded: content/state/embedded_covers.json (keyed by Drive id, with the file size after upload: a new
#   shelf cover, or a replaced file, = embedded again).
#
# Gotchas:
# - "no file cover" in cover_sourcing.json is NOT reliable: 5 of 6 such files had a real cover (first run,
#   2026-12-21, all restored from Drive versions). Hence the rule: look inside the file, never trust that label.
# - Don't rename or re-type a JPEG/PNG cover entry: cover pages, NCX and OPF all point at that name. Re-encode
#   the new picture into the OLD format instead. GIF/WebP covers can't take a good photo: those get a new
#   cover-embedded.jpg, and the OPF item + pages are re-pointed (JPEG bytes under a .gif name broke readers).
# - Many covers are SVG pages with a fixed viewBox/width/height for the old picture: without updating them the
#   new cover is squashed.

import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import urllib.request
import zipfile
import posixpath
from datetime import datetime
from pathlib import Path
from xml.dom import minidom

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from shelf_common import load_json, save_json, drive_unchanged  # noqa: E402

STATE = ROOT / "content/state/embedded_covers.json"
# Drive ids whose own cover was checked by eye and is a DIFFERENT book's cover, so the shelf's replaces it.
REPLACE_OWN = {
    "1XhQzwn7nBSlURODqIXR0DXcnaSpZmDow",   # 202 Jokes of Mulla Nasrudin: file had "202 Jokes of Nasreddin Hodja"
}
STAGING = ROOT / ".cache" / "embed_covers"
UA = {"User-Agent": "Mozilla/5.0 (Macintosh) reading-corner-cover-embed"}
MAX_H = 1600


def needs_embed(book, decision, override):
    if book.get("format") != "EPUB" or not book.get("cover_url") or not book.get("drive_id"):
        return False
    if (override or {}).get("cover_source") in ("user", "hand-checked"):
        return True                         # a cover the user (or a hand check) chose: the file's cover was wrong
    return decision.startswith("no file cover")   # the file had no cover of its own
    # NOT "apple right book": the file has its own cover (another edition); the user's rule (2026-12-21) is that
    # a book's own cover is never replaced by an automatic pick, which may be wrong.


def fetch_cover(url):
    if url.startswith("covers/"):
        return (ROOT / "bookshelf" / url).read_bytes()
    req = urllib.request.Request(url, headers=UA)
    return urllib.request.urlopen(req, timeout=60).read()


def encode(img_bytes, fmt):
    im = Image.open(io.BytesIO(img_bytes))
    im = im.convert("RGB")
    if im.height > MAX_H:
        im = im.resize((round(im.width * MAX_H / im.height), MAX_H), Image.LANCZOS)
    buf = io.BytesIO()
    if fmt == "png":
        im.save(buf, "PNG", optimize=True)
    else:
        im.save(buf, "JPEG", quality=90)
    return buf.getvalue(), im.size


def find_opf(z):
    c = z.read("META-INF/container.xml").decode("utf-8", "ignore")
    return re.search(r'full-path="([^"]+)"', c).group(1)


def cover_entry(z, opf_path, opf):
    """Zip path of the book's cover image, or None."""
    base = posixpath.dirname(opf_path)
    items = re.findall(r"<(?:\w+:)?item\b[^>]*>", opf)

    def attr(tag, a):
        m = re.search(rf'\b{a}\s*=\s*"([^"]*)"', tag) or re.search(rf"\b{a}\s*=\s*'([^']*)'", tag)
        return m.group(1) if m else None
    by_id = {attr(t, "id"): t for t in items}
    pick = next((t for t in items if "cover-image" in (attr(t, "properties") or "")), None)
    if not pick:
        m = re.search(r'<(?:\w+:)?meta\b[^>]*name="cover"[^>]*>', opf)
        if m:
            pick = by_id.get(attr(m.group(0), "content"))
    if not pick:
        pick = next((t for t in items if (attr(t, "media-type") or "").startswith("image/")
                     and "cover" in ((attr(t, "id") or "") + (attr(t, "href") or "")).lower()), None)
    if not pick or not (attr(pick, "media-type") or "").startswith("image/"):
        return None
    href = urllib.request.unquote(attr(pick, "href"))
    path = posixpath.normpath(posixpath.join(base, href)) if base else posixpath.normpath(href)
    return path if path in z.namelist() else None


def fix_svg_pages(z, files, cover_path, size):
    """Cover pages that draw the cover in an SVG with a fixed box: set the box to the new picture's shape."""
    w, h = size
    name = posixpath.basename(cover_path)
    for n in z.namelist():
        if not re.search(r"\.x?html?$", n, re.I):
            continue
        t = (files.get(n) or z.read(n)).decode("utf-8", "ignore")
        if name not in t or "<svg" not in t:
            continue
        t2 = re.sub(r'(<svg\b[^>]*\bviewBox=")[^"]*(")', rf"\g<1>0 0 {w} {h}\g<2>", t, count=1)
        t2 = re.sub(r'(<image\b[^>]*?)\bwidth="[^"]*"', rf'\g<1>width="{w}"', t2, count=1)
        t2 = re.sub(r'(<image\b[^>]*?)\bheight="[^"]*"', rf'\g<1>height="{h}"', t2, count=1)
        if t2 != t:
            files[n] = t2.encode("utf-8")


def embed(data, cover_bytes, replace_own=False):
    """Returns (new_epub_bytes, info) or (None, info with problems). info["own_cover"]: file already has one."""
    info = {"problems": []}
    z = zipfile.ZipFile(io.BytesIO(data))
    opf_path = find_opf(z)
    opf = z.read(opf_path).decode("utf-8", "ignore")
    changed = {}
    added = []
    cp = cover_entry(z, opf_path, opf)
    if cp and not replace_own:
        info["own_cover"] = cp
        return None, info
    if cp and not cp.lower().endswith((".jpg", ".jpeg", ".png")):
        # GIF/WebP/SVG cover: add a JPEG next to it and point the cover item (and pages showing it) at that.
        # The old picture stays in the book, unreferenced, so every other file is still byte-identical.
        old = posixpath.basename(cp)
        new_name = "cover-embedded.jpg"
        new, size = encode(cover_bytes, "jpeg")
        cp_new = posixpath.join(posixpath.dirname(cp), new_name) if posixpath.dirname(cp) else new_name
        for n in z.namelist():
            if re.search(r"\.(x?html?|ncx|opf)$", n, re.I):
                t = z.read(n).decode("utf-8", "ignore")
                t2 = re.sub(rf'(["/]){re.escape(old)}"', rf'\g<1>{new_name}"', t)
                if n == opf_path:
                    t2 = re.sub(rf'(<(?:\w+:)?item\b[^>]*href="[^"]*{re.escape(new_name)}"[^>]*>)',
                                lambda m: re.sub(r'media-type="[^"]*"', 'media-type="image/jpeg"', m.group(1)), t2)
                if t2 != t:
                    changed[n] = t2.encode("utf-8")
        fix_svg_pages(z, changed, cp_new, size)
        added.append((cp_new, new))
        info["how"] = f"added {cp_new} in place of {old}"
        cp = cp_new
    elif cp:
        fmt = "png" if cp.lower().endswith(".png") else "jpeg"
        new, size = encode(cover_bytes, fmt)
        changed[cp] = new
        fix_svg_pages(z, changed, cp, size)
        info["how"] = f"replaced {cp}"
    else:
        new, size = encode(cover_bytes, "jpeg")
        base = posixpath.dirname(opf_path)
        cp = posixpath.join(base, "cover-embedded.jpg") if base else "cover-embedded.jpg"
        item = '<item id="cover-embedded" href="cover-embedded.jpg" media-type="image/jpeg" properties="cover-image"/>'
        if 'version="2' in opf[:400]:
            item = item.replace(' properties="cover-image"', "")
        opf2, n = re.subn(r"(</(?:\w+:)?manifest>)", item + r"\1", opf, count=1)
        meta = '<meta name="cover" content="cover-embedded"/>'
        opf2 = re.sub(r'<(?:\w+:)?meta\b[^>]*name="cover"[^>]*/>', "", opf2)
        opf2, m = re.subn(r"(</(?:\w+:)?metadata>)", meta + r"\1", opf2, count=1)
        if not (n and m):
            info["problems"].append("could not add a cover to the OPF")
            return None, info
        changed[opf_path] = opf2.encode("utf-8")
        added.append((cp, new))
        info["how"] = "added a cover (book had none)"
    info["size"] = size
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zout:
        for zi in z.infolist():
            if zi.filename == "mimetype":
                m = zipfile.ZipInfo("mimetype", zi.date_time)
                m.compress_type = zipfile.ZIP_STORED
                zout.writestr(m, z.read("mimetype"))
        for zi in z.infolist():
            if zi.filename == "mimetype":
                continue
            body = changed.get(zi.filename, z.read(zi.filename))
            ni = zipfile.ZipInfo(zi.filename, zi.date_time)
            ni.compress_type = zipfile.ZIP_STORED if zi.filename.lower().endswith((".jpg", ".jpeg", ".png")) else zipfile.ZIP_DEFLATED
            zout.writestr(ni, body)
        for name, body in added:
            ni = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            ni.compress_type = zipfile.ZIP_STORED
            zout.writestr(ni, body)
    out = buf.getvalue()
    # Checks
    z2 = zipfile.ZipFile(io.BytesIO(out))
    if z2.testzip() is not None:
        info["problems"].append("zip test failed")
    if z2.namelist()[0] != "mimetype" or z2.getinfo("mimetype").compress_type != zipfile.ZIP_STORED:
        if "mimetype" in z.namelist():
            info["problems"].append("mimetype not first/stored")
    if set(z2.namelist()) != set(z.namelist()) | {a for a, _ in added}:
        info["problems"].append("file list changed")
    for n in z.namelist():
        if n not in changed and z2.read(n) != z.read(n):
            info["problems"].append(f"{n} changed unexpectedly")
    try:
        minidom.parseString(z2.read(opf_path))
    except Exception as e:  # noqa: BLE001
        try:
            minidom.parseString(z.read(opf_path))
            info["problems"].append(f"OPF no longer parses: {e}")
        except Exception:  # noqa: BLE001
            pass                                     # it never parsed as strict XML; readers cope
    try:
        Image.open(io.BytesIO(z2.read(cp))).verify()
    except Exception as e:  # noqa: BLE001
        info["problems"].append(f"new cover unreadable: {e}")
    return (None if info["problems"] else out), info


def main():
    args = sys.argv[1:]
    if args[:1] == ["--local"]:
        src, cov, dst = args[1:4]
        out, info = embed(Path(src).read_bytes(), Path(cov).read_bytes(), replace_own="--replace" in args)
        print(info)
        if out:
            Path(dst).write_bytes(out)
        return
    apply = "--apply" in args
    limit = int(args[args.index("--limit") + 1]) if "--limit" in args else None
    only = args[args.index("--only") + 1].lower() if "--only" in args else None

    books = json.load(open(ROOT / "bookshelf/data.json"))
    decisions = {x["id"]: x.get("decision", "") for x in load_json(ROOT / "content/cover_sourcing.json", [])}
    ov = load_json(ROOT / "content/book_overrides.json", {"books": {}})["books"]
    cat = {f["id"]: f for f in load_json(ROOT / "content/gdrive_books_catalog.json", [])}
    state = load_json(STATE, {})
    todo = []
    for b in books:
        if not needs_embed(b, decisions.get(b["id"], ""), ov.get(b["id"])):
            continue
        if only and only not in (b["title"] + " " + b["author"] + " " + b["id"]).lower():
            continue
        e = cat.get(b["drive_id"])
        if not e:
            continue
        s = state.get(b["drive_id"]) or {}
        if s.get("cover_url") == b["cover_url"] and s.get("size") == e.get("size_bytes"):
            continue                                   # already carries this cover
        todo.append((b, e))
    print(f"{len(todo)} EPUB(s) need the shelf cover inside the file")
    if not apply:
        for b, e in todo[:400]:
            print(f"  {e['filename']}")
        print("Dry run only. Re-run with --apply.")
        return
    todo = todo[:limit] if limit else todo
    shutil.rmtree(STAGING, ignore_errors=True)
    ready, skipped = [], 0
    for b, e in todo:
        try:
            r = subprocess.run(["rclone", "cat", f"gdrive:Books/{e['path']}"], capture_output=True, timeout=900)
            data = r.stdout
            cover = fetch_cover(b["cover_url"])
            out, info = embed(data, cover, replace_own=b["drive_id"] in REPLACE_OWN)
        except Exception as ex:  # noqa: BLE001
            out, info = None, {"problems": [f"{type(ex).__name__}: {ex}"]}
        if info.get("own_cover"):                    # remembered, so the daily run doesn't download it again
            state[b["drive_id"]] = {"title": b["title"], "cover_url": b["cover_url"], "size": e.get("size_bytes"),
                                    "kept": f"file has its own cover ({info['own_cover']})"}
            print(f"KEEP {e['filename']}: has its own cover", flush=True)
            continue
        if not out:
            skipped += 1
            print(f"SKIP {e['filename']}: {'; '.join(info['problems'])[:300]}", flush=True)
            continue
        dst = STAGING / e["path"]
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(out)
        ready.append((b, e, info, hashlib.md5(data).hexdigest()))
        print(f"..   {e['filename']}: {info['how']}", flush=True)
    still = []
    for item in ready:
        if drive_unchanged(item[1]["path"], item[3]):
            still.append(item)
        else:
            print(f"LATER {item[1]['filename']}: changed on Drive during this run, left alone")
            (STAGING / item[1]["path"]).unlink(missing_ok=True)
    ready = still
    save_json(STATE, state)
    print(f"{len(ready)} ready, {skipped} skipped. Uploading…", flush=True)
    if ready:
        r = subprocess.run(["rclone", "copy", str(STAGING), "gdrive:Books", "--transfers", "16", "--checkers", "16",
                            "--no-update-modtime"], capture_output=True, text=True)
        if r.returncode:
            print("Upload problems:", r.stderr.strip()[-600:])
        remote = subprocess.run(["rclone", "lsjson", "-R", "--fast-list", "--files-only", "--include", "*.epub",
                                 "gdrive:Books"], capture_output=True, text=True)
        rem = {x["Path"]: x for x in json.loads(remote.stdout or "[]")}
        for b, e, info, _ in ready:
            x = rem.get(e["path"]) or {}
            ok = x.get("Size") == (STAGING / e["path"]).stat().st_size
            print(("ok   " if ok else "FAIL ") + e["filename"])
            if ok:
                state[b["drive_id"]] = {"title": b["title"], "cover_url": b["cover_url"], "how": info["how"],
                                        "size": x.get("Size"),
                                        "at": datetime.now().isoformat(timespec="seconds")}
        save_json(STATE, state)
    shutil.rmtree(STAGING, ignore_errors=True)
    print("Done. Re-sync the catalog: python3 scripts/sync_drive_catalog.py")


if __name__ == "__main__":
    main()
