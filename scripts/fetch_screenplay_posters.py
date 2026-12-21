# fetch_screenplay_posters.py — finds the official film / TV poster for every screenplay on the shelf
# Usage: python3 scripts/fetch_screenplay_posters.py            # search + download previews, write report, change nothing
#        python3 scripts/fetch_screenplay_posters.py --apply    # also write the posters into content/book_overrides.json
# Requires: Python 3 stdlib, network (v3.sg.media-imdb.com, en.wikipedia.org). Then rebuild the shelf.
# Output: content/screenplay_posters.md (report), .cache/posters/<slug>.jpg (previews, to look at before --apply).
#
# How: IMDb's search-box lookup (public JSON, no key) returns each title's id, year, type and its studio poster
# at full size; a hit must match the title AND the year (±1) AND be a film / TV series. Sized to 600 px wide.
# Anything not found falls back to the Wikipedia infobox poster (smaller, but the real poster).
# Posters are saved with cover_source "poster", which scripts/source_covers.py leaves alone (like "user").
#
# Gotchas:
# - Apple's iTunes Search no longer returns films (media=movie gives 0 results, 2026-12) and imdb.com pages
#   block scripts; the suggestion JSON at v3.sg.media-imdb.com still works.
# - Title alone matches remakes and making-ofs ("Oldboy" 2013, "Stealing Pulp Fiction"): the year + type check
#   is what keeps the right one. Wikipedia rate-limits (HTTP 429) fast clients: one request a second.
# - Poster URLs end "._V1_.jpg"; "._V1_SX600.jpg" asks Amazon's image server for a 600 px wide copy.
import json
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from shelf_common import load_json, save_json  # noqa: E402

UA = {"User-Agent": "Mozilla/5.0 (Macintosh) reading-corner-posters"}
PREVIEWS = ROOT / ".cache/posters"
REPORT = ROOT / "content/screenplay_posters.md"
OVERRIDES = ROOT / "content/book_overrides.json"

# shelf title (before " (Screenplay)" / " (Teleplay)")  ->  (search term, year, kind, wikipedia page)
WORKS = {
    "(500) Days of Summer": ("500 Days of Summer", 2009, "movie", "500 Days of Summer"),
    "A Few Good Men": ("A Few Good Men", 1992, "movie", "A Few Good Men"),
    "Adolescence: Episode 3": ("Adolescence", 2025, "tv", "Adolescence (TV series)"),
    "Aligarh": ("Aligarh", 2016, "movie", "Aligarh (film)"),
    "American Fiction": ("American Fiction", 2023, "movie", "American Fiction (film)"),
    "Anora": ("Anora", 2024, "movie", "Anora"),
    "Arrival": ("Arrival", 2016, "movie", "Arrival (film)"),
    "Baby Driver": ("Baby Driver", 2017, "movie", "Baby Driver"),
    "Dangal": ("Dangal", 2016, "movie", "Dangal (film)"),
    "Dev.D": ("Dev.D", 2009, "movie", "Dev.D"),
    "Django Unchained": ("Django Unchained", 2012, "movie", "Django Unchained"),
    "Everything Everywhere All at Once": ("Everything Everywhere All at Once", 2022, "movie",
                                          "Everything Everywhere All at Once"),
    "Fight Club": ("Fight Club", 1999, "movie", "Fight Club"),
    "Gangs of Wasseypur: Part 1": ("Gangs of Wasseypur", 2012, "movie", "Gangs of Wasseypur – Part 1"),
    "Get Out": ("Get Out", 2017, "movie", "Get Out"),
    "Groundhog Day": ("Groundhog Day", 1993, "movie", "Groundhog Day (film)"),
    "Hot Fuzz": ("Hot Fuzz", 2007, "movie", "Hot Fuzz"),
    "Jojo Rabbit": ("Jojo Rabbit", 2019, "movie", "Jojo Rabbit"),
    "Logan": ("Logan", 2017, "movie", "Logan (film)"),
    "Mard Ko Dard Nahi Hota": ("The Man Who Feels No Pain", 2018, "movie", "Mard Ko Dard Nahi Hota"),  # IMDb: English title
    "Masaan": ("Masaan", 2015, "movie", "Masaan"),
    "Memories of Murder": ("Memories of Murder", 2003, "movie", "Memories of Murder"),
    "Obsession": ("Obsession", 2026, "movie", "Obsession (2026 film)"),
    "Oldboy": ("Oldboy", 2003, "movie", "Oldboy (2003 film)"),
    "Parasite": ("Parasite", 2019, "movie", "Parasite (2019 film)"),
    "Past Lives": ("Past Lives", 2023, "movie", "Past Lives (film)"),
    "Poor Things": ("Poor Things", 2023, "movie", "Poor Things (film)"),
    "Project Hail Mary": ("Project Hail Mary", 2026, "movie", "Project Hail Mary (film)"),
    "Pulp Fiction": ("Pulp Fiction", 1994, "movie", "Pulp Fiction"),
    "Reservoir Dogs": ("Reservoir Dogs", 1992, "movie", "Reservoir Dogs"),
    "Scrubs: My First Day": ("Scrubs", 2001, "tv", "Scrubs (TV series)"),
    "Severance: Cold Harbor": ("Severance", 2025, "tv", "Severance (TV series)"),
    "Shaun of the Dead": ("Shaun of the Dead", 2004, "movie", "Shaun of the Dead"),
    "Snowpiercer": ("Snowpiercer", 2013, "movie", "Snowpiercer"),
    "The Social Network": ("The Social Network", 2010, "movie", "The Social Network"),
    "Ted Lasso: Pilot": ("Ted Lasso", 2020, "tv", "Ted Lasso"),
    "Ted Lasso: Rainbow": ("Ted Lasso", 2021, "tv", "Ted Lasso"),
    "The Breakfast Club": ("The Breakfast Club", 1985, "movie", "The Breakfast Club"),
    "The Interview": ("The Interview", 2014, "movie", "The Interview (2014 film)"),
    "The Lunchbox": ("The Lunchbox", 2013, "movie", "The Lunchbox"),
    "The Martian": ("The Martian", 2015, "movie", "The Martian (film)"),
    "Tumbbad": ("Tumbbad", 2018, "movie", "Tumbbad"),
}


# Covers the user already likes (2026-12-21: "only Parasite and Get Out are okay"): never replaced.
KEEP = {"Parasite", "Get Out"}


def get_json(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
        return json.loads(r.read().decode("utf-8", "ignore"))


def key(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def imdb(term, year, kind):
    q = urllib.parse.quote(term.lower())     # keep punctuation: "dev.d" finds Dev.D, "dev d" finds people
    try:
        res = get_json(f"https://v3.sg.media-imdb.com/suggestion/x/{q}.json").get("d", [])
    except Exception:
        res = []
    time.sleep(0.5)
    want = {"feature", "movie"} if kind == "movie" else {"TV series", "TV mini-series", "tvSeries", "tvMiniSeries"}
    for r in res:
        img = (r.get("i") or {}).get("imageUrl")
        if not img or key(r.get("l", "")) != key(term) or r.get("q") not in want:
            continue
        if kind == "movie" and abs(int(r.get("y") or 0) - year) > 1:
            continue
        if kind == "tv" and int(r.get("y") or 0) > year:
            continue
        if img.endswith("._V1_.jpg"):
            img = img[: -len("._V1_.jpg")] + "._V1_SX600.jpg"
        return img, f"IMDb {r['id']}: {r.get('l')} ({r.get('y')}, {r.get('q')})"
    return None, ""


def wikipedia(page):
    q = {"action": "query", "format": "json", "prop": "pageimages", "piprop": "original", "redirects": "1",
         "titles": page}
    try:
        pages = get_json("https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(q))["query"]["pages"]
    except Exception:
        return None, ""
    finally:
        time.sleep(1)
    for p in pages.values():
        src = (p.get("original") or {}).get("source")
        if src:
            return src, f"Wikipedia: {p.get('title')}"
    return None, ""


def main():
    apply = "--apply" in sys.argv
    data = load_json(ROOT / "bookshelf/data.json", [])
    PREVIEWS.mkdir(parents=True, exist_ok=True)
    lines = ["# Screenplay posters", "", "| Book | Poster from | Shelf id |", "|---|---|---|"]
    found = {}
    for b in data:
        m = re.match(r"^(.*?)\s*\((?:[^()]*\s)?(?:Screenplay|Teleplay)\)\s*$", b.get("title", ""))
        if not m or m.group(1) not in WORKS or m.group(1) in KEEP:
            continue
        term, year, kind, wiki = WORKS[m.group(1)]
        url, src = imdb(term, year, kind)
        if not url:
            url, src = wikipedia(wiki)
        lines.append(f"| {b['title']} | {src or 'NOT FOUND'} | `{b['id']}` |")
        print(f"{'ok ' if url else '-- '} {b['title'][:55]:55} {src}")
        if url:
            found[b["id"]] = url
            try:
                req = urllib.request.Request(url, headers=UA)
                (PREVIEWS / f"{b['id'][:60]}.jpg").write_bytes(urllib.request.urlopen(req, timeout=20).read())
            except Exception as e:
                print("    preview failed:", e)
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(found)} posters found -> {REPORT.relative_to(ROOT)}; previews in {PREVIEWS.relative_to(ROOT)}")
    if apply:
        ov = load_json(OVERRIDES, {"books": {}})
        for i, url in found.items():
            o = ov["books"].setdefault(i, {})
            o.update({"cover_url": url, "cover_source": "poster"})
            o.pop("no_cover", None)
        save_json(OVERRIDES, ov)
        print(f"Applied to {OVERRIDES.name}. Now rebuild: python3 scripts/build_independent_bookshelf_app.py")


if __name__ == "__main__":
    main()
