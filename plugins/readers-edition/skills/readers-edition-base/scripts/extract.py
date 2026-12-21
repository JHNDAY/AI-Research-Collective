#!/usr/bin/env python3
"""Turn a PDF, EPUB, Word (.docx), HTML or text file into plain text for parse.py.

Usage: python3 extract.py INPUT OUTPUT.txt

Headings in EPUB, Word and HTML files are written as Markdown headings (#, ##, ###) so that
parse.py uses them as the outline. For PDFs, running heads and footers repeated on many pages
(journal names, author names, "Downloaded from ..." lines, page numbers) are removed.
PDF needs the pdftotext program (poppler) or the pypdf Python package.
Plain text, Markdown and reStructuredText are copied as they are.
"""
import json, sys, os, re, zipfile, shutil, subprocess, collections, html
from html.parser import HTMLParser
from xml.etree import ElementTree as ET


class Html2Text(HTMLParser):
    """Block-level HTML to text: headings become Markdown headings, paragraphs are separated by blank lines."""
    BLOCK = {'p', 'div', 'li', 'blockquote', 'tr', 'section', 'article', 'dd', 'dt', 'figcaption', 'pre'}
    SKIP = {'script', 'style', 'head', 'title', 'nav'}

    def __init__(self, base=''):
        super().__init__(convert_charrefs=True)
        self.out, self.cur, self.skip, self.head, self.pre = [], [], 0, 0, 0
        self.base, self.pics, self.infig, self.incap, self.cap = base, [], 0, 0, []

    def last_para(self):
        """The paragraph a picture follows, or None when a heading comes between (then it goes with the next one)."""
        for t in reversed(self.out):
            return None if t.startswith('#') else t
        return None

    def flush(self):
        t = ''.join(self.cur)
        if not self.pre: t = re.sub(r'[ \t\r\n]+', ' ', t).strip()
        if t:
            if self.head: t = '#' * self.head + ' ' + t
            if self.pre: t = '\n'.join('    ' + l for l in t.strip('\n').split('\n'))
            self.out.append(t)
        self.cur = []

    def handle_starttag(self, tag, attrs):
        if tag in ('img', 'image') and not self.skip:
            at = dict(attrs)
            src = at.get('src') or at.get('xlink:href') or at.get('href')
            if src and not src.startswith('data:'):
                self.flush()
                self.pics.append({'ref': os.path.normpath(os.path.join(self.base, src.split('#')[0])).replace('\\', '/'),
                                  'alt': (at.get('alt') or '').strip(), 'after': self.last_para(), 'n_out': len(self.out),
                                  'caption': '', 'title': (at.get('title') or '').strip()})
            return
        if tag == 'figure': self.flush(); self.infig += 1
        if tag == 'figcaption' and self.infig: self.flush(); self.incap = 1; self.cap = []; return
        if tag in self.SKIP: self.skip += 1
        elif re.fullmatch(r'h[1-6]', tag): self.flush(); self.head = int(tag[1])
        elif tag in self.BLOCK: self.flush(); self.pre += tag == 'pre'
        elif tag == 'br': self.cur.append('\n' if self.pre else ' ')
        elif tag == 'hr': self.flush(); self.out.append('* * *')
        if tag == 'li': self.cur.append('- ')

    def handle_endtag(self, tag):
        if tag == 'figcaption' and self.incap:
            self.incap = 0; cap = re.sub(r'\s+', ' ', ''.join(self.cap)).strip()
            if self.pics and cap and not self.pics[-1]['caption']: self.pics[-1]['caption'] = cap
            elif cap: self.out.append(cap)   # a caption with no picture (a table's, say) stays in the text
            return
        if tag == 'figure': self.flush(); self.infig = max(0, self.infig - 1)
        if tag in self.SKIP: self.skip = max(0, self.skip - 1)
        elif re.fullmatch(r'h[1-6]', tag): self.flush(); self.head = 0
        elif tag in self.BLOCK: self.flush(); self.pre -= tag == 'pre' and self.pre > 0

    def handle_data(self, d):
        if self.incap: self.cap.append(d)
        elif not self.skip: self.cur.append(d)

    def text(self):
        self.flush()
        return '\n\n'.join(self.out) + '\n'


def from_html(s, base='', pics=None):
    p = Html2Text(base); p.feed(s)
    t = p.text()
    for pic in p.pics:   # a picture at the top of a part goes with that part's first paragraph
        if pic['after'] is None:
            pic['next'] = next((x for x in p.out[pic.pop('n_out'):] if not x.startswith('#')), None)
        else: pic.pop('n_out')
        if pics is not None: pics.append(pic)
    return t


# ---- pictures in EPUB, Word and HTML files ----
PICLABEL = re.compile(r'^((?:Figure|Fig\.?|Plate|Illustration|Map|Chart|Diagram|Table)\s*[\dIVXLC]+(?:[.\-–]\d+)?[A-Za-z]?)\s*[.:|–—-]?\s*(.*)$', re.I)
def save_pictures(pics, read, figdir, rel):
    """Save the pictures a file carries (read(ref) gives the bytes) into figdir and describe them for parse.py.
    Small ones (icons, rules, decorations) and covers are left out."""
    try: from PIL import Image
    except ImportError: Image = None
    import io
    out, seen = [], {}
    for i, p in enumerate(pics):
        ref = p['ref']
        if ref in seen: continue
        try: data = read(ref)
        except Exception: continue
        ext = os.path.splitext(ref)[1].lower() or '.jpg'
        if ext in ('.emf', '.wmf', '.tif', '.tiff'): continue
        if Image and ext != '.svg':
            try:
                im = Image.open(io.BytesIO(data)); w, h = im.size
                if w < 120 or h < 80: continue
                if re.search(r'(?i)cover', ref) and i == 0: continue
                if w > 1600 or len(data) > 600_000:   # large pictures are made smaller, so the page stays light
                    im.thumbnail((1600, 1600)); buf = io.BytesIO()
                    if im.mode in ('RGBA', 'LA', 'P') and ext == '.png': im.save(buf, 'PNG', optimize=True)
                    else: im.convert('RGB').save(buf, 'JPEG', quality=85); ext = '.jpg'
                    data = buf.getvalue()
            except Exception: continue
        os.makedirs(figdir, exist_ok=True)
        name = f'pic-{len(out) + 1}{ext if ext != ".jpeg" else ".jpg"}'
        open(os.path.join(figdir, name), 'wb').write(data)
        seen[ref] = name
        cap = p.get('caption') or ''
        m = PICLABEL.match(cap)
        label, title = (m.group(1), m.group(2)) if m else ('', cap)
        f = {'kind': 'figure', 'label': label, 'title': title.strip(), 'caption': '', 'src': f'{rel}/{name}',
             'alt': p.get('alt') or p.get('title') or title or label}
        if p.get('after'): f['after'] = p['after'][:300]
        elif p.get('next'): f['next'] = p['next'][:300]
        out.append(f)
    return out


def from_epub(path, pics=None):
    z = zipfile.ZipFile(path)
    root = ET.fromstring(z.read('META-INF/container.xml'))
    opf = next(e.get('full-path') for e in root.iter() if e.tag.endswith('rootfile'))
    o = ET.fromstring(z.read(opf))
    base = os.path.dirname(opf)
    items = {e.get('id'): e.get('href') for e in o.iter() if e.tag.endswith('}item')}
    order = [items[e.get('idref')] for e in o.iter() if e.tag.endswith('}itemref') and e.get('idref') in items]
    parts = []
    for href in order:
        full = os.path.normpath(os.path.join(base, href)).replace('\\', '/')
        n0 = len(pics) if pics is not None else 0
        try: parts.append(from_html(z.read(full).decode('utf-8', 'replace'), os.path.dirname(full), pics))
        except KeyError: continue
        for pic in (pics or [])[n0:]:   # a picture on a page of its own goes after the text before it
            if not pic.get('after') and not pic.get('next'):
                prev = [b for part in parts[:-1] for b in part.split('\n\n') if b.strip() and not b.startswith('#')]
                if prev: pic['after'] = prev[-1].strip()
    return '\n\n'.join(parts)


def from_docx(path, pics=None):
    W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
    A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
    R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
    WP = '{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}'
    z = zipfile.ZipFile(path)
    doc = ET.fromstring(z.read('word/document.xml'))
    rels = {}
    try:
        for e in ET.fromstring(z.read('word/_rels/document.xml.rels')):
            rels[e.get('Id')] = os.path.normpath(os.path.join('word', e.get('Target', ''))).replace('\\', '/')
    except KeyError: pass
    out, pending = [], []   # pending: pictures waiting for their caption and for the paragraph after them
    for p in doc.iter(W + 'p'):
        style = p.find(f'{W}pPr/{W}pStyle')
        st = style.get(W + 'val', '') if style is not None else ''
        t = ''.join((r.text or '') if r.tag == W + 't' else '\t' if r.tag == W + 'tab' else '\n' if r.tag == W + 'br' else ''
                    for r in p.iter() if r.tag in (W + 't', W + 'tab', W + 'br')).strip()
        for d in p.iter(W + 'drawing'):
            b = next(d.iter(A + 'blip'), None); pr = next(d.iter(WP + 'docPr'), None)
            if b is not None and b.get(R + 'embed') in rels and pics is not None:
                prev = out[-1] if out else None
                pic = {'ref': rels[b.get(R + 'embed')], 'alt': (pr.get('descr') or pr.get('title') or '') if pr is not None else '',
                       'after': None if prev is None or prev.startswith('#') else prev, 'caption': ''}
                pics.append(pic); pending.append(pic)
        if not t: continue
        if re.fullmatch(r'(?i)caption', st) and pending:
            for pic in pending:
                if not pic['caption']: pic['caption'] = t
            continue   # the caption goes with the picture, not into the text
        m = re.match(r'(?i)heading\s*(\d)', st)
        if st.lower() == 'title': t = '# ' + t
        elif m: t = '#' * min(6, int(m.group(1)) + (1 if any(x.startswith('# ') for x in out[:3]) else 0)) + ' ' + t
        elif re.search(r'(?i)list', st): t = '- ' + t
        for pic in pending:
            if pic['after'] is None and not t.startswith('#'): pic['next'] = t
        if not t.startswith('#'): pending = []
        out.append(t)
    return '\n\n'.join(out) + '\n'



SUP = str.maketrans('0123456789+−', '⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻')

def from_pdf_rich(path):
    """A PDF with a text layer, read with its fonts (needs pdfplumber): headings from type size and weight become
    Markdown headings, paragraphs are rebuilt from line spacing and indents, superscript note numbers are kept as ¹²,
    sideways margin text and running heads are dropped, and tables found on a page are left out of the running text.
    Returns None when it finds too few headings to beat the plain reading."""
    try: import pdfplumber
    except ImportError: return None
    pdf = pdfplumber.open(path)
    pages, style = [], collections.Counter()
    for pg in pdf.pages:
        try: tbls = [t.bbox for t in pg.find_tables() if len(t.rows) >= 2 and max(len(r.cells) for r in t.rows) >= 2]
        except Exception: tbls = []
        ws = [w for w in pg.extract_words(extra_attrs=['fontname', 'size'], use_text_flow=False) if w.get('upright', True)]
        inside = lambda w, b: b[0] - 1 <= w['x0'] and w['x1'] <= b[2] + 1 and b[1] - 1 <= w['top'] and w['bottom'] <= b[3] + 1
        ws = [w for w in ws if not any(inside(w, b) for b in tbls)]
        for w in ws: style[(w['fontname'], round(w['size'], 1))] += len(w['text'])
        pages.append((pg, ws, len(tbls)))
    if not style: return ''
    body_font, body = style.most_common(1)[0][0]
    bold = lambda f: bool(re.search(r'bold|black|heavy|semibold|demi', f, re.I))
    # lines: words grouped by baseline; small raised words (note numbers) join the line they sit on
    doc_lines, n_tables = [], 0
    for pg, ws, nt in pages:
        n_tables += nt
        # normal-size words make the lines first; small raised words then join the line they sit on
        small = lambda w: w['size'] < body * 0.85
        ws.sort(key=lambda w: (small(w), round(w['bottom']), w['x0']))
        lines = []
        for w in ws:
            home = None
            if small(w):
                home = next((L for L in lines if (L['top'] - 2 <= w['bottom'] <= L['bottom'] + 1 or L['top'] <= w['top'] <= L['bottom'] - 2)
                             and L['size0'] >= body * 0.85), None) \
                    or next((L for L in reversed(lines) if L['size0'] < body * 0.85 and abs(L['bottom'] - w['bottom']) < w['size'] * 0.4), None)
            else:
                home = next((L for L in reversed(lines[-3:]) if abs(L['bottom'] - w['bottom']) < body * 0.4), None)
            if home: home['w'].append(w); home['top'] = min(home['top'], w['top']); home['bottom'] = max(home['bottom'], w['bottom'])
            else: lines.append({'top': w['top'], 'bottom': w['bottom'], 'w': [w], 'page': pg.page_number, 'size0': w['size']})
        lines.sort(key=lambda L: L['top'])
        for L in lines:
            L['w'].sort(key=lambda w: w['x0'])
            main = [w for w in L['w'] if w['size'] >= body * 0.85] or L['w']
            sz = collections.Counter()
            for w in main: sz[(w['fontname'], round(w['size'], 1))] += len(w['text'])
            L['font'], L['size'] = sz.most_common(1)[0][0]
            L['x0'] = min(w['x0'] for w in L['w']); L['x1'] = max(w['x1'] for w in L['w'])
            txt = ''
            for w in L['w']:
                t = w['text']
                if w['size'] < body * 0.85 and w['bottom'] < L['bottom'] - body * 0.2 and re.fullmatch(r'[\d,–\-]+', t):
                    txt += t.translate(SUP); continue   # a note number: no space before it
                if w['size'] < body * 0.85 and w['top'] > L['top'] + body * 0.3 and len(t) <= 4 and L['size0'] >= body * 0.85:
                    txt += t; continue   # a subscript, as in T_H17: joined on
                if w['size'] < body * 0.85 and w['bottom'] < L['bottom'] - body * 0.2 and re.fullmatch(r'\d?[+−-]', t) and txt[-1:].isalpha():
                    txt += t.replace('-', '−').translate(SUP); continue   # an ion's charge, as in Na⁺ or Ca²⁺
                txt += (' ' if txt and not re.fullmatch(r'[.,;:)\]]+', t) else '') + t
            L['t'] = txt
        doc_lines.append(lines)
    # running heads and feet: the same text (numbers aside) at the top or bottom of many pages
    norm = lambda t: re.sub(r'\d+', '#', t.strip().lower())
    edge = collections.Counter()
    for lines in doc_lines:
        for L in lines[:3] + lines[-3:]: edge[norm(L['t'])] += 1
    need = max(3, int(len(doc_lines) * 0.3))
    heads = {k for k, v in edge.items() if v >= need}
    # heading styles: bigger than the body, or bold when the body is not, on a line of its own
    def is_head(L):
        t = L['t'].strip()
        if not t or len(t.split()) > 14 or re.match(r'(?i)(fig(ure|\.)|table|box)\s*\d', t) or t[-1] in ',;': return False
        if L['size'] >= body * 1.12: return True
        return bold(L['font']) and not bold(body_font) and all(bold(w['fontname']) for w in L['w'] if w['size'] >= body * 0.85)
    hl = [L for lines in doc_lines for L in lines if is_head(L) and norm(L['t']) not in heads]
    if len(hl) < 3: return None
    key = lambda L: (L['size'], bold(L['font']))
    uses = collections.Counter(key(L) for L in hl)
    # styles used for several headings rank as levels 2, 3, 4; the title is the one heading that matches the PDF's
    # title (or else the biggest type on the first pages) and is level 1; other one-off big type is not a heading
    level = {st: min(i + 2, 4) for i, st in enumerate(sorted((st for st, n in uses.items() if n >= 2), reverse=True))}
    meta_t = (pdf.metadata or {}).get('Title', '') or ''
    first = [L for L in hl if L['page'] <= 2 and uses[key(L)] == 1]
    title = next((L for L in first if meta_t and L['t'].strip().lower() == meta_t.strip().lower()), None) \
        or max(first, key=lambda L: L['size'], default=None)
    hl_ids = {id(L) for L in hl if key(L) in level} | ({id(title)} if title else set())
    is_head = lambda L: id(L) in hl_ids
    lev = lambda L: 1 if L is title else level[key(L)]
    out, prev, dropped = [], None, collections.Counter()
    for lines in doc_lines:
        gaps = [b['top'] - a['bottom'] for a, b in zip(lines, lines[1:]) if 0 < b['top'] - a['bottom'] < body * 3]
        gap = sorted(gaps)[len(gaps) // 2] if gaps else body * 0.3
        xs = collections.Counter(round(L['x0']) for L in lines if L['x1'] - L['x0'] > 200)
        left = xs.most_common(1)[0][0] if xs else min((L['x0'] for L in lines), default=0)
        rs = collections.Counter(round(L['x1'] / 6) * 6 for L in lines if L['x1'] - L['x0'] > 200)
        right = max((x for x, n in rs.items() if n >= 3), default=max((L['x1'] for L in lines), default=0))
        for i, L in enumerate(lines):
            if norm(L['t']) in heads or re.fullmatch(r'[-–— ]*\d{1,4}[-–— ]*', L['t']):
                dropped[L['t'][:60]] += 1; continue
            if is_head(L):
                if i and is_head(lines[i - 1]) and lev(lines[i - 1]) == lev(L) and out and out[-1] == '' and out[-2].startswith('#'):
                    out[-2] += ' ' + L['t']; continue   # a heading that wraps onto a second line
                out.append(''); out.append('#' * lev(L) + ' ' + L['t']); out.append(''); prev = None; continue
            brk = prev is None or (i and L['top'] - lines[i - 1]['bottom'] > gap + body * 0.5) \
                or (L['x0'] > prev['x0'] + body * 0.9 and L['x0'] < prev['x0'] + body * 4) \
                or (prev['x1'] < right - body * 4 and re.search(r'[.!?:”"]$', prev['t']) and prev['page'] == L['page'])
            if brk and out and out[-1] != '': out.append('')
            out.append(L['t']); prev = L
    txt = '\n'.join(out)
    # "Box 2 –" over its heading: one heading, at the level of a main section
    txt = re.sub(r'(?m)^Box\s+(\d+)\s*[.:–—-]?\s*\n+#{2,4} (.+)$', r'## Box \1: \2', txt)
    out = txt.split('\n')
    if heads: print('removed running heads and feet: ' + '; '.join(f'"{k}"' for k in list(dropped)[:6]))
    return '\n'.join(out)


LABEL = re.compile(r'^(Figure|Fig\.?|Table|Plate|Chart|Scheme|Exhibit)\s*(\d+[A-Za-z]?)\s*[.:|–—-]?\s*(.*)$')

def pdf_figures(path, figdir, rel):
    """Figures and tables of a PDF with a text layer (needs pdfplumber): each picture is saved as an image, each
    ruled table is read into rows (a sideways table becomes a picture), and its caption ("Figure 2. ...",
    "Table 1 - ...") is taken with it. Returns (items, caption lines to drop from the running text)."""
    try: import pdfplumber
    except ImportError: return [], set()
    pdf = pdfplumber.open(path)
    items, drop = [], set()
    body = collections.Counter(round(c['size'], 1) for pg in pdf.pages[:8] for c in pg.chars).most_common(1)
    body = body[0][0] if body else 10
    os.makedirs(figdir, exist_ok=True)
    norm_l = lambda t: re.sub(r'[^a-z]', '', t.lower())
    seen = collections.Counter()
    for pg in pdf.pages:
        ls = (pg.extract_text() or '').split('\n')
        seen.update({norm_l(l) for l in ls if norm_l(l) and len(l) < 120})
    heads = {k for k, v in seen.items() if v >= max(3, len(pdf.pages) * 0.3)}
    def cell_text(pg, bbox):
        """A table cell's words, with note numbers set as superscripts (¹²) instead of run into the word."""
        if not bbox: return ''
        cs = [c for c in pg.crop(bbox).chars if c.get('upright', True)]
        if not cs: return ''
        out, prev = '', None
        ref = collections.Counter(round(c['size'], 1) for c in cs).most_common(1)[0][0]   # the cell's own text size (tables often use small type)
        groups = []   # lines: a big character more than half a line below the last one starts a new line
        for c in sorted(cs, key=lambda c: (c['bottom'], c['x0'])):
            big = c['size'] >= ref * 0.85
            if groups and (not big or c['bottom'] - groups[-1][0] < c['size'] * 0.5): groups[-1][1].append(c)
            else: groups.append([c['bottom'], [c]])
            if big: groups[-1][0] = c['bottom']
        parts = []
        for _, g in groups:
            ln = sorted(g, key=lambda c: c['x0'])
            base = max((c['bottom'] for c in ln if c['size'] >= ref * 0.85), default=None)
            t, px = '', None
            for c in ln:
                ch = c['text']
                if base and c['size'] < ref * 0.85 and c['bottom'] < base - 1 and re.match(r'[\d,–-]', ch): ch = ch.translate(SUP); gap = False
                else: gap = px is not None and c['x0'] - px > c['size'] * 0.12
                t += (' ' if gap else '') + ch; px = c['x1']
            parts.append(t.strip())
        return re.sub(r'\s+', ' ', ' '.join(parts)).strip()
    def rows_of(pg, t):
        return [[cell_text(pg, c) for c in r.cells] for r in t.rows]
    def save(pg, bbox, name, rotate=0):
        x0, top, x1, bottom = bbox
        pad = 4
        box = (max(0, x0 - pad), max(0, top - pad), min(pg.width, x1 + pad), min(pg.height, bottom + pad))
        try:
            im = pg.crop(box).to_image(resolution=150).original
            if rotate: im = im.rotate(rotate, expand=True)
            path_ = os.path.join(figdir, name); im.save(path_)
            if os.path.getsize(path_) > 300_000:   # a big picture (a photo, a shaded drawing) is smaller as JPEG
                os.remove(path_); name = name[:-4] + '.jpg'; im.convert('RGB').save(os.path.join(figdir, name), quality=88)
            return f'{rel}/{name}'
        except Exception as ex:
            print(f'could not save {name}: {ex}'); return None
    for pg in pdf.pages:
        lines = []
        for TL in pg.extract_text_lines(return_chars=True, strip=True):
            cs = [c for c in TL['chars'] if c.get('upright', True)]
            if not cs: continue
            base = max(c['bottom'] for c in cs if c['size'] >= body * 0.85) if any(c['size'] >= body * 0.85 for c in cs) else None
            # note numbers (small figures raised above the line) are left out here
            keep = [c for c in cs if not (base and c['size'] < body * 0.85 and c['bottom'] < base - 1.5 and re.match(r'[\d,–-]', c['text']))]
            keep.sort(key=lambda c: c['x0'])
            t, bt, px = '', '', None
            for c in keep:
                gap = px is not None and c['x0'] - px > c['size'] * 0.12
                t += (' ' if gap else '') + c['text']
                bt += (' ' if gap else '') + (c['text'] if re.search('bold', c['fontname'], re.I) else ' ')
                px = c['x1']
            t = re.sub(r'\s+([.,;:)\]])', r'\1', re.sub(r'\s+', ' ', t)).strip()
            if not t: continue
            boldtxt = bt
            lines.append({'t': t, 'top': min(c['top'] for c in cs), 'bottom': max(c['bottom'] for c in cs), 'bold': boldtxt.split()})
        lines = [L for L in lines if norm_l(L['t']) not in heads]
        caps = [i for i, L in enumerate(lines) if LABEL.match(L['t']) and len(L['t']) < 200]
        imgs = [(i['x0'], i['top'], i['x1'], i['bottom']) for i in pg.images if (i['x1'] - i['x0']) > 60 and (i['bottom'] - i['top']) > 40]
        sideways = sum(1 for c in pg.chars if not c.get('upright', True)) > 400
        try: tbls = [t for t in pg.find_tables() if len(t.rows) >= 2]
        except Exception: tbls = []
        if sideways and not caps:   # a page turned sideways: find its label in the rotated text
            try: rot = subprocess.run(['pdftotext', '-layout', '-f', str(pg.page_number), '-l', str(pg.page_number), '-enc', 'UTF-8', path, '-'],
                                      capture_output=True).stdout.decode('utf-8', 'replace').split('\n')
            except Exception: rot = []
            rot = [l.strip() for l in rot if l.strip() and norm_l(l) not in heads and not any(h.startswith(norm_l(l)) for h in heads)
                   and l.strip().lower() not in ('author manuscript',)]
            k = next((i for i, l in enumerate(rot) if LABEL.match(l)), None)
            if k is not None:
                m = LABEL.match(rot[k]); kind = 'table' if m.group(1).lower().startswith('tab') else 'figure'
                label = ('Fig.' if kind == 'figure' else m.group(1).title()) + ' ' + m.group(2)
                title = m.group(3).strip(' -–—') or next((l for l in rot[k + 1:k + 6] if len(l.split()) >= 3 and not re.match(r'(?i)page \d', l)), '')
                name = re.sub(r'\W+', '-', label.lower()).strip('-')
                items.append({'label': label, 'kind': kind, 'page': pg.page_number, 'title': title, 'caption': '',
                              'src': save(pg, (0, 0, pg.width, pg.height), name + '.png', rotate=90)})
                drop.update({rot[k], title})
            continue
        if not caps and tbls and items and items[-1]['kind'] == 'table' and items[-1].get('table') and items[-1]['page'] == pg.page_number - 1:
            items[-1]['table']['rows'] += rows_of(pg, tbls[0])[1:]   # a table continued on this page
            items[-1]['page'] = pg.page_number
            notes = [L['t'] for L in lines if tbls[0].bbox[3] < L['top'] < tbls[0].bbox[3] + 200 and not LABEL.match(L['t'])]
            if notes: items[-1]['note'] = ((items[-1].get('note') or '') + ' ' + ' '.join(notes)).strip(); drop.update(notes)
            for L in lines:
                if tbls[0].bbox[1] - 2 <= L['top'] <= tbls[0].bbox[3] + 2: drop.add(L['t'])
            continue
        for ci in caps:
            m = LABEL.match(lines[ci]['t']); kind = 'table' if m.group(1).lower().startswith('tab') else 'figure'
            label = ('Fig.' if m.group(1).lower().startswith('fig') else m.group(1).title()) + ' ' + m.group(2)
            # the caption: the label line and the lines right after it, up to a gap
            j, cap = ci + 1, [m.group(3).strip()]
            while j < len(lines) and lines[j]['top'] - lines[j - 1]['bottom'] < body * 0.9 and not LABEL.match(lines[j]['t']) \
                    and not any(t.bbox[1] - 2 <= lines[j]['top'] <= t.bbox[3] for t in tbls):
                cap.append(lines[j]['t']); j += 1
            if kind == 'table' and not cap[0] and j < len(lines):   # "Table 1 -" with its title on the next line
                pass
            for L in lines[ci:j]: drop.add(L['t'])
            text = ' '.join(x for x in cap if x).strip()
            bold_t = ' '.join(lines[ci]['bold'][1:]).strip(' .:|–—-')   # the bold words after the label are the title
            if kind == 'figure' and bold_t and text.startswith(bold_t.split()[0]):
                title, rest = bold_t, text[len(bold_t):].lstrip(' .')
                if not text.startswith(bold_t): title, _, rest = text.partition('. ')
            else:
                title, _, rest = text.partition('. ') if kind == 'figure' else (text, '', '')
            m2 = re.search(r'\s((?:Reproduced|Adapted|Modified|Redrawn|Data) (?:from|with).*)$', title)
            if m2: title, rest = title[:m2.start()], (m2.group(1) + ' ' + rest).strip()
            it = {'label': label, 'kind': kind, 'page': pg.page_number, 'title': title.strip(), 'caption': rest.strip()}
            name = re.sub(r'\W+', '-', label.lower()).strip('-')
            if kind == 'figure':
                near = sorted(imgs, key=lambda b: abs(b[3] - lines[ci]['top']))
                if near: it['src'] = save(pg, near[0], name + '.png')
                else:   # a drawn (vector) figure: the area above its caption
                    top = max((L['bottom'] for L in lines[:ci] if L['bottom'] < lines[ci]['top'] - 100), default=pg.height * 0.06)
                    it['src'] = save(pg, (pg.width * 0.08, top, pg.width * 0.92, lines[ci]['top'] - 2), name + '.png')
            else:
                if sideways:
                    it['src'] = save(pg, (0, 0, pg.width, pg.height), name + '.png', rotate=90)
                elif tbls:
                    t = min(tbls, key=lambda t: abs(t.bbox[1] - lines[ci]['bottom']))
                    data = rows_of(pg, t)
                    it['table'] = {'head': data[0], 'rows': data[1:]}
                    for L in lines:
                        if t.bbox[1] - 2 <= L['top'] <= t.bbox[3] + 2: drop.add(L['t'])
                    # notes right under the table
                    notes = [L['t'] for L in lines if t.bbox[3] < L['top'] < t.bbox[3] + 160 and not LABEL.match(L['t'])]
                    if notes: it['note'] = ' '.join(notes)
                    for n_ in notes: drop.add(n_)
                    # the table's own title line just above it
                    above = [L for L in lines[j:] if lines[ci]['bottom'] < L['top'] < t.bbox[1]]
                    if above and not it['title']: it['title'] = ' '.join(L['t'] for L in above)
                    for L in above: drop.add(L['t'])
                else: it['src'] = None
            if it.get('src') or it.get('table'): items.append(it)
    return items, drop


def from_pdf(path, plain_first=None):
    """Reads with fonts (from_pdf_rich) when that finds headings the plain text can't show; a PDF whose plain text
    already has numbered or labelled headings (1. Introduction, Chapter IV) is read as plain text."""
    plain = from_pdf_plain(path, quiet=True)
    nums, words = set(), 0
    for l in plain.split('\n'):
        m = re.match(r'\s*(\d{1,2}|[IVX]{1,4})\.?\s+([A-Z][^\d]{2,55})$', l.strip())
        if m and len(m.group(2).split()) <= 9: nums.add(m.group(1))
        if re.match(r'\s*(?:Chapter|CHAPTER|Part|PART|Book|BOOK|Act|ACT)\s+\w+', l): words += 1
    marked = {'1', '2', '3'} <= nums or {'I', 'II', 'III'} <= nums or words >= 3
    if not marked:
        rich = from_pdf_rich(path)
        if rich is not None and len(rich.split()) >= 0.8 * len(plain.split()): return rich
    return from_pdf_plain(path)


def from_pdf_plain(path, quiet=False):
    if shutil.which('pdftotext'):
        # layout mode keeps side-by-side text (Q: ... A: ..., tables) on one line; spacing is then tidied
        raw = subprocess.run(['pdftotext', '-layout', '-enc', 'UTF-8', path, '-'], capture_output=True, check=True).stdout.decode('utf-8', 'replace')
        pages = ['\n'.join(re.sub(r'\s{2,}', ' ', l.strip()) for l in p.split('\n')) for p in raw.split('\f')]
    else:
        try: import pypdf
        except ImportError: sys.exit('PDF needs pdftotext (poppler-utils) or the pypdf package: pip install pypdf')
        pages = [pg.extract_text() or '' for pg in pypdf.PdfReader(path).pages]
    pages = [p for p in pages if p.strip()]
    norm = lambda l: re.sub(r'\d+', '#', l.strip().lower())
    cnt = collections.Counter()
    for p in pages:
        cnt.update({norm(l) for l in p.split('\n') if l.strip() and len(l.strip()) < 140})
    need = max(3, int(len(pages) * 0.3))
    heads = {k for k, v in cnt.items() if v >= need and len(re.sub(r'[^a-z#]', '', k)) > 0}
    # a page number on its own line is a running foot too
    out, dropped = [], collections.Counter()
    for p in pages:
        for l in p.split('\n'):
            k = norm(l)
            if k in heads or re.fullmatch(r'\s*[-–—]?\s*\d{1,4}\s*[-–—]?\s*', l):
                if l.strip(): dropped[l.strip()[:60]] += 1
                continue
            out.append(l)
    if heads and not quiet: print('removed running heads and feet: ' + '; '.join(f'"{k}"' for k in list(dict.fromkeys(dropped))[:6]))
    return '\n'.join(out)


def main():
    src, dst = sys.argv[1:3]
    ext = os.path.splitext(src)[1].lower()
    figs = []
    if ext == '.pdf':
        text = from_pdf(src)
        base = os.path.splitext(os.path.basename(dst))[0]
        figs, drop = pdf_figures(src, os.path.join(os.path.dirname(os.path.abspath(dst)), 'figs'), 'figs')
        if figs:
            norm = lambda l: re.sub(r'[^a-z]', '', l.lower())
            dn = {norm(d) for d in drop if len(norm(d)) >= 6}
            exact = {d.strip() for d in drop}
            text = '\n'.join(l for l in text.split('\n') if not (len(norm(l)) >= 6 and norm(l) in dn) and l.strip() not in exact)
            json.dump(figs, open(os.path.splitext(dst)[0] + '.figures.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            print(f'found {sum(f["kind"] == "figure" for f in figs)} figures and {sum(f["kind"] == "table" for f in figs)} tables; '
                  f'saved in figs/ and listed in {base}.figures.json (parse.py places each after its first mention)')
    elif ext in ('.epub', '.docx', '.html', '.htm', '.xhtml'):
        pics = []
        if ext == '.epub': text = from_epub(src, pics); zf = zipfile.ZipFile(src); read = zf.read
        elif ext == '.docx': text = from_docx(src, pics); zf = zipfile.ZipFile(src); read = zf.read
        else:
            text = from_html(open(src, encoding='utf-8', errors='replace').read(), os.path.dirname(os.path.abspath(src)), pics)
            read = lambda ref: open(ref, 'rb').read() if os.path.isfile(ref) else (_ for _ in ()).throw(FileNotFoundError(ref))
        figs = save_pictures(pics, read, os.path.join(os.path.dirname(os.path.abspath(dst)), 'figs'), 'figs')
        if figs:
            json.dump(figs, open(os.path.splitext(dst)[0] + '.figures.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            print(f'kept {len(figs)} pictures from the file; saved in figs/ and listed in '
                  f'{os.path.splitext(os.path.basename(dst))[0]}.figures.json (parse.py places each where it stood)')
    elif ext in ('.doc', '.mobi', '.azw', '.azw3', '.pages', '.odt', '.rtf'):
        sys.exit(f'{ext} files are not supported directly: save as .docx, .epub or .pdf (or plain text) first')
    else: text = open(src, encoding='utf-8', errors='replace').read()
    if ext == '.pdf' and len(text.split()) < 50:
        sys.exit('this PDF has no text layer (it is a scan of page pictures). Ask the user for a text version, EPUB or '
                 'OCR\'d text; or OCR it here if tesseract is available (slow: about a minute a page). Its figures can '
                 'still be cropped from the page pictures for a customizer.')
    open(dst, 'w', encoding='utf-8').write(text)
    print(f'wrote {dst}: {len(text.split()):,} words')


if __name__ == '__main__':
    main()
