// test_shelf_search.js — runs the shelf's search code (from scripts/templates/bookshelf.html) against
// bookshelf/data.json and prints the top results for a few queries, so ranking changes can be checked
// without a browser. Usage: node scripts/test_shelf_search.js ["query" ...]   Requires: node.
const fs = require("fs"), path = require("path");
const root = path.join(__dirname, "..");
const html = fs.readFileSync(path.join(root, "scripts/templates/bookshelf.html"), "utf8");
const code = html.slice(html.indexOf("    const SEARCH_FIELDS"), html.indexOf("    function getFilteredBooks()"));
const SHELF_DATA = JSON.parse(fs.readFileSync(path.join(root, "bookshelf/data.json"), "utf8"));
const run = new Function("SHELF_DATA", "raw", code + `
  const wholeOnly = /\\s$/.test(raw) && raw.trim() !== "";
  const qWords = wordsOf(raw), phrase = qWords.length > 1 ? qWords.join(" ") : "";
  return SHELF_DATA.map(b => [searchScore(b, qWords, wholeOnly, phrase), b]).filter(x => x[0])
    .sort((a, b) => b[0] - a[0]);`);
const queries = process.argv.slice(2).length ? process.argv.slice(2)
  : ["cat", "cat ", "cats", "save the cat", "vonegut", "bukowski", "murakami", "dostoevsky", "screenwriting", "dune"];
for (const q of queries) {
  const r = run(SHELF_DATA, q);
  console.log(`\n"${q}" → ${r.length} books`);
  r.slice(0, 8).forEach(([s, b]) => console.log(`  ${s.toFixed(1).padStart(5)}  ${b.title} — ${b.author}`));
}
