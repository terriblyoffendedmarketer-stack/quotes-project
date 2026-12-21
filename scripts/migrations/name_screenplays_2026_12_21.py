# name_screenplays_2026_12_21.py — one-time: proper "Title (Screenplay)" names + writers for the 22 scripts uploaded
# 2026-12-21 as web-style filenames (pulp-fiction-1994.pdf). Writers read from each PDF's own title page
# (Obsession and The Social Network have image-only title pages: read by eye).
# Usage: python3 scripts/migrations/name_screenplays_2026_12_21.py   (after sync_drive_catalog.py has seen the files)
# Writes content/book_names.json and content/name_confirmed.json (so rename_drive_files.py may rename them).
# Gotchas: the filename parser makes "Pulp Fiction 1994 — Unknown" from these slugs; Open Library can't verify
#   screenplays, so the renamer would hold every one of them without the hand-checked entries.
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from shelf_common import load_json, save_json  # noqa: E402

NAMES = {
    "a-few-good-men-1992.pdf": ("A Few Good Men (Screenplay)", "Aaron Sorkin"),
    "adolescence-103-episode-3-2025.pdf": ("Adolescence: Episode 3 (Teleplay)", "Stephen Graham & Jack Thorne"),
    "anora-2024.pdf": ("Anora (Screenplay)", "Sean Baker"),
    "baby-driver-2017.pdf": ("Baby Driver (Screenplay)", "Edgar Wright"),
    "django-unchained-2012.pdf": ("Django Unchained (Screenplay)", "Quentin Tarantino"),
    "everything-everywhere-all-at-once-2022.pdf": ("Everything Everywhere All at Once (Screenplay)",
                                                   "Daniel Kwan & Daniel Scheinert (Daniels)"),
    "fight-club-1999.pdf": ("Fight Club (Screenplay)", "Jim Uhls (based on Chuck Palahniuk)"),
    "hot-fuzz-2007.pdf": ("Hot Fuzz (Screenplay)", "Simon Pegg & Edgar Wright"),
    "obsession-2026.pdf": ("Obsession (Screenplay)", "Curry Barker"),
    "past-lives-2023.pdf": ("Past Lives (Screenplay)", "Celine Song"),
    "poor-things-2023.pdf": ("Poor Things (Screenplay)", "Tony McNamara (based on Alasdair Gray)"),
    "project-hail-mary-2026.pdf.pdf": ("Project Hail Mary (Screenplay)", "Drew Goddard (based on Andy Weir)"),
    "pulp-fiction-1994.pdf": ("Pulp Fiction (Screenplay)", "Quentin Tarantino & Roger Avary"),
    "reservoir-dogs-1992.pdf": ("Reservoir Dogs (Screenplay)", "Quentin Tarantino"),
    "scrubs-101-my-first-day-2001.pdf": ("Scrubs: My First Day (Teleplay)", "Bill Lawrence"),
    "severance-210-cold-harbor-2025.pdf": ("Severance: Cold Harbor (Teleplay)", "Dan Erickson"),
    "shaun-of-the-dead-2004.pdf": ("Shaun of the Dead (Screenplay)", "Simon Pegg & Edgar Wright"),
    "social-network-the-may-28-09.pdf": ("The Social Network (Screenplay)", "Aaron Sorkin"),
    "ted-lasso-101-pilot-2020.pdf": ("Ted Lasso: Pilot (Teleplay)", "Jason Sudeikis & Bill Lawrence"),
    "ted-lasso-205-rainbow-2021.pdf": ("Ted Lasso: Rainbow (Teleplay)", "Bill Wrubel"),
    "the-breakfast-club-1985.pdf": ("The Breakfast Club (Screenplay)", "John Hughes"),
    "the-interview-2014.pdf": ("The Interview (Screenplay)", "Dan Sterling"),
}
catalog = load_json(ROOT / "content/gdrive_books_catalog.json", [])
names = load_json(ROOT / "content/book_names.json", {})
confirmed = load_json(ROOT / "content/name_confirmed.json", {})
found = 0
for f in catalog:
    if f["folder"] == "Screenplays" and f["filename"] in NAMES:
        t, a = NAMES[f["filename"]]
        names[f["id"]] = {"author": a, "title": t}
        confirmed[f["id"]] = {"title": t, "author": a, "checked": "2026-12-21",
                              "note": "writer from the script's own title page"}
        found += 1
save_json(ROOT / "content/book_names.json", names)
save_json(ROOT / "content/name_confirmed.json", confirmed)
print(f"named {found}/{len(NAMES)} screenplays")
