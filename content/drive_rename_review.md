# Drive renames held for review

These files were NOT renamed because the new name couldn't be confirmed by the filename, Open Library,
the quote bank, or the file's own metadata. If a proposed name is right, leave it; if wrong, fix it in
`content/book_names.json` (keyed by the Drive id shown). Then run `python3 scripts/rename_drive_files.py --apply --include-held` to rename these too.

- `Fiction ／ non fiction/_OceanofPDF.com_I_Who_have_never_known_men_-_Jacqueline_Hapman.epub` → **I Who Have Never Known Men - Jacqueline Hapman.epub** — author not confirmed (id `1d-ojEdMmg0aQiQ3edhdfXmhZmJVLZ1Rr`)
- `Fiction ／ non fiction/_OceanofPDF.com_The_Case_of_Literature_-_Arne_Hocker.pdf` → **The Case of Literature - Arne Hocker.pdf** — title not confirmed & author not confirmed (id `1e2ShlvWrz2X2gYxPWA-LkZK8PRTaQBtv`)
