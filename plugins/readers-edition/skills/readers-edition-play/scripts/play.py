#!/usr/bin/env python3
"""Play customizer, part 1: scan a base reader of a play and draft its changes.

Usage: python3 play.py reader.json play-changes.json
       python3 play.py --phrases reader.json play-changes.json
         for a play that was already customized: keeps everything and only turns on the play features of Key phrase

Reads reader.json (from readers-edition-base), prints what it found, and writes play-changes.json with:
  - items: stage directions set apart. A passage that is only a stage direction becomes "aside";
    a passage with stage directions inside it (e.g. "[He kneels.]") gets "inline_aside"
  - unit / section_unit: Act and Scene, when the outline used other names
  - kind, css and guidance for a play
  - whoswho and titles left EMPTY, with the speakers and openings listed under "_for_claude",
    for Claude to write before running customize.py
"""
import json, re, sys, collections

PHRASE_JS = "window.READER_PHRASES = {speakers: true};  /* Key phrase: record speaker, act and scene */"
args = sys.argv[1:]
phrases_only = '--phrases' in args
rp, outp = [x for x in args if x != '--phrases'][:2]
R = json.load(open(rp, encoding='utf-8'))
if phrases_only:
    old = (R.get('extras_by') or {}).get('play')
    if not old: sys.exit('This reader has not been customized as a play yet; run play.py without --phrases.')
    js = old.get('js', '')
    json.dump({**old, 'js': js if 'READER_PHRASES' in js else (js + '\n' + PHRASE_JS).strip()}, open(outp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'wrote {outp}: now run customize.py'); sys.exit()
ch = R['chapters']
OPEN = {'[': ']', '(': ')'}
SD_WORDS = re.compile(r'^(Enter|Re-enter|Exit|Exeunt|Exit all|Flourish|Alarum|Alarums|Sennet|Trumpets|Music|Thunder|Sound|Drums|Retreat|Dies|Dying|Kneels|They\b|He\b|She\b)\b')


def all_sd(t, o, c):
    """True when every line of the text is a stage direction in brackets (or the whole text is one)."""
    t = t.strip()
    if t.startswith(o) and t.endswith(c) and t.count(o) == 1: return True
    lines = [l.strip() for l in t.split('\n') if l.strip()]
    return bool(lines) and all(l.startswith(o) and l.endswith(c) for l in lines)


# which bracket do stage directions use?
cnt = collections.Counter()
for c in ch:
    for s in c['secs']:
        for x in s['items']:
            for o, cl in OPEN.items():
                cnt[o] += len(re.findall(re.escape(o) + r'(?:Enter|Exit|Exeunt|Re-enter|They|He|She|Flourish|Alarum)\b', x['t']))
br = max(cnt, key=cnt.get) if cnt and max(cnt.values()) >= 3 else '['
cb = OPEN[br]

items, speakers, first_seen, openings = {}, collections.Counter(), {}, []
n_aside = n_inline = 0
for i, c in enumerate(ch, 1):
    openings.append({'id': f'ch{i}', 'title': c['title']})
    for j, s in enumerate(c['secs']):
        texts = [x['t'] for x in s['items'] if x['k'] in ('v', 'p')][:6]
        if s['title'] or j == 0 and texts:
            openings.append({'id': f'ch{i}-s{j}', 'title': s['title'], 'opening': ' / '.join(t.replace('\n', ' / ') for t in texts)[:400]})
        for k, x in enumerate(s['items']):
            pid = f'ch{i}-s{j}-p{k}'
            if x['k'] == 'lbl':
                speakers[x['t']] += 1; first_seen.setdefault(x['t'], f'ch{i}-s{j}')
            elif x['k'] in ('v', 'p', 'q'):
                if all_sd(x['t'], br, cb) or (x['k'] == 'p' and SD_WORDS.match(x['t']) and len(x['t']) < 160 and x['t'].endswith('.')
                                               and (k == 0 or s['items'][k - 1]['k'] != 'lbl')):
                    items[pid] = {'k': 'aside'}; n_aside += 1
                elif br in x['t'] and cb in x['t']:
                    items[pid] = {'inline_aside': br + cb}; n_inline += 1

CSS = """/* play: speeches hang under the speaker's name; stage directions set apart */
.sec .lbl{color:#7a2e1e;margin-bottom:0}
body.dark .sec .lbl{color:#e0a080}
.sec .lbl + p.ah:not(.aside){padding-left:1.4em;margin-top:0}
p.aside{margin-left:0}"""
GUIDE = ("This is a play, meant to be performed. When the reader asks about a passage, say who is speaking, to whom and why "
         "if it helps; paraphrase difficult lines into plain modern English; point out wordplay, imagery, irony and shifts "
         "between verse and prose; and mention how the moment might be staged or has been played. Where the play draws on "
         "history or sources, say briefly where it departs from them.")
st = R.get('structure', {})
changes = {
    'kind': 'play',
    'items': items,
    'css': CSS,
    'js': PHRASE_JS,
    'guidance': GUIDE,
    'whoswho': {'title': 'Characters in the Play', 'kicker': 'CHARACTER', 'page': True, 'groups': []},
    'titles': {},
    '_for_claude': {
        'todo': ['Fill whoswho.groups: group the characters as the play does (families, factions, households), '
                 'one entry per speaker with "name" as the speaker label is written, "aliases" for other spellings '
                 'or titles, and a one-line "desc" that gives no spoilers beyond who they are.',
                 'Fill titles: a short descriptive title for each act (ch{i}) and scene (ch{i}-s{j}), e.g. '
                 '"Flint Castle". Leave out any you are unsure of.',
                 'Delete this _for_claude block, then run customize.py.'],
        'speakers': [{'label': k, 'speeches': v, 'first': first_seen[k]} for k, v in speakers.most_common()],
        'units': openings,
    },
}
if st.get('unit') not in ('Act',) and st.get('markers', {}).get('top', '').startswith('w:') is False:
    pass
if st.get('unit') in ('Chapter', 'Part') and st.get('section_unit') in ('Section', 'Chapter'):
    changes['unit'], changes['section_unit'] = 'Act', 'Scene'
json.dump(changes, open(outp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(f"Outline: {st.get('unit')}s → {st.get('section_unit')}s" + (f"  (will be renamed Acts → Scenes)" if 'unit' in changes else ''))
print(f"Stage directions use {br}{cb}: {n_aside} passages set apart, {n_inline} passages with stage directions inside")
print(f"{len(speakers)} speakers: " + ', '.join(f'{k} ({v})' for k, v in speakers.most_common(12)) + (' …' if len(speakers) > 12 else ''))
if not speakers:
    print('NOTE: no speaker labels found. The base reader did not see recurring names; check that speaker names stand on their own lines.')
print(f'wrote {outp}: fill in whoswho and titles (see _for_claude), then run customize.py')
