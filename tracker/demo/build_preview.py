#!/usr/bin/env python3
"""Build a stand-alone preview of the dashboard with invented demo data – no Claude account needed.

  python3 tracker/demo/build_preview.py            # writes tracker/demo/preview.html, open it in a browser
  python3 tracker/demo/build_preview.py --data my.json

The real page runs inside claude.ai, which provides `claude.use("db")`. Here a small in-memory stand-in
serves demo-data.json instead; edits work until you reload. Used to make docs/board.png.
"""
import argparse
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
MOCK = """<script>
// In-memory stand-in for the claude.ai runtime (db + user capabilities), fed with demo data.
(() => {
const DEMO = __DATA__;
const store = { jobs: new Map(DEMO.jobs.map(j => [j.id, j])), watch: new Map((DEMO.watch || []).map(w => [w.id, w])) };
const subs = { jobs: [], watch: [] };
const snap = (name) => ({ docs: [...store[name].entries()].map(([id, d]) => ({ id, data: () => { const { id: _, ...rest } = d; return rest; } })) });
const emit = (name) => subs[name].forEach(cb => cb(snap(name)));
const db = {
  collection: (name) => ({
    onSnapshot: (cb) => { subs[name].push(cb); setTimeout(() => cb(snap(name))); return () => {}; },
    doc: (id) => ({ update: async (patch) => { Object.assign(store[name].get(id), patch); emit(name); } }),
    add: async (doc) => { store[name].set("demo-" + Date.now(), doc); emit(name); },
  }),
  doc: (path) => ({ onSnapshot: (cb) => { setTimeout(() => cb({ exists: !!DEMO[path], data: () => DEMO[path] })); return () => {}; } }),
};
window.claude = { use: async (cap) => cap === "db" ? db : cap === "user" ? { can: async () => true } : null };
})();
</script>
"""

ap = argparse.ArgumentParser()
ap.add_argument("--data", default=str(HERE / "demo-data.json"))
ap.add_argument("--out", default=str(HERE / "preview.html"))
a = ap.parse_args()
data = json.loads(pathlib.Path(a.data).read_text())
page = (HERE.parent / "index.html").read_text()
html = ('<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        + MOCK.replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
        + "</head><body>\n" + page + "\n</body></html>\n")
pathlib.Path(a.out).write_text(html)
print("wrote", a.out)
