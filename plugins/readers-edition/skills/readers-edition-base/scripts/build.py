#!/usr/bin/env python3
"""Fill the reader's-edition template from structure.json (parse.py) and meta.json.

Usage: python3 build.py structure.json meta.json TEMPLATE.html OUT.html
       python3 build.py reader.json - TEMPLATE.html OUT.html      (rebuild from a saved reader)

Also writes reader.json next to OUT.html: the structure and meta together, so a
customizing skill (stage 2) can later reshape the reader without re-parsing.

meta.json fields:
  title      document title                   (required)
  subtitle   subtitle, or ""                  (optional)
  author     author name(s)                   (required)
  year       publication year, or ""          (optional)
  kind       what the document is, as a noun: book, novel, play, report, manual, ... (optional, default "book")
  key        short id for browser storage, letters/digits/hyphens, unique per document (required)
  about      2-4 sentences: what the document covers or argues, for Claude's margin notes (required)
  unit, section_unit  names for the two outline levels, e.g. "Act"/"Scene" (optional; parse.py's guess is used)
  audience   one sentence about who is reading (optional)
  feedback_url  web address of the feedback page (feedback.html); adds a Feedback link (optional)
  phrases_url   claude.ai link of the reader's own Phrase Reference page; the Notes button saves selected words there (optional)

To set or change that link on a saved reader: python3 build.py reader.json - template.html index.html --phrases-url LINK
"""
import base64, json, re, sys, html, os
from urllib.parse import urlencode, urlsplit

argv = sys.argv[1:]
PHRASES = None
if '--phrases-url' in argv:
    i_ = argv.index('--phrases-url'); PHRASES = argv[i_ + 1] if i_ + 1 < len(argv) else ''; del argv[i_:i_ + 2]
book_p, meta_p, tpl_p, out_p = argv[:4]
S = json.load(open(book_p, encoding='utf-8'))
REC = {}
if isinstance(S, dict) and S.get('format') == 'readers-edition-reader':
    # a saved reader (possibly customized): structure, meta and customizations in one file
    REC = S
    S = {**REC.get('structure', {}), 'chapters': REC['chapters']}
if isinstance(S, list): S = {'format': 'readers-edition-structure', 'version': 1, 'unit': 'Chapter', 'section_unit': 'Section', 'chapters': S}
B = S['chapters']
M = dict(REC.get('meta', {})) if meta_p == '-' else json.load(open(meta_p, encoding='utf-8'))
X = REC.get('extras', {})          # css, js, guidance from customizing skills
W = REC.get('whoswho')             # who's who: people, characters, places or terms
for k in ('title', 'author', 'key', 'about'):
    if not M.get(k): sys.exit(f'meta.json is missing "{k}"')
if PHRASES is not None: M['phrases_url'] = PHRASES
phrases_url = (M.get('phrases_url') or '').strip()
if phrases_url and not re.fullmatch(r'https://claude\.ai/(?:code/)?artifact/[A-Za-z0-9-]+', phrases_url):
    print('NOTE: phrases_url is not a claude.ai artifact link; selected words will be offered as text to copy'); phrases_url = ''
M.setdefault('subtitle', ''); M.setdefault('year', ''); M.setdefault('kind', 'book')
UNIT = (M.get('unit') or S.get('unit') or 'Chapter').strip().title()
SUNIT = (M.get('section_unit') or S.get('section_unit') or 'Section').strip().title()
plural = lambda w: w + 'es' if w.endswith(('s', 'ch', 'sh', 'x')) else w[:-1] + 'ies' if w.endswith('y') and w[-2:-1] not in 'aeiou' else w + 's'
SHORT = {'Chapter': 'Ch.', 'Volume': 'Vol.', 'Section': 'Sec.'}.get(UNIT, UNIT)
M.setdefault('audience', 'A thoughtful adult reader, possibly reading with a discussion group.')
M['key'] = re.sub(r'[^A-Za-z0-9-]', '', M['key'])[:24] or 'book'
_SUPD = str.maketrans('⁰¹²³⁴⁵⁶⁷⁸⁹', '0123456789')
# note numbers come out of extract.py as superscript characters (²⁰⁸); many fonts lack some of them, so set them as <sup>
e = lambda s: re.sub(r'[⁰¹²³⁴⁵⁶⁷⁸⁹]+(?:[,–-][⁰¹²³⁴⁵⁶⁷⁸⁹]+)*', lambda m: '<sup class="nref">' + m.group(0).translate(_SUPD) + '</sup>', html.escape(s, quote=False))
a = lambda s: html.escape(s, quote=True)

def inl(x, t):
    """Text with inline asides (e.g. [He kneels.]) set apart, and names from the who's who or the map marked."""
    m = x.get('inline_aside')
    h = e(t)
    if m and len(m) == 2:
        o, c = re.escape(m[0]), re.escape(m[1])
        h = re.sub(o + r'[^' + o + c + r']{1,300}' + c, lambda g: f'<span class="aside-in">{g.group(0)}</span>', h)
    return mark_links(mark_mentions(h))


# cross-references: phrases such as "§ 3" or "Fig. 2" link to their unit, section, passage or figure
LINKS = {}
LINK_RE = None
def mark_links(h):
    if not LINK_RE: return h
    parts = re.split(r'(<[^>]+>)', h)
    for i, part in enumerate(parts):
        if i % 2: continue
        def rep(g):
            to = LINKS[g.group(1)]
            if re.fullmatch(r'ch\d+(?:-s\d+)?', to): return f'<a class="xref" href="#{a(to)}">{g.group(1)}</a>'
            return f'<a class="xref" href="#" data-go="{a(to)}">{g.group(1)}</a>'
        parts[i] = LINK_RE.sub(rep, part)
    return ''.join(parts)


# names in the running text: the first mention of each person, place or term in a section gets a hover card
MENTION = {}      # escaped name or alias -> (key, card, kicker)
MENTION_RE = None
SEEN = set()      # keys already marked in the current section
def mark_mentions(h):
    if not MENTION_RE: return h
    parts = re.split(r'(<[^>]+>)', h)
    for i, part in enumerate(parts):
        if i % 2: continue
        def rep(g):
            key, card, kick = MENTION[g.group(1)]
            if key in SEEN: return g.group(0)
            SEEN.add(key)
            return (f'<span class="who-m" tabindex="0" data-who="{a(card)}"' + (f' data-kick="{a(kick)}"' if kick else '')
                    + (f' data-wk="{key}"' if key in WIMG else '') + f'>{g.group(1)}</span>')
        parts[i] = MENTION_RE.sub(rep, part)
    return ''.join(parts)


# who's who: every name and alias, for labels and the hover card
WHO = {}
def who_page(W):
    """The who's who as an extra unit at the front: groups as subheadings, one entry per line."""
    items = []
    if W.get('intro'): items.append({'k': 'p', 't': W['intro']})
    for gi, g in enumerate(W.get('groups', [])):
        if g.get('name'): items.append({'k': 'h3', 't': g['name']})
        for ei, en in enumerate(g.get('entries', [])):
            items.append({'k': 'who', 't': en['name'], 'desc': en.get('desc', ''), 'wk': f'w{gi}-{ei}', 'credit': en.get('credit', '')})
    return {'label': '', 'title': W.get('title', "Who's who"), 'epis': [], 'secs': [{'title': None, 'items': items}], 'whoswho': True}
PL = REC.get('places') or {}
TL = REC.get('timeline') or {}
if W:
    for gi, g in enumerate(W.get('groups', [])):
        for ei, en in enumerate(g.get('entries', [])):
            card = en['name'] + (' — ' + en['desc'] if en.get('desc') else '')
            for nm in [en['name']] + en.get('aliases', []):
                WHO.setdefault(nm.lower().strip(' .:'), card)
                if W.get('link_mentions') and len(nm) >= 3:
                    MENTION.setdefault(e(nm), (f'w{gi}-{ei}', card, g.get('kicker', W.get('kicker', ''))))
    if W.get('page', True) and not any(c.get('whoswho') for c in B):
        B.insert(0, who_page(W))
for pi_, p_ in enumerate(PL.get('items', [])):
    card = p_['name'] + (' — ' + p_['desc'] if p_.get('desc') else '')
    for nm in [p_['name']] + p_.get('aliases', []):
        if PL.get('link_mentions', True) and len(nm) >= 3: MENTION.setdefault(e(nm), (f'p{pi_}', card, PL.get('kicker', 'PLACE')))
for ph, to in {**(S.get('links') or {}), **(REC.get('links') or {})}.items():
    if ph.strip() and to: LINKS[e(ph)] = to
if LINKS:
    LINK_RE = re.compile(r'(?<![\w-])(' + '|'.join(re.escape(k) for k in sorted(LINKS, key=len, reverse=True)) + r')(?![\w])')
FIGS = REC.get('figures') or S.get('figures') or {}       # pictures or redrawn figures shown after a passage
ASSET_DIR = REC.get('asset_dir') or S.get('asset_dir')
SUMS = REC.get('summaries') or {}     # "In brief" boxes for units and sections
SUMS_LABEL = REC.get('summaries_label', 'In brief')
FIGTEXT_LABEL = REC.get('figtext_label', 'Text from a figure in the source')
def img_src(src):
    """A picture on disk (path relative to reader.json, or absolute) is embedded, so the page stays one file."""
    if re.match(r'(?:https?:|data:)', src): return src
    for cand in (os.path.join(os.path.dirname(os.path.abspath(book_p)), src), os.path.join(ASSET_DIR or '.', src), src):
        if os.path.isfile(cand):
            ext = os.path.splitext(cand)[1].lower().lstrip('.')
            mime = {'jpg': 'jpeg', 'jpeg': 'jpeg', 'png': 'png', 'gif': 'gif', 'webp': 'webp', 'svg': 'svg+xml'}.get(ext, 'jpeg')
            return f'data:image/{mime};base64,' + base64.b64encode(open(cand, 'rb').read()).decode()
    print(f'CHECK: picture not found: {src}'); return src
# pictures for who's-who entries and places ("img": a file beside reader.json or a web address; "credit" for its source and licence),
# kept once in the page and shown on the who's-who page and in hover cards
WIMG = {}
for gi, g in enumerate((W or {}).get('groups', [])):
    for ei, en in enumerate(g.get('entries', [])):
        if en.get('img'): WIMG[f'w{gi}-{ei}'] = img_src(en['img'])
for pi_, p_ in enumerate(PL.get('items', [])):
    if p_.get('img'): WIMG[f'p{pi_}'] = img_src(p_['img'])
def figure(f, fid):
    inner = ''
    if f.get('svg'): inner = f['svg'] if f['svg'].lstrip().startswith('<svg') else ''
    elif f.get('table'):
        tb = f['table']
        # a blank first cell under a filled one belongs to it (a merged cell in the source)
        span, rows_, anchor = {}, [list(r) for r in tb.get('rows', [])], None
        for ri, r in enumerate(rows_):
            if r and r[0] != '': anchor = ri
            elif r and anchor is not None and any(r[1:]): span[anchor] = span.get(anchor, 1) + 1; span[ri] = -1
        def cells(ri, r):
            out_ = []
            for ci, c in enumerate(r):
                if ci == 0 and span.get(ri) == -1: continue
                tag = 'th' if ci == 0 and tb.get('row_heads') else 'td'
                rs = f' rowspan="{span[ri]}"' if ci == 0 and span.get(ri, 1) > 1 else ''
                out_.append(f'<{tag}{rs}>{e(str(c))}</{tag}>')
            return ''.join(out_)
        inner = ('<table class="figtab">' + ('<thead><tr>' + ''.join(f'<th>{e(str(c))}</th>' for c in tb.get('head', [])) + '</tr></thead>' if tb.get('head') else '')
                 + '<tbody>' + ''.join(f'<tr>{cells(ri, r)}</tr>' for ri, r in enumerate(rows_)) + '</tbody></table>')
    elif f.get('src'): inner = f'<img src="{a(img_src(f["src"]))}" alt="{a(f.get("alt", ""))}" loading="lazy">'
    cap = ((f'<b>{e(f["label"])}</b> ' if f.get('label') else '') + e(f.get('caption', ''))).strip()
    if f.get('note'): cap += f'<span class="fignote">{e(f["note"])}</span>'
    return f'<figure class="fig" id="{a(fid)}">' + inner + (f'<figcaption>{cap}</figcaption>' if cap else '') + '</figure>'
def inbrief(key):
    return f'<div class="inbrief"><b>{e(SUMS_LABEL)}</b> {e(SUMS[key])}</div>' if SUMS.get(key) else ''
if MENTION:
    MENTION_RE = re.compile(r'(?<![\w’\'-])(' + '|'.join(re.escape(k) for k in sorted(MENTION, key=len, reverse=True)) + r')(?![\w’-])')


def para(x, pid):
    t = x['t']
    if x['k'] == 'sep': return '<div class="sep">✦ ✦ ✦</div>'
    if x['k'] == 'h3': return f'<h3>{e(t)}</h3>'
    if x['k'] == 'who':
        wk = x.get('wk') if x.get('wk') in WIMG else None
        return (f'<p class="ah whoentry" id="{pid}"' + (f' data-wk="{wk}"' if wk else '') + f'><b>{e(t)}</b>'
                + (f' <span class="whodesc">{e(x["desc"])}</span>' if x.get('desc') else '')
                + (f'<span class="whocredit">Picture: {e(x["credit"])}</span>' if wk and x.get('credit') else '') + '</p>')
    if x['k'] == 'q': return f'<blockquote class="ah" id="{pid}">{e(t)}</blockquote>'
    if x['k'] == 'lbl':
        w = WHO.get(t.lower().strip(' .:'))
        return f'<div class="lbl" data-who="{a(w)}" tabindex="0">{e(t)}</div>' if w else f'<div class="lbl">{e(t)}</div>'
    if x['k'] == 'fig': return f'<p class="ah figline" id="{pid}">{e(t)}</p>'
    if x['k'] == 'aside': return f'<p class="ah aside" id="{pid}">{inl(x, t)}</p>'
    if x['k'] == 'v': return f'<p class="ah verse" id="{pid}">{inl(x, t)}</p>'
    if x['k'] == 'pre': return f'<pre class="ah" id="{pid}">{e(t)}</pre>'
    if x['k'] == 'code': return f'<pre class="ah code" id="{pid}">{e(t)}</pre>'
    if x['k'] == 'li': return f'<p class="ah li" id="{pid}">{e(t)}</p>'
    m = re.match(r'^([A-Z][\w\'’-]*(?: [A-Za-z][\w\'’-]*){0,3}): (?=[A-Z])', t)
    if m and sum(w[0].isupper() for w in m.group(1).split()) >= len(m.group(1).split()) * 0.5 and len(t) > 200:
        return f'<p class="ah" id="{pid}"><span class="lbl">{e(m.group(1))}:</span> {e(t[m.end():])}</p>'
    return f'<p class="ah" id="{pid}">{inl(x, t)}</p>'

SMALL = {'a', 'an', 'and', 'as', 'at', 'but', 'by', 'for', 'in', 'of', 'on', 'or', 'the', 'to', 'with', 'from', 'into'}
def nice(t):
    """An ALL-CAPS heading of two or more words reads better in title case."""
    if not t or not t.isupper() or len(re.findall(r'[A-Z]{2,}', t)) < 2: return t
    out, first = [], True
    for x in re.split(r'(\s+|-)', t.lower()):
        if not x.strip() or x == '-': out.append(x); continue
        if re.fullmatch(r'[ivxlc]+\.', x): out.append(x.upper()); continue   # "II." stays a numeral
        out.append(x if x in SMALL and not first else x[:1].upper() + x[1:]); first = False
    return ''.join(out)
for c in B:
    c['title'] = nice(c['title'])
    for s_ in c['secs']:
        if s_['title']: s_['title'] = nice(s_['title'])
        for x in s_['items']:
            if x['k'] == 'h3': x['t'] = nice(x['t'])

WHERE = {}
toc, grid, body = [], [], []
n_real = 0
for c in B:
    label = c.get('label', str(c.get('num', '')))
    if c.get('whoswho'): cid = 'ch0'   # the who's who page never shifts the other ids
    else: n_real += 1; cid = f'ch{n_real}'
    pre = label or '§'
    plain = c['title'] == f'{UNIT} {label}'   # title is only "Act 2": don't repeat it
    subs, out = [], [f'<section class="chap" id="{cid}" data-num="{a(label)}" data-title="{a(c["title"])}">',
                     '<header class="chaphead">' + (f'<span class="chapnum">{e(label)}</span>' if label and not plain else '') +
                     f'<h1>{e(c["title"])}</h1><div class="reading-time"></div>']
    for ep in c['epis']:
        lines = ep['q'] if max((len(l) for l in ep['q']), default=0) < 60 else [' '.join(ep['q'])]
        out.append('<div class="epi">' + ''.join(f'<p>{e(l)}</p>' for l in lines) + f'<div class="by">— {e(ep["by"])}</div></div>')
    out.append('</header>')
    if inbrief(cid): out.append(inbrief(cid))
    k = 0
    for si, s in enumerate(c['secs']):
        sid = f'{cid}-s{si}'
        if s['title']:
            k += 1; num = f'{pre}.{k}' if label else f'§{k}'
            out.append(f'<section class="sec" id="{sid}"><h2><span class="secnum">{e(num)}</span>{e(s["title"])}</h2>' + inbrief(sid))
            subs.append(f'<li><a href="#{sid}" data-target="{sid}"><span class="num">{e(num)}</span>{e(s["title"])}</a></li>')
        else:
            out.append(f'<section class="sec" id="{sid}">')
        SEEN.clear()
        its_ = s['items']
        for pi, x in enumerate(its_):
            if x['k'] == 'fig' and (pi == 0 or its_[pi - 1]['k'] != 'fig'):
                out.append(f'<details class="figtext"><summary>{e(FIGTEXT_LABEL)}</summary>')
            out.append(para(x, f'{sid}-p{pi}'))
            if x['k'] == 'fig' and (pi + 1 == len(its_) or its_[pi + 1]['k'] != 'fig'): out.append('</details>')
            for fk in (f'{sid}-p{pi}',):
                fl = FIGS.get(fk) or []
                for fi, f in enumerate(fl if isinstance(fl, list) else [fl]):
                    out.append(figure(f, f'fig-{sid}-p{pi}' + (f'-{fi + 1}' if fi else '')))
            if MENTION_RE and x['k'] not in ('lbl', 'sep', 'code', 'who'):
                for g in MENTION_RE.finditer(x['t']):   # where each name is mentioned, for the map's "mentioned in" links
                    WHERE.setdefault(MENTION[e(g.group(1))][0], []).append((f'{sid}-p{pi}', (num + ' ' + s['title']) if s['title'] else c['title']))
        out.append('</section>')
    out.append('</section>')
    body.append('\n'.join(out))
    toc.append(f'<li data-ch="{cid}"><a href="#{cid}" data-target="{cid}"><span class="num">{e(label)}</span>{e(c["title"])}</a><ol class="subs">{"".join(subs)}</ol></li>')
    grid.append(f'<a href="#{cid}"><b>{e(UNIT.upper()) + " " + e(label) if label and not plain else "&nbsp;"}</b>{e(c["title"])}<br><small></small></a>')

# ---- timeline and map drawer ----
def _norm(t):
    t = (t or '').lower().translate(str.maketrans('\u2018\u2019\u201c\u201d\u2013\u2014', "''\"\"--"))
    return re.sub(r'\s+', ' ', t).strip()
MISSED = []
def find_pid(q):
    """The first passage containing a phrase, for timeline events given a quote instead of an id."""
    q = _norm(q)
    if not q: return None
    n_ = 0
    for c in B:
        if c.get('whoswho'): continue
        n_ += 1
        for si, s_ in enumerate(c['secs']):
            for pi, x in enumerate(s_['items']):
                if q in _norm(x['t']): return f'ch{n_}-s{si}-p{pi}'
    return None
xbtns, xtabs, xpanes = [], [], []
# the who's who in a window of its own, so it can stay open beside the text
WHO_BTN = ''
if W and any(g.get('entries') for g in W.get('groups', [])):
    WHO_BTN = W.get('button') or {'CHARACTER': 'Characters', 'PERSON': 'People', 'TERM': 'Key terms'}.get(W.get('kicker', ''), W.get('title', "Who's who"))
    rows = ['<div class="wp-top"><input type="search" id="wpFind" placeholder="Find a name or word" aria-label="Find a name or word"></div>']
    for gi, g in enumerate(W['groups']):
        ents = []
        for ei, en in enumerate(g.get('entries', [])):
            d_, _, h_ = (en.get('desc') or '').partition('In history: ')
            wk = f'w{gi}-{ei}'
            ents.append('<div class="wp-en"' + (f' data-wk="{wk}"' if wk in WIMG else '') + f'><b class="wp-n">{e(en["name"])}</b>' + (f'<p>{e(d_.strip())}</p>' if d_.strip() else '')
                        + (f'<p class="wp-h"><b>In history:</b> {e(h_.strip())}</p>' if h_.strip() else '') + '</div>')
        if ents and g.get('window', True): rows.append('<div class="wp-g">' + (f'<h4>{e(g["name"])}</h4>' if g.get('name') else '') + ''.join(ents) + '</div>')
    xbtns.append(f'  <button class="tbtn" data-xopen="people" title="{a(WHO_BTN)}: who or what is who, in a window beside the text">&#128101;<span class="hide-sm"> {e(WHO_BTN)}</span></button>')
    xpanes.append('<div class="xp-pane" data-x="people">' + ''.join(rows) + '<p class="wp-none" hidden>Nothing here matches that.</p></div>')
if TL.get('events'):
    rows = []
    for ev in TL['events']:
        ref = ev.get('ref') or find_pid(ev.get('quote'))
        if not ref: MISSED.append(f"timeline event {ev.get('label') or ev.get('date')!r} (quote not found)")
        rows.append(f'<div class="tl-ev"' + (f' data-go="{a(ref)}"' if ref else '') + f'><div class="tl-d">{e(str(ev.get("date", "")))}</div>'
                    f'<div><div class="tl-l">{e(ev.get("label", ""))}</div>' + (f'<div class="tl-x">{e(ev["desc"])}</div>' if ev.get('desc') else '') + '</div></div>')
    title = TL.get('title', 'Timeline')
    xbtns.append(f'  <button class="tbtn" data-xopen="timeline" title="{a(title)}: dates in the text">&#9203;<span class="hide-sm"> {e(title)}</span></button>')
    xpanes.append(f'<div class="xp-pane" data-x="timeline">' + (f'<p class="tl-x">{e(TL["intro"])}</p>' if TL.get('intro') else '') + ''.join(rows) + '</div>')
PLACES_JS = []
if PL.get('items'):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import maps
    assets = os.path.dirname(os.path.abspath(tpl_p))
    for i, p_ in enumerate(PL['items']):
        refs, seen_ = [], set()
        for pid, lab in (p_.get('refs') and [(r, r) for r in p_['refs']]) or WHERE.get(f'p{i}', []):
            if lab in seen_: continue
            seen_.add(lab); refs.append([pid, lab])
        if not refs: MISSED.append(f"place {p_['name']!r} (not mentioned in the text under that name or its aliases)")
        PLACES_JS.append({'name': p_['name'], 'desc': p_.get('desc', ''), 'refs': refs[:10]})
    svg = maps.svg_map(PL['items'], assets)
    title = PL.get('title', 'Map')
    lst = ''.join(f'<div data-place="{i}">{e(p_["name"])}</div>' for i, p_ in sorted(enumerate(PL['items']), key=lambda t: t[1]['name']))
    xbtns.append(f'  <button class="tbtn" data-xopen="map" title="{a(title)}: places in the text">&#9873;<span class="hide-sm"> {e(title)}</span></button>')
    xpanes.append(f'<div class="xp-pane" data-x="map">{svg}<div class="map-card"><p>Choose a place on the map or in the list to see where the text mentions it.</p></div><div class="map-list">{lst}</div>'
                  + (f'<p class="tl-x" style="margin-top:12px">{e(PL["note"])}</p>' if PL.get('note') else '') + '</div>')
# how to use the reader: a window too, so the directions take no room on the page
_u, _s, _k = e(UNIT.lower()), e(plural(SUNIT).lower()), e(M.get('kind') or 'book')
_h = [('Getting around', [f'Choose any {_u} to see its opening and a list of its {_s}; choose a section to read just that section.',
         'Use the ← and → keys, or the links at the bottom, to move to the previous or next section.',
         '<b>&#128278; Mark</b> bookmarks the line you are reading. After you go elsewhere, <b>&#8617; Return</b> brings you back to it.']),
      ('Making it comfortable', ['<b>A−</b> and <b>A+</b> change the size of the text. <b>Spacing</b> moves the lines closer together or further apart. <b>☾</b> switches to dark mode.',
         '<b>&#9711; Focus</b> (or the F key) hides everything but the text; press F or Esc to come back.']),
      ('Asking Claude', ['Select any words and choose <b>Ask Claude</b>, then type your question and press Enter. Shift+Enter starts a new line. Where the <b>Speak</b> button shows, you can say it instead: wait for the green SPEAK NOW.',
         '<b>Keep as margin note</b> saves the answer: the passage is underlined and a small icon appears in the margin.',
         f'The <b>Ask</b> button at the top asks about the {_u} you are reading. Answers you keep are listed by a button near the top of that {_u}.']),
      ('Your own notes and phrases', ['Select words and choose <b>Annotate</b> to write a note. Your notes are marked in navy with a pen, Claude’s in gold with a quill. <b>Notes</b> at the top lists them all.',
         f'Choose <b>Key phrase</b> to save the words to your phrase book. The keyword is this {_k}’s title unless you change it. <b>My phrases</b> at the top lists the ones from this {_k}; while words are selected it reads <b>+ My phrases</b> and saves them in one press.'])]
_w = [n for n, on in ((WHO_BTN, WHO_BTN), (TL.get('title') or 'Timeline', TL.get('events')), (PL.get('title') or 'Map', PL.get('items'))) if on]
_h.append(('Windows', [*(['Click a place underlined in the text to see it on the map.'] if PL.get('items') else []), (f'<b>{"</b>, <b>".join(e(n) for n in _w)}</b> and these directions each open in a window. ' if _w else '') + 'Drag a window’s title bar to move it and its bottom-right corner to resize it. × or Esc closes it. The windows you leave open come back in the same places next time, in the same browser.']))
xpanes.append('<div class="xp-pane" data-x="help"><div class="hp">' + ''.join(f'<h4>{t_}</h4>' + ''.join(f'<p>{x_}</p>' for x_ in ps_) for t_, ps_ in _h) + '</div></div>')
xpanel = ''
if xpanes:
    # the who's who, the timeline and the map each open in their own window, which the reader can move and resize
    titles = {'help': 'How to use this reader', 'people': WHO_BTN, 'timeline': (TL.get('title') or 'Timeline'), 'map': (PL.get('title') or 'Map')}
    wins = []
    for pane in xpanes:
        x = re.search(r'data-x="(\w+)"', pane).group(1)
        wins.append(f'<section class="xwin" data-x="{x}" role="dialog" aria-label="{a(titles.get(x, x))}">'
                    f'<div class="xwin-bar"><span>{e(titles.get(x, x))}</span><button class="xwin-x" type="button" aria-label="Close">×</button></div>'
                    f'<div class="xwin-body">{pane.replace(chr(34) + "xp-pane" + chr(34), chr(34) + "xp-pane on" + chr(34), 1)}</div></section>')
    xpanel = ('<div id="xPanel">' + ''.join(wins) + '</div>'
              + (f'<script type="application/json" id="placesData">{json.dumps(PLACES_JS, ensure_ascii=False).replace("<", "\\u003c")}</script>' if PLACES_JS else ''))

if WIMG: xpanel += f'<script type="application/json" id="whoImgs">{json.dumps(WIMG).replace("<", "\\u003c")}</script>'
fb = (M.get('feedback_url') or '').strip()
if fb and (urlsplit(fb).scheme not in ('http', 'https') or 'PASTE' in fb):
    print('NOTE: feedback_url is not a web address; leaving the Feedback link out'); fb = ''
if fb:
    # which reader this is: the customizers applied (or "base") and the kind of document, for the feedback sheet's Type column
    cz = REC.get('customizations', [])
    cz = list(cz) if isinstance(cz, dict) else [c.get('name', c) if isinstance(c, dict) else c for c in cz]
    fb += ('&' if '?' in fb else '?') + urlencode({'book': M['title'], 'author': M['author'],
                                                   'type': ' + '.join(['base'] + [str(c) for c in cz]) + (f' ({M["kind"]})' if M.get('kind') else '')})
fb_top = (f'  <a class="tbtn fb-link" href="{a(fb)}" target="_blank" rel="noopener" title="Tell us what you think of this reader\'s edition">'
          '&#9993;<span class="hide-sm">&nbsp;Feedback</span></a>') if fb else ''
fb_foot = (f'      <span class="fb">Comments or problems? <a class="fb-link" href="{a(fb)}" target="_blank" rel="noopener">Send feedback</a>.</span>') if fb else ''
title_text = M['title'] + (': ' + M['subtitle'] if M['subtitle'] else '')
citation = f'{M["author"]}\'s {M["kind"]} "{title_text}"' + (f' ({M["year"]})' if M['year'] else '')
# the source saved with a phrase: the document's full title, then its description
source = ' '.join((title_text + f', by {M["author"]}' + (f' ({M["year"]})' if M['year'] else '') + '. ' + M['about']).split())
meta_js = {'source': source, 'phrasesUrl': phrases_url, 'title': M['title'], 'author': M['author'], 'key': M['key'], 'about': M['about'], 'audience': M['audience'], 'citation': citation,
           'guidance': X.get('guidance', ''), 'whoKicker': (W or {}).get('kicker', ''),
           'kind': M['kind'], 'unit': UNIT, 'unitShort': SHORT, 'unitsLc': plural(UNIT).lower(), 'secUnit': SUNIT, 'secUnits': plural(SUNIT)}
search = (f'A reader\'s edition of a {M["kind"]}, set {UNIT.lower()} by {UNIT.lower()} with a contents page, {UNIT.lower()} overviews and one section per view, '
          'plus bookmarks and adjustable text. Select any passage to ask Claude about it or write your own note; answers can be kept '
          'as margin notes. Like an annotated e-book or a study edition with marginalia.')
credit = f'{e(M["author"])}, <i>{e(title_text)}</i>' + (f' ({e(str(M["year"]))})' if M['year'] else '')
fill = {
    '{{TITLE_TEXT}}': e(M['title']), '{{TITLE}}': e(M['title']), '{{AUTHOR}}': e(M['author']),
    '{{SUBTITLE_HTML}}': f'<div class="subtitle">{e(M["subtitle"])}</div>' if M['subtitle'] else '',
    '{{CREDIT}}': credit, '{{SEARCH_DESC}}': a(search),
    '{{META_JSON}}': json.dumps(meta_js, ensure_ascii=False).replace('<', '\\u003c'),
    '{{FEEDBACK_TOP}}': fb_top, '{{FEEDBACK_FOOT}}': fb_foot,
    '{{KIND_LC}}': e(M['kind']), '{{UNIT_LC}}': e(UNIT.lower()), '{{SECS_LC}}': e(plural(SUNIT).lower()), '{{UNITS}}': e(plural(UNIT)),
    '{{EXPLORE_BTNS}}': '\n'.join(xbtns), '{{EXPLORE_PANEL}}': xpanel,
    '{{EXTRA_CSS}}': X.get('css', '').replace('</', '<\\/'), '{{EXTRA_JS}}': X.get('js', '').replace('</script', '<\\/script'),
    '{{TOC}}': '\n'.join(toc), '{{GRID}}': ''.join(grid), '{{BODY}}': '\n'.join(body),
}
h = open(tpl_p, encoding='utf-8').read()
for k_, v in fill.items(): h = h.replace(k_, v)
left = re.findall(r'\{\{[A-Z_]+\}\}', h)
if left: sys.exit(f'unfilled placeholders: {left}')
open(out_p, 'w', encoding='utf-8').write(h)
words = sum(len(x['t'].split()) for c in B if not c.get('whoswho') for s in c['secs'] for x in s['items'])
# the reader's own record of its structure, for customizing skills (stage 2)
rec = {'format': 'readers-edition-reader', 'version': 2, 'stage': REC.get('stage', 'base'), 'customizations': REC.get('customizations', []),
       'meta': {**M, 'unit': UNIT, 'section_unit': SUNIT}, 'structure': {k: v for k, v in S.items() if k not in ('chapters', 'figures', 'links', 'asset_dir')},
       'ids': 'chapter i (from 1) is #ch{i}; its section j (from 0) is #ch{i}-s{j}; item k of that section is #ch{i}-s{j}-p{k}',
       'chapters': [c for c in B if not c.get('whoswho')]}
if X: rec['extras'] = X
for k_ in ('figures', 'links', 'asset_dir'):
    if S.get(k_) and not REC.get(k_): rec[k_] = S[k_]
for k_, v_ in REC.items():   # anything else a customizer stored is kept
    rec.setdefault(k_, v_)
if W: rec['whoswho'] = W
if TL: rec['timeline'] = TL
if PL: rec['places'] = PL
rj = os.path.join(os.path.dirname(os.path.abspath(out_p)), 'reader.json')
json.dump(rec, open(rj, 'w', encoding='utf-8'), ensure_ascii=False)
print(f'wrote {out_p}: {len(h):,} bytes, {n_real} {(UNIT if n_real == 1 else plural(UNIT)).lower()}, {words:,} words' + ('' if fb else ' (no Feedback link)') + ('' if phrases_url else ' (not connected to a Phrase Reference page)'))
print(f'wrote {rj} (structure for customizing skills)')
if MENTION: print(f'found {sum(len(v) for v in WHERE.values())} mentions of who\'s-who names and places in the text (the first in each section shows a card)')
for m_ in MISSED: print('CHECK: ' + m_)
