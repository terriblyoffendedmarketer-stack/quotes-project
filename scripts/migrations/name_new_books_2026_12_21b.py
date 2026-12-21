# name_new_books_2026_12_21b.py — one-time: fix 4 names the parser got wrong for books uploaded 2026-12-21 (night).
# Checked against each EPUB's own title/author metadata (the Savannah Brown file's title field is an ASIN).
# Usage: python3 scripts/migrations/name_new_books_2026_12_21b.py ; then rename_drive_files.py --apply
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from shelf_common import load_json, save_json  # noqa: E402

NAMES = {
    "11Cu1Bpki8010u8goKypkbsL6_r8LG99e": ("Things in Nature Merely Grow", "Yiyun Li", "EPUB metadata (FSG)"),
    "1Gl7xzIfRSq5JNWhkIvN0L6iywZ4-W_YZ": ("The Opposite of Loneliness: Essays and Stories", "Marina Keegan",
                                          "EPUB metadata (Scribner)"),
    "1FgOU6UoKdLP760MpNM_3n85bCKPiCHsl": ("The Truth About Keeping Secrets", "Savannah Brown",
                                          "EPUB author + filename (Penguin 2019)"),
    "1xptQQD5bCqjuLwwAbiMlzNWpQLsLQlsq": ("The Essential Poetry", "Marina Tsvetaeva", "EPUB metadata (Glagoslav 2015)"),
}
names = load_json(ROOT / "content/book_names.json", {})
confirmed = load_json(ROOT / "content/name_confirmed.json", {})
for i, (t, a, note) in NAMES.items():
    names[i] = {"author": a, "title": t}
    confirmed[i] = {"title": t, "author": a, "checked": "2026-12-21", "note": note}
save_json(ROOT / "content/book_names.json", names)
save_json(ROOT / "content/name_confirmed.json", confirmed)
print(f"named {len(NAMES)} books")
