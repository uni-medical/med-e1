#!/usr/bin/python3
"""build.py <the files/ of the raw resource clinical-norms> [<the directory to write to>]

Builds the library's index next to this script (or in the directory given): norms.sqlite and norms.json, which git
does not keep (.gitignore). Run it in a process's copy of this plugin whenever the raw resource has a new get.

    norms          one row a norm of the collection's index.json: its id, title, authority, year, kind, the
                   activities (AAMC Core EPAs) and kinds of clinical task it governs, what it is, what doing the work
                   well means by it, its citation, url and access, and whether its text was collected
    files          one row a collected file of a norm (a PDF), with its number of pages
    pages          one row a page of a collected PDF (pdftotext), with its norm, file and page number
    pages_fts      full-text search over the pages (FTS5, porter stemming)
    norms_fts      full-text search over the norms' titles, what they are and what doing the work well means
    meta           the collection's own description and its activities (EPA 1..13 and their titles)

norms.json: where the library comes from (the resource's files/, its get), counts, and the sha256 of its content.
The same files give the same content (sorted walks, no times stored).
"""
import hashlib
import json
import os
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def pdf_pages(pdf: Path) -> list[str]:
    p = subprocess.run(['pdftotext', '-q', '-enc', 'UTF-8', str(pdf), '-'], capture_output=True)
    text = p.stdout.decode('utf-8', 'replace')
    pages = text.split('\f')
    if pages and not pages[-1].strip():
        pages = pages[:-1]
    return [re.sub(r'[ \t]+\n', '\n', pg).strip() for pg in pages]


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(__doc__.split('\n\n')[0])
    src = Path(sys.argv[1]).resolve()
    out = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else HERE
    index = json.loads((src / 'index.json').read_text())
    items = index['items']
    db_path, tmp = out / 'norms.sqlite', out / 'norms.sqlite.tmp'
    if tmp.exists():
        tmp.unlink()
    db = sqlite3.connect(tmp)
    db.executescript('''
        CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE norms (id TEXT PRIMARY KEY, title TEXT, short TEXT, authority TEXT, year TEXT, type TEXT, role TEXT,
                            epa TEXT, task_type TEXT, what TEXT, done_well TEXT, citation TEXT, url TEXT, access TEXT,
                            path TEXT, collected INTEGER);
        CREATE TABLE files (norm TEXT, file TEXT, pages INTEGER, bytes INTEGER, PRIMARY KEY (norm, file));
        CREATE TABLE pages (norm TEXT, file TEXT, page INTEGER, text TEXT, PRIMARY KEY (norm, file, page));
        CREATE VIRTUAL TABLE pages_fts USING fts5(text, norm UNINDEXED, file UNINDEXED, page UNINDEXED,
                                                  tokenize='porter unicode61');
        CREATE VIRTUAL TABLE norms_fts USING fts5(id UNINDEXED, title, what, done_well, tokenize='porter unicode61');
    ''')
    for key in ('_collection', '_what', '_spine'):
        if key in index:
            db.execute('INSERT INTO meta VALUES (?, ?)', (key.strip('_'), json.dumps(index[key], ensure_ascii=False)))
    n_files = n_pages = 0
    for e in sorted(items, key=lambda e: e['id']):
        files_dir = src / e['path'] / 'files'
        pdfs = sorted(f for f in files_dir.glob('*') if f.is_file() and f.suffix.lower() == '.pdf') if files_dir.is_dir() else []
        collected = bool(e.get('collected')) and bool(pdfs)
        db.execute('INSERT INTO norms VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', (
            e['id'], e.get('title'), e.get('short'), e.get('authority'), str(e.get('year') or ''), e.get('type'),
            e.get('role'), ','.join(str(x) for x in e.get('epa') or []), ','.join(e.get('task_type') or []),
            e.get('what'), e.get('done_well'), e.get('citation'), e.get('url'), e.get('access'), e['path'], int(collected)))
        db.execute('INSERT INTO norms_fts VALUES (?,?,?,?)', (e['id'], e.get('title') or '', e.get('what') or '',
                                                            e.get('done_well') or ''))
        for pdf in pdfs:
            pages = pdf_pages(pdf)
            db.execute('INSERT INTO files VALUES (?,?,?,?)', (e['id'], pdf.name, len(pages), pdf.stat().st_size))
            n_files += 1
            for i, text in enumerate(pages, 1):
                db.execute('INSERT INTO pages VALUES (?,?,?,?)', (e['id'], pdf.name, i, text))
                db.execute('INSERT INTO pages_fts VALUES (?,?,?,?)', (text, e['id'], pdf.name, i))
                n_pages += 1
    db.commit()
    h = hashlib.sha256()
    for table, order in (('meta', 'key'), ('norms', 'id'), ('files', 'norm, file'), ('pages', 'norm, file, page')):
        for row in db.execute(f'SELECT * FROM {table} ORDER BY {order}'):
            h.update(json.dumps(row, ensure_ascii=False).encode() + b'\n')
    db.execute('VACUUM')
    db.close()
    os.replace(tmp, db_path)
    os.chmod(db_path, 0o644)
    get = next((x for x in src.parts if x.startswith('get_')), None)
    info = {'source': str(src), 'get': get, 'norms': len(items),
            'collected': sum(1 for e in items if e.get('collected')), 'files': n_files, 'pages': n_pages,
            'content_sha256': h.hexdigest(), 'bytes': db_path.stat().st_size}
    (out / 'norms.json').write_text(json.dumps(info, indent=1) + '\n')
    os.chmod(out / 'norms.json', 0o644)
    print(json.dumps(info))


if __name__ == '__main__':
    main()
