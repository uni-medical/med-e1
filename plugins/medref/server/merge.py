"""Merge source packs into the one full-text index the medref service searches.

Each source plugin carries one pack: an SQLite file with the rows of its source in four tables (sources,
documents, names, sections), every row with the rowid it has in the full index (the column `rid`; for sections,
`id`, which is the rowid).  The merged index is built from whatever packs are installed: the rows go back under
their own rowids, the full-text index is rebuilt over the sections, and the planner statistics are the index's
own.  With every pack installed the result has the same rows as the published index, so a search ranks exactly
as it does there.

    python3 merge.py <out.sqlite> [<pack.sqlite> ...]

Standard library only.
"""
from __future__ import annotations

import os
import sqlite3
import sys
from pathlib import Path

SCHEMA = [
    """CREATE TABLE sources(
  id TEXT PRIMARY KEY, label TEXT NOT NULL, license TEXT NOT NULL,
  version TEXT NOT NULL, url TEXT NOT NULL, note TEXT)""",
    """CREATE TABLE documents(
  id TEXT PRIMARY KEY, source TEXT NOT NULL, kind TEXT NOT NULL,
  title TEXT NOT NULL, subtitle TEXT, year TEXT, url TEXT, extra TEXT,
  sections INTEGER DEFAULT 0, chars INTEGER DEFAULT 0)""",
    """CREATE TABLE sections(
  id INTEGER PRIMARY KEY, doc_id TEXT NOT NULL, ordinal INTEGER,
  heading TEXT NOT NULL, text TEXT NOT NULL)""",
    'CREATE TABLE names(norm TEXT NOT NULL, doc_id TEXT NOT NULL)',
]
INDEXES = [
    'CREATE INDEX names_norm ON names(norm)',
    'CREATE INDEX sections_doc ON sections(doc_id)',
    'CREATE INDEX docs_source ON documents(source)',
    'CREATE INDEX docs_kind ON documents(kind)',
]
FTS = """CREATE VIRTUAL TABLE sections_fts USING fts5(
  heading, text, content='sections', content_rowid='id',
  tokenize='porter unicode61', columnsize=0)"""

# The planner statistics of the published index.  They are kept as they are (not recomputed), so a query is
# planned the same way whichever packs are installed.
STAT1 = [
    ('sections', 'sections_doc', '321995 6'),
    ('documents', 'docs_kind', '58078 6454'),
    ('documents', 'docs_source', '58078 4840'),
    ('documents', 'sqlite_autoindex_documents_1', '58078 1'),
    ('sections_fts_idx', 'sections_fts_idx', '19093 19093 1'),
]

COLUMNS = {
    'sources': 'id, label, license, version, url, note',
    'documents': 'id, source, kind, title, subtitle, year, url, extra, sections, chars',
    'names': 'norm, doc_id',
    'sections': 'id, doc_id, ordinal, heading, text',
}

# A pack's tables: the index's columns, and the row's rowid in the index as an INTEGER PRIMARY KEY (which, unlike
# an implicit rowid, no VACUUM renumbers).
PACK_SCHEMA = [
    'CREATE TABLE sources(rid INTEGER PRIMARY KEY, id TEXT NOT NULL, label TEXT NOT NULL, license TEXT NOT NULL, '
    'version TEXT NOT NULL, url TEXT NOT NULL, note TEXT)',
    'CREATE TABLE documents(rid INTEGER PRIMARY KEY, id TEXT NOT NULL, source TEXT NOT NULL, kind TEXT NOT NULL, '
    'title TEXT NOT NULL, subtitle TEXT, year TEXT, url TEXT, extra TEXT, sections INTEGER DEFAULT 0, '
    'chars INTEGER DEFAULT 0)',
    'CREATE TABLE names(rid INTEGER PRIMARY KEY, norm TEXT NOT NULL, doc_id TEXT NOT NULL)',
    'CREATE TABLE sections(id INTEGER PRIMARY KEY, doc_id TEXT NOT NULL, ordinal INTEGER, heading TEXT NOT NULL, '
    'text TEXT NOT NULL)',
]


def merge(out: Path, packs: list[Path]) -> dict:
    """Build `out` from `packs`; returns {table: rows}.  Writes beside `out` and renames, so a reader never sees
    a half-built index."""
    out = Path(out)
    tmp = out.with_name(out.name + '.building')
    if tmp.exists():
        tmp.unlink()
    con = sqlite3.connect(tmp)
    con.execute('PRAGMA journal_mode=OFF')
    con.execute('PRAGMA synchronous=OFF')
    for stmt in SCHEMA:
        con.execute(stmt)
    con.execute('ANALYZE')                  # creates sqlite_stat1 while the tables are empty (instant)
    con.execute('DELETE FROM sqlite_stat1')
    counts = dict.fromkeys(COLUMNS, 0)
    for pack in packs:
        con.execute('ATTACH DATABASE ? AS p', (f'file:{Path(pack).resolve()}?mode=ro&immutable=1',))
        for table, cols in COLUMNS.items():
            if table == 'sections':
                sql = f'INSERT INTO main.sections({cols}) SELECT {cols} FROM p.sections ORDER BY id'
            else:
                sql = f'INSERT INTO main.{table}(rowid, {cols}) SELECT rid, {cols} FROM p.{table} ORDER BY rid'
            counts[table] += con.execute(sql).rowcount
        con.commit()
        con.execute('DETACH DATABASE p')
    for stmt in INDEXES:
        con.execute(stmt)
    con.execute(FTS)
    con.execute("INSERT INTO sections_fts(sections_fts) VALUES('rebuild')")
    con.executemany('INSERT INTO sqlite_stat1(tbl, idx, stat) VALUES (?, ?, ?)', STAT1)
    con.commit()
    con.close()                             # no VACUUM: it would renumber the implicit rowids
    os.replace(tmp, out)
    return counts


if __name__ == '__main__':
    # Lookup-only and calculator profiles use an empty full-text index.
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    print(merge(Path(sys.argv[1]), [Path(p) for p in sys.argv[2:]]))
