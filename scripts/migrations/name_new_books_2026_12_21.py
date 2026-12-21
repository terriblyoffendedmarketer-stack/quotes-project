# name_new_books_2026_12_21.py — one-time: correct names for the 13 books added 2026-12-21 (evening).
# Checked against each file's own metadata/title page and Apple Books' listing. Osho books credited to "Osho"
# like the rest of the shelf (Open Library said "Osho International Foundation" / "Bhagwan Rajneesh").
# Usage: python3 scripts/migrations/name_new_books_2026_12_21.py ; then rename_drive_files.py --apply
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from shelf_common import load_json, save_json  # noqa: E402

NAMES = {  # Drive id: (title, author, how it was checked)
    "13dwT39uQjLFTV7SfG3qGFHIxpUZC-D5x": ("Everyday Osho", "Osho", "EPUB metadata + Apple Books"),
    "15PsytfBPt0XvU3PwpcBlACRNdWAfKWxE": ("Forgiveness: The Strength Lies in Anger", "Osho", "full title from the user"),
    "18LeVRGvE5zZ0lxN5jA4nVHq5wE6BtTME": ("Socrates Poisoned Again After 25 Centuries", "Osho", "EPUB metadata"),
    "1BA6CdHil254_6uCZ69N3t8ORLYTJpaKo": ("Trust: Living Spontaneously and Embracing Life", "Osho", "full title from the user"),
    "1QrWTzrjrZo8rZi4e463m5AorainJvwdn": ("LSD: Shortcut to False Samadhi", "Osho", "EPUB metadata (short talk)"),
    "1WWSkDVSCtkniXoMeVw2NImQnA4BYvdU4": ("Learning to Silence the Mind: Wellness Through Meditation", "Osho",
                                          "EPUB metadata (St. Martin's)"),
    "1XhQzwn7nBSlURODqIXR0DXcnaSpZmDow": ("202 Jokes of Mulla Nasrudin", "Osho", "EPUB metadata"),
    "1oSupP9yRJbgyrxfY7T1zOfm2hUDFYS55": ("The Magic of Self-Respect: Awakening to Your Own Awareness", "Osho",
                                          "EPUB metadata + Apple Books"),
    "1M1RcBtqVBidEHIb_614d4LDuyO1Zhw_X": ("Main Mrityu Sikhata Hoon", "Osho", "PDF first page: मैं मृत्यु सिखाता हूं"),
    "1fsIDt0SQ2SAPcoe5owkeERX5jKmU_U7J": ("Chip War: The Fight for the World's Most Critical Technology",
                                          "Chris Miller", "EPUB metadata (Scribner 2022)"),
    "1qyEpeBy8xPgrY3BIVXdBaGilFpIAGskS": ("A Field Guide to Getting Lost", "Rebecca Solnit", "EPUB metadata"),
    "1wARSVuHv9587W5AhOrL17zkKhhgnTal2": ("Dune Messiah (Dune 2)", "Frank Herbert", "EPUB metadata"),
    "1utltYpgJiiftffmmwWPDIbypZqKfBFlb": ("Children of Dune (Dune 3)", "Frank Herbert", "EPUB metadata"),
}
names = load_json(ROOT / "content/book_names.json", {})
confirmed = load_json(ROOT / "content/name_confirmed.json", {})
for i, (t, a, note) in NAMES.items():
    names[i] = {"author": a, "title": t}
    confirmed[i] = {"title": t, "author": a, "checked": "2026-12-21", "note": note}
save_json(ROOT / "content/book_names.json", names)
save_json(ROOT / "content/name_confirmed.json", confirmed)
print(f"named {len(NAMES)} books")
