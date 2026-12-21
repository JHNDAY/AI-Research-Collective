#!/usr/bin/env python3
"""Historical customizer, part 1: scan a base reader of a historical text and draft its changes.

Usage: python3 history.py reader.json history-changes.json

Lists, for Claude to work from:
  - people: capitalised names that recur (with titles like Senator, Mr., General), how often, and where first seen
  - places: capitalised names after in/at/from/to/near/of, how often, and where first seen
  - dates: years and full dates in the text, each with its sentence and passage id
Writes history-changes.json with the styling and Ask Claude guidance for history, and EMPTY
whoswho / timeline / places for Claude to fill in before running customize.py.
"""
import json, re, sys, collections

rp, outp = sys.argv[1:3]
R = json.load(open(rp, encoding='utf-8'))
ch = R['chapters']

STOPW = set('''The A An And But Or If In On At To Of For From By With As This That These Those It He She They We I You His Her Their Our My
When While After Before Then There Here What Which Who Whom Whose Why How Yet So Not No Nor All Some Any Each Every Mr Mrs Dr St
Chapter Part Section Book Volume Act Scene Introduction Preface Epilogue Notes January February March April May June July August
September October November December Monday Tuesday Wednesday Thursday Friday Saturday Sunday God Lord Sir Yes Oh First Second Third
Many Most Much One Two Three Four Five Six Seven Eight Nine Ten Even Still Also Such Thus Again Now Only Indeed Perhaps'''.split())
TITLES = r'(?:Senator|President|General|Governor|Judge|Justice|Colonel|Captain|Mr\.|Mrs\.|Miss|Dr\.|Reverend|Rev\.|Bishop|King|Queen|Lord|Lady|Sir|Secretary|Chief Justice|Congressman|Representative|Speaker)'
NAME = re.compile(r'\b(?:' + TITLES + r'\s+)?[A-Z][a-z’\'.-]+(?:\s+(?:[A-Z]\.\s*)?(?:de |van |von |da |of )?[A-Z][a-z’\'-]+){0,3}')
PLACE = re.compile(r'\b(?:in|at|from|to|near|of|across|into|toward|through)\s+((?:the\s+)?[A-Z][a-z’\'-]+(?:[ -](?:[A-Z][a-z’\'-]+|of|upon|on))*(?:,\s+[A-Z][a-z]+)?)')
MONTHS = 'January|February|March|April|May|June|July|August|September|October|November|December'
DATE = re.compile(r'\b(?:(?:' + MONTHS + r')\s+\d{1,2},\s+)?(?:1[0-9]{3}|20[0-2][0-9])(?:-(?:\d{2}|\d{4}))?\b')

people, places, first = collections.Counter(), collections.Counter(), {}
dates = []
for i, c in enumerate(ch, 1):
    for j, s in enumerate(c['secs']):
        for k, x in enumerate(s['items']):
            if x['k'] in ('lbl', 'sep', 'code'): continue
            pid, t = f'ch{i}-s{j}-p{k}', x['t']
            for m in NAME.finditer(t):
                nm = m.group(0).strip(' .’\'')
                w = nm.split()
                if len(w) < 2 and not re.match(TITLES, nm):
                    if m.start() == 0 or t[max(0, m.start() - 2):m.start()].strip() in ('.', '!', '?', '“', '"'): continue
                if w[0] in STOPW and len(w) == 1: continue
                if w[0] in STOPW and not re.match(TITLES, nm): nm = ' '.join(w[1:]); w = w[1:]
                if not w or nm in STOPW: continue
                people[nm] += 1; first.setdefault(('n', nm), pid)
            for m in PLACE.finditer(t):
                pl = re.sub(r'^the\s+', '', m.group(1))
                if pl.split()[0] in STOPW: continue
                places[pl] += 1; first.setdefault(('p', pl), pid)
            for m in DATE.finditer(t):
                a = t.rfind('. ', 0, m.start()); a = 0 if a < 0 else a + 2; b = t.find('. ', m.end()); b = len(t) if b < 0 else b + 1
                dates.append({'date': m.group(0), 'ref': pid, 'sentence': t[a:b][:260]})

ppl = [{'name': n, 'count': c, 'first': first[('n', n)]} for n, c in people.most_common(150) if c >= 2]
plc = [{'name': n, 'count': c, 'first': first[('p', n)]} for n, c in places.most_common(120) if c >= 1][:120]
seen, dts = set(), []
for d in dates:
    key = (d['date'], d['sentence'][:60])
    if key in seen: continue
    seen.add(key); dts.append(d)

CSS = """/* history: dates and names stand out a little */
.tl-ev .tl-d{min-width:5em}"""
GUIDE = ("This is a historical text. When the reader asks about a passage, explain the people, events, laws, places and terms it "
         "mentions and what was happening at the time; say where the passage stands in the larger story, and how historians "
         "have read or disputed it since. Keep what was known then apart from what we know now, give dates, and be even-handed "
         "on questions that are still argued about. If a passage quotes someone, say who they were and the occasion when it helps.")
changes = {
    'kind': R['meta'].get('kind') or 'history',
    'css': CSS, 'guidance': GUIDE,
    'whoswho': {'title': 'People in the Text', 'kicker': 'PERSON', 'page': True, 'link_mentions': True, 'groups': []},
    'timeline': {'title': 'Timeline', 'events': []},
    'places': {'title': 'Map', 'items': []},
    '_for_claude': {
        'todo': [
            'whoswho.groups: the people who matter to the text (usually 10-60), grouped sensibly (family, allies, opponents, '
            'officials...). "name" as the text most often writes it; "aliases" for the other forms the text uses (surname alone '
            'only if unambiguous in this text); "desc" one line: who they were and their role here, with dates of life if known. '
            'A group may also be places or terms with its own "kicker" (e.g. TERM) when that helps the reader.',
            'timeline.events: the dated events the text relies on, in date order (usually 10-40). "date" as it should show '
            '(1784, Feb 27 1860), "label" a few words, "desc" one sentence, "ref" the passage id from the dates list, or instead "quote": a few exact words from the passage (for events the text '
            'mentions without a year in the same sentence).',
            'places.items: the places that matter (usually 5-30), with "lat" and "lon" (decimal degrees) of the place as it was, '
            '"aliases" for other spellings in the text, and "desc" one line on why it matters here. Leave out places you cannot '
            'locate confidently, and vague regions unless a point makes sense (use the region\'s centre and say so in "desc").',
            'Delete this _for_claude block, then run customize.py.'],
        'people': ppl, 'places': plc, 'dates': dts[:400],
    },
}
json.dump(changes, open(outp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(f"{len(ppl)} recurring names, {len(plc)} place names, {len(dts)} dated passages")
print('most mentioned: ' + ', '.join(f"{p['name']} ({p['count']})" for p in ppl[:15]))
print('places: ' + ', '.join(f"{p['name']} ({p['count']})" for p in plc[:15]))
print(f'wrote {outp}: fill in whoswho, timeline and places (see _for_claude), then run customize.py')
