#!/usr/bin/env python3
"""Apply a customizing skill's changes to a saved reader (reader.json), then rebuild it with build.py.

Usage:
  python3 customize.py reader.json changes.json NAME OUT.html

NAME is the customizer's short name (play, historical, technical, ...). Running the same
customizer again replaces its earlier changes; different customizers add up.

changes.json may hold any of:
  "titles":    {"ch2": "The Quarrel and the Banishment", "ch2-s1": "Bolingbroke accuses Mowbray"}
               new titles for units (ch{i}, from 1) and sections (ch{i}-s{j}, from 0)
  "unit", "section_unit":  new names for the two outline levels, e.g. "Act" and "Scene"
  "kind":      what the document is, e.g. "play"
  "whoswho":   {"title": "Characters in the Play", "kicker": "CHARACTER", "intro": "...", "page": true, "link_mentions": false,
                "groups": [{"name": "Richard's friends", "entries": [{"name": "BUSHY", "aliases": ["Sir John Bushy"], "desc": "..."}]}]}
               a who's who of people, characters, places or terms. Name labels in the text that match a name
               or alias show its card on hover or tap; "page": true adds it as a page before the first unit.
               "link_mentions": true also marks the first mention of each name in every section of the running text.
               A group may have its own "kicker" (PERSON, PLACE, TERM) for its cards. An entry (or a place) may have
               "img" (a picture file beside reader.json, e.g. from scripts/wikimedia.py) and "credit"; the picture shows on
               the who's-who page with its credit and in the hover card.
  "guidance":  extra instructions for Ask Claude's margin notes, suited to this kind of document
  "css", "js": extra page styling and script
  "timeline":  {"title": "Timeline", "intro": "...", "events": [{"date": "1784", "label": "...", "desc": "...", "ref": "ch1-s0-p5"}]}
               dates in a movable, resizable window; each event jumps to its passage. Instead of "ref", "quote" (a few exact words from
               the passage) finds it.
  "places":    {"title": "Map", "note": "...", "items": [{"name": "Harper's Ferry", "aliases": ["Harpers Ferry"],
                "lat": 39.32, "lon": -77.74, "desc": "..."}]}
               a map drawn into the page (no map service). Mentions of each place in the text are found and linked.
  "links":     {"§ 3": "ch3", "Chapter IV": "ch5", "Fig. 2": "fig-ch4-s0-p12"}
               cross-references: every occurrence of the phrase in the running text links to a unit, section,
               passage (ch{i}-s{j}-p{k}) or figure (fig-<passage id>)
  "summaries": {"ch3": "One or two sentences on what this part argues."}  an "In brief" box at the top of a unit or
               section ("summaries_label" renames it). Clearly the editor's words, not the author's.
  "figures":   {"ch4-s0-p12": {"label": "Fig. 2", "caption": "...", "svg": "<svg ...>...</svg>"}}  a figure shown after
               that passage: an inline "svg" drawing, a "table" ({"head": [...], "rows": [[...]], "row_heads": true}),
               or "src" (an image file beside reader.json, such as figs/fig1.jpg, which is embedded; or a URL) with "alt"; and a caption. Its id is fig-<passage id>, for links.
               A list of figures after one passage is allowed; the second is fig-<passage id>-2, and so on.
  "items":     {"ch2-s1-p0": {"k": "aside"}, "ch2-s1-p4": {"inline_aside": "[]"}}
               {"k": "fig"} marks scraps of a figure's text (e.g. garbled by OCR); runs of them fold into one
               closed box ("figtext_label" renames it).
               changes to single items. Items are never added, removed or reordered, so that readers'
               saved notes and bookmarks stay attached to the same passages.

The base skill's build.py and template.html are found next to this script.
"""
import json, os, re, subprocess, sys

rp, cp, name, out = sys.argv[1:5]
R = json.load(open(rp, encoding='utf-8'))
C = json.load(open(cp, encoding='utf-8'))
if R.get('format') != 'readers-edition-reader': sys.exit('not a reader.json from readers-edition-base')
name = re.sub(r'[^a-z0-9-]', '', name.lower()) or 'custom'
ch = R['chapters']

def item(pid):
    m = re.fullmatch(r'ch(\d+)-s(\d+)-p(\d+)', pid)
    if not m: sys.exit(f'bad item id {pid}')
    i, j, k = map(int, m.groups())
    return ch[i - 1]['secs'][j]['items'][k]

done = []
for tid, t in (C.get('titles') or {}).items():
    m = re.fullmatch(r'ch(\d+)(?:-s(\d+))?', tid)
    if not m: sys.exit(f'bad title id {tid}')
    c = ch[int(m.group(1)) - 1]
    if m.group(2) is None: c['title'] = t
    else: c['secs'][int(m.group(2))]['title'] = t
if C.get('titles'): done.append(f"{len(C['titles'])} titles")
for pid, ch_ in (C.get('items') or {}).items():
    it = item(pid)
    for k, v in ch_.items():
        if k == 't': sys.exit('changing the words of the text is not allowed')
        if v is None: it.pop(k, None)
        else: it[k] = v
if C.get('items'): done.append(f"{len(C['items'])} items")
for k in ('unit', 'section_unit', 'kind'):
    if C.get(k):
        R['meta'][k] = C[k]
        if k != 'kind': R['structure'][k] = C[k]
        done.append(k)
if C.get('whoswho'):
    R['whoswho'] = C['whoswho']; done.append("who's who")
if C.get('timeline'):
    R['timeline'] = C['timeline']; done.append(f"timeline of {len(C['timeline'].get('events', []))} events")
if C.get('places'):
    R['places'] = C['places']; done.append(f"map of {len(C['places'].get('items', []))} places")
for k in ('links', 'figures', 'summaries'):
    if C.get(k): R[k] = C[k]; done.append(f'{len(C[k])} {k}')
for k in ('summaries_label', 'figtext_label'):
    if C.get(k): R[k] = C[k]
# extras are kept per customizer and combined
by = R.setdefault('extras_by', {})
by[name] = {k: C[k] for k in ('guidance', 'css', 'js') if C.get(k)}
R['extras'] = {k: '\n'.join(v[k] for v in by.values() if v.get(k)) for k in ('guidance', 'css', 'js')}
R['extras'] = {k: v for k, v in R['extras'].items() if v}
if name not in R.setdefault('customizations', []): R['customizations'].append(name)
R['stage'] = 'customized'
here = os.path.dirname(os.path.abspath(__file__))
os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
tmp = os.path.join(os.path.dirname(os.path.abspath(out)), 'reader.json')
json.dump(R, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False)
print(f'{name}: applied ' + (', '.join(done) if done else 'extras only'), flush=True)
r = subprocess.run([sys.executable, '-I', os.path.join(here, 'build.py'), tmp, '-', os.path.join(here, '..', 'assets', 'template.html'), out])
sys.exit(r.returncode)
