#!/usr/bin/env python3
"""Build a stand-alone copy of the dashboard that runs in any browser – no Claude account needed.

  python3 tracker/demo/build_preview.py            # demo data -> tracker/demo/preview.html (edits lost on reload)
  python3 tracker/demo/build_preview.py --local    # empty tracker -> tracker/local.html, saved in the browser

The real page runs inside claude.ai, which provides `claude.use("db")`. Here a small stand-in serves the
data instead. With --local it keeps everything in the browser's localStorage (per browser and per file
location; clearing the browser's site data deletes it. To back up, run localStorage.getItem("job-hunt-local")
in the browser's developer console and save the output).
"""
import argparse
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
MOCK = """<script>
// In-memory stand-in for the claude.ai runtime (db + user capabilities), fed with demo data.
(() => {
const DEMO = __DATA__;
const PERSIST = __PERSIST__, KEY = "job-hunt-local";
let saved = null;
if (PERSIST) { try { saved = JSON.parse(localStorage.getItem(KEY)); } catch {} }
const init = saved || DEMO;
const store = { jobs: new Map(init.jobs.map(j => [j.id, j])), watch: new Map((init.watch || []).map(w => [w.id, w])) };
if (saved && saved["meta/scan"]) DEMO["meta/scan"] = saved["meta/scan"];
const persist = () => { if (PERSIST) localStorage.setItem(KEY, JSON.stringify({ jobs: [...store.jobs].map(([id, d]) => ({ id, ...d })), watch: [...store.watch].map(([id, d]) => ({ id, ...d })), "meta/scan": DEMO["meta/scan"] || null })); };
const subs = { jobs: [], watch: [] };
const snap = (name) => ({ docs: [...store[name].entries()].map(([id, d]) => ({ id, data: () => { const { id: _, ...rest } = d; return rest; } })) });
const emit = (name) => { persist(); subs[name].forEach(cb => cb(snap(name))); };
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
ap.add_argument("--out", default=None)
ap.add_argument("--local", action="store_true", help="start empty and keep your data in the browser")
a = ap.parse_args()
data = {"jobs": [], "watch": [], "meta/scan": None} if a.local else json.loads(pathlib.Path(a.data).read_text())
out = a.out or str(HERE.parent / "local.html" if a.local else HERE / "preview.html")
page = (HERE.parent / "index.html").read_text()
html = ('<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        + MOCK.replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")).replace("__PERSIST__", "true" if a.local else "false")
        + "</head><body>\n" + page + "\n</body></html>\n")
pathlib.Path(out).write_text(html)
print("wrote", out)
