#!/usr/bin/env python3
"""Technical customizer, part 1: scan a base reader of a technical or scientific text and draft its changes.

Usage: python3 tech.py reader.json tech-changes.json

Finds, for Claude to work from:
  - cross-references ("§ 3", "Section 5", "Chapter IV", "Part 2") and links each to its unit or section when the
    number matches one; figure and table mentions ("Fig. 2", "Table 1") with their passages; page references
  - scraps of figures and formulas that came through as text (common in scanned books), marked {"k": "fig"} so
    they fold into one closed box instead of interrupting the reading
  - candidate terms: acronyms, phrases the text defines ("is called", "known as", "we shall call"), and repeated
    technical phrases, each with a passage id
Writes tech-changes.json with the links, the figure scraps, styling and Ask Claude guidance filled in, and an
EMPTY glossary (whoswho), summaries and figures for Claude to fill in before running customize.py.
"""
import json, re, sys, collections

rp, outp = sys.argv[1:3]
R = json.load(open(rp, encoding='utf-8'))
units = [c for c in R['chapters'] if not c.get('whoswho')]

ROMAN = {'i': 1, 'v': 5, 'x': 10, 'l': 50, 'c': 100}
def numval(s):
    s = s.strip().lower()
    if s.isdigit(): return int(s)
    if re.fullmatch(r'[ivxlc]+', s):
        n = 0
        for i, ch_ in enumerate(s):
            v = ROMAN[ch_]; n += -v if i + 1 < len(s) and ROMAN[s[i + 1]] > v else v
        return n
    return None

def walk():
    for ui, c in enumerate(units, 1):
        for si, s in enumerate(c['secs']):
            for pi, x in enumerate(s['items']):
                yield f'ch{ui}-s{si}-p{pi}', x

# units and numbered sections by their number
by_num = {}
for ui, c in enumerate(units, 1):
    n = numval(c.get('label') or '')
    if n: by_num[n] = f'ch{ui}'
sec_num = {}
for ui, c in enumerate(units, 1):
    k = 0
    for si, s in enumerate(c['secs']):
        if s['title']:
            k += 1; sec_num[f'{c.get("label") or ui}.{k}'] = f'ch{ui}-s{si}'

# ---- cross-references ----
XREF = re.compile(r'(?<![\w])(§\s?(\d+(?:\.\d+)?)|(?i:Section|Sec\.|Chapter|Chap\.|Ch\.|Part)\s+(\d+(?:\.\d+)?|[IVXLC]+)\b)')
FIGREF = re.compile(r'\b((?:Fig(?:ure|\.)|Table|Plate|Diagram)\s?(\d+|[IVXLC]+|[ivx]+)\b)', re.I)
PAGEREF = re.compile(r'\((?:see\s)?pp?\.\s?\d+[^)]{0,20}\)')
links, unresolved, figmentions, pagerefs = {}, collections.Counter(), collections.defaultdict(list), collections.Counter()
for pid, x in walk():
    if x['k'] in ('code', 'pre', 'lbl'): continue
    for g in XREF.finditer(x['t']):
        ph, num = g.group(1), g.group(2) or g.group(3)
        tgt = sec_num.get(num) if '.' in num else by_num.get(numval(num))
        if tgt: links[ph] = tgt
        else: unresolved[ph] += 1
    for g in FIGREF.finditer(x['t']): figmentions[g.group(1)].append(pid)
    for g in PAGEREF.finditer(x['t']): pagerefs[g.group(0)] += 1

# ---- figure scraps ----
def scrap(t):
    words = re.findall(r"[A-Za-z][a-z’'-]+", t)
    low = [w for w in words if w.islower() and len(w) >= 3]
    return len(t) < 400 and len(low) <= 3 and not re.match(r'^[A-Z][\w.]{0,14}:\s', t)   # not a "Q: ..." dialogue line
def junk(t):   # no ordinary word at all: formula pieces, labels, arrows
    if re.search(r'[a-z][.!?]["”’]?$', t): return False
    return not any(w.islower() and len(w) >= 3 for w in re.findall(r"[A-Za-z][a-z’'-]+", t))
figitems = {}
NOSCRAP = re.compile(r'(?i)^(opening|front|references?|bibliography|notes|acknowledg|works cited|literature cited|sources|index)\b')
for ui, c in enumerate(units, 1):
    if NOSCRAP.match(c.get('title') or ''): continue   # affiliations and reference lists are short, but not figure scraps
    for si, s in enumerate(c['secs']):
        its = s['items']; i = 0
        while i < len(its):
            j = i
            while j < len(its) and its[j]['k'] in ('p', 'q', 'v', 'lbl', 'li', 'h3') and scrap(its[j]['t']): j += 1
            run = its[i:j]
            if len(run) >= 2 and any(junk(x['t']) for x in run) or (len(run) == 1 and junk(run[0]['t']) and len(run[0]['t'].split('\n')) >= 3):
                for k in range(i, j): figitems[f'ch{ui}-s{si}-p{k}'] = {'k': 'fig'}
            i = max(j, i + 1)

# ---- candidate terms ----
DEF = re.compile(r'(?:is|are) (?:called|termed|known as|defined as|referred to as)|we (?:shall |will )?(?:call|define|term)|'
                 r'so-called|i\.e\.|that is to say|by which (?:I|we) mean', re.I)
ACR = re.compile(r'\b(?:[A-Z]\.){2,}|\b[A-Z]{2,6}s?\b')
STOP = set('the a an and or of to in on at for with by from as is are was were be been this that these those it its which who '
           'not but if then than so such can may will would shall should could has have had into upon also there their our we '
           'one two any all some more most other only very much each what when where how his her he she they them'.split())
defs, acr, bigr = [], collections.Counter(), collections.Counter()
first = {}
backm = {f'ch{ui}' for ui, c in enumerate(units, 1) if NOSCRAP.match(c.get('title') or '')}   # front matter, references
for pid, x in walk():
    if x['k'] in ('code', 'pre', 'fig') or pid in figitems or pid.split('-')[0] in backm: continue
    t = x['t']
    for sent in re.split(r'(?<=[.!?])\s+', t):
        if DEF.search(sent) and len(defs) < 200: defs.append({'pid': pid, 'sentence': sent[:300]})
    for g in ACR.finditer(t):
        w = g.group(0)
        if w in ('I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX', 'X', 'A', 'OK') or len(w.strip('.')) < 2: continue
        acr[w] += 1; first.setdefault(('a', w), pid)
    ws = re.findall(r"[a-z][a-z-]{3,}", t.lower())
    for a_, b_ in zip(ws, ws[1:]):
        if a_ in STOP or b_ in STOP: continue
        bigr[f'{a_} {b_}'] += 1; first.setdefault(('b', f'{a_} {b_}'), pid)
acrs = [{'term': w, 'count': n, 'first': first[('a', w)]} for w, n in acr.most_common(60) if n >= 2]
phrases = [{'term': w, 'count': n, 'first': first[('b', w)]} for w, n in bigr.most_common(80) if n >= 3]

CSS = """/* technical: terms and cross-references */
.who-m[data-kick="TERM"]{text-decoration-style:dotted}"""
GUIDE = ("This is a technical or scientific text. When the reader asks about a passage, first say plainly what it claims, "
         "in everyday words, then explain any terms, symbols, formulas or experiments it relies on, with a small concrete "
         "example where that helps. Show how the step fits the author's larger argument. Say where the science or the "
         "technology has moved on since it was written, and what has held up, without talking down to the reader. If a "
         "figure or formula in the passage came through garbled, say what it most likely showed.")
units_list = [{'id': f'ch{ui}', 'label': c.get('label', ''), 'title': c['title'],
               'sections': [{'id': f'ch{ui}-s{si}', 'title': s['title']} for si, s in enumerate(c['secs']) if s['title']],
               'opening': ' '.join(x['t'] for s in c['secs'][:1] for x in s['items'][:2])[:300]}
              for ui, c in enumerate(units, 1)]
changes = {
    'kind': R['meta'].get('kind') or 'technical',
    'css': CSS, 'guidance': GUIDE,
    'links': {**(R.get('links') or {}), **links},
    'items': figitems,
    'whoswho': {'title': 'Key Terms', 'kicker': 'TERM', 'page': True, 'link_mentions': True, 'groups': []},
    'summaries': {},
    'figures': R.get('figures') or {},
    '_for_claude': {
        'todo': [
            'whoswho.groups: a glossary of the terms a non-specialist needs (usually 15-60), grouped by topic. "name" as the '
            'text writes it; "aliases" for plural and other forms the text uses; "desc" one or two plain sentences, as the text '
            'uses the term (note if today\'s meaning differs). Use the candidates below and your own reading. A group of the '
            'people the text cites can be added with "kicker": "PERSON".',
            'summaries: an "In brief" of one to three plain sentences for each unit (and each titled section of a long unit), '
            'saying what it argues or shows. Use the openings below and your knowledge of the text.',
            'links: check the cross-references found below; delete any that point to the wrong place, and add ones the '
            'scan missed (e.g. "the previous chapter" is too vague, leave it). Figure mentions link to figures you add.',
            'figures: for each figure the text mentions that is missing or garbled, you may add {"label": "Fig. 2", '
            '"caption": what it showed} after the passage that first mentions it, and an inline "svg" only for a simple '
            'diagram you can draw faithfully (axes, boxes and arrows); say in the caption that it is redrawn. Then link '
            '"Fig. 2": "fig-<that passage id>" in links.',
            'items: the figure scraps found are marked {"k": "fig"}; remove any that are real text.',
            'Delete this _for_claude block, then run customize.py.'],
        'units': units_list,
        'unresolved_refs': dict(unresolved),
        'figure_mentions': {k: v[:5] for k, v in figmentions.items()},
        'page_refs': dict(pagerefs.most_common(30)),
        'definitions': defs[:150], 'acronyms': acrs, 'phrases': phrases,
    },
}
json.dump(changes, open(outp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(f'{len(units)} units; {len(links)} cross-references linked' + (f', {sum(unresolved.values())} not matched: ' + ', '.join(list(unresolved)[:8]) if unresolved else ''))
print(f'{len(figmentions)} figures/tables mentioned: ' + ', '.join(list(figmentions)[:10]))
print(f'{len(figitems)} passages look like figure scraps (marked "fig")')
print(f'{len(defs)} defining sentences, {len(acrs)} acronyms, {len(phrases)} repeated phrases')
print(f'wrote {outp}: fill in the glossary, summaries and figures (see _for_claude), then run customize.py')
