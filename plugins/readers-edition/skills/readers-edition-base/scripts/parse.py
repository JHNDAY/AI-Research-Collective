#!/usr/bin/env python3
"""Turn a plain-text document into a structured outline (structure.json) for build.py.

Works for any kind of document: novels, plays, histories, reports, manuals.
It finds the document's own outline and maps it onto two levels on the page:
  top units  (Volume, Part, Book, Act, Chapter, "# heading", "1 Heading", ...)
  sections   (Chapter, Scene, Letter, Section, "## heading", "1.1 Heading", ...)
Deeper headings become subheadings inside a section.

Usage:
  python3 parse.py DOC.txt structure.json [--chapter-regex REGEX] [--section-regex REGEX]
                   [--keep-front] [--drop-line REGEX ...] [--no-dedupe]

Prints an outline and NOTE lines so the result can be checked before building.
Recognises:
  * hard-wrapped text and unwrapped text (one paragraph per line)
  * word markers: Volume/Book/Part/Act and Chapter/Scene/Letter/Section/Article/
    Canto/Stave/Lecture/Lesson/Essay + a number (1, IV, Seven), with or without a title
  * Markdown headings (#, ##, ###) and reStructuredText underlined headings
  * numbered headings ("3 Results", "3.2 Method") when they run in sequence
  * named parts (Introduction, Prologue, Epilogue, Conclusion, Appendix, ...)
  * section headings (short title-case lines) when nothing better is found
  * epigraphs, block quotes, scene breaks, page numbers, repeated OCR passages
  * line-based text (verse, speeches, addresses) whose line breaks are kept
  * recurring name labels (speaker names, interviewers) shown as labels
  * bulleted and numbered list items, and indented code blocks
"""
import os, re, sys, json, argparse, collections

TERM = re.compile(r'[.!?"”’)\]:;][⁰¹²³⁴⁵⁶⁷⁸⁹,–-]*$')
END = re.compile(r'[.!?"”’)][⁰¹²³⁴⁵⁶⁷⁸⁹,–-]*$')
WORDNUM = {w: i + 1 for i, w in enumerate(
    'one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen '
    'seventeen eighteen nineteen twenty twenty-one twenty-two twenty-three twenty-four twenty-five '
    'twenty-six twenty-seven twenty-eight twenty-nine thirty'.split())}
ROMAN = re.compile(r'^(?=[IVXLC]+$)C{0,3}(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$')
NAMED = ['introduction', 'prologue', 'preface', 'foreword', 'epilogue', 'conclusion', 'afterword',
         'acknowledgments', 'acknowledgements', 'notes', 'coda', 'postscript', 'appendix']
STOP = re.compile(r'^(index|bibliography|about the author)$', re.I)
SCENE = re.compile(r'^[-*#~•·\s]{1,9}$')
NUMTOK = r'(\d+|[IVXLC]+|' + '|'.join(sorted(WORDNUM, key=len, reverse=True)) + r')'
DEFAULT_CH = (r'^(?:CHAPTER|Chapter|Ch\.)\s+(?i:' + NUMTOK + r')\b\s*[:.\-—–]?\s*(.*)$')


def roman(s):
    v = {'I': 1, 'V': 5, 'X': 10, 'L': 50, 'C': 100}; t = 0
    for a, b in zip(s, s[1:] + ' '):
        t += -v[a] if b in v and v[b] > v[a] else v[a]
    return t


def numval(tok):
    t = tok.lower()
    if t.isdigit(): return int(t)
    if t in WORDNUM: return WORDNUM[t]
    if ROMAN.match(tok.upper()): return roman(tok.upper())
    return None


def load(path, drop_res, dedupe=True):
    raw = open(path, encoding='utf-8', errors='replace').read().replace('﻿', '')
    L = [l.rstrip('\r\n').rstrip() for l in raw.replace('\r\n', '\n').replace('\r', '\n').split('\n')]
    notes = []
    # page numbers and lines the user asked to drop
    keep = []
    pages = 0
    for l in L:
        s = l.strip()
        if re.fullmatch(r'\d{1,4}', s) or re.fullmatch(r'(page|p\.)\s*\d+', s, re.I): pages += 1; continue
        if any(r.search(s) for r in drop_res): continue
        keep.append(l)
    if pages: notes.append(f'removed {pages} page-number lines')
    L = keep
    if not dedupe: return L, notes
    seen = {}
    for i, l in enumerate(L):
        if len(l) >= 50 and l not in seen: seen[l] = i
    drop, i = set(), 0
    while i < len(L):
        l = L[i]
        if len(l) >= 50 and seen.get(l, i) < i:
            k = seen[l]; j = i
            while j < len(L) and k + (j - i) < i and L[j] == L[k + (j - i)]: j += 1
            if j - i >= 5:
                drop.update(range(i, j)); notes.append(f'removed a repeated passage of {j - i} lines starting "{l.strip()[:60]}…"')
                i = j; continue
        i += 1
    return [l for k, l in enumerate(L) if k not in drop], notes


def chapter_marker(L, i, ch_re):
    s = L[i].strip()
    if not s or len(s) > 100: return None
    m = ch_re.match(s)
    prev_ok = i == 0 or not L[i - 1].strip() or END.search(L[i - 1].strip())
    if m and prev_ok:
        groups = [g for g in m.groups()]
        num = numval(groups[0]) if groups and groups[0] else None
        title = (groups[1] if len(groups) > 1 else '') or ''
        if title and not (title[0].isupper() or title[0] in '"“\'‘' or title[0].isdigit()): return None
        return {'label': str(num) if num else (groups[0] if groups else ''), 'title': title.strip(' :.-—–'), 'named': False}
    low = s.lower().strip(' :.')
    if low in NAMED and (i == 0 or not L[i - 1].strip() or END.search(L[i - 1].strip())):
        return {'label': '', 'title': s.strip(' :.').title() if s.isupper() else s.strip(' :.'), 'named': True}
    return None


def is_heading(L, i):
    s = L[i].strip()
    if DIALOG.match(s): return False
    if not s or len(re.findall(r'[A-Za-z]{2,}', s)) < 2 or len(s) > 75 or TERM.search(s) or s.startswith(('-', '—', '–')) or s.endswith(','): return False
    if i + 1 >= len(L) or not L[i + 1].strip(): return False
    w = s.split()
    if len(w) > 10: return False
    if len(re.findall(r'\b[A-Za-z]{3,}\b', s)) < 2 and not re.fullmatch(r'[A-Z][a-z]{3,}', s.strip(' .:?')): return False   # OCR scraps such as CH2OH
    caps = sum(1 for x in w if not x[0].isalpha() or x[0].isupper())
    nxt = L[i + 1].strip()
    if i > 0 and L[i - 1].strip():
        if not END.search(L[i - 1].strip()): return False
        if not (nxt[0].isupper() or nxt[0] in '"“'): return False
        return caps / len(w) >= 0.6
    return caps / len(w) >= 0.5


def is_sub(t):
    w = t.split()
    if len(w) > 11 or len(t) > 80: return False
    if not (t.endswith('?') or t[-1] in '"”' or not TERM.search(t)): return False
    big = [x.strip('"“”') for x in w if len(x.strip('"“”')) >= 4]
    if not big: return False
    if len(re.findall(r'\b[A-Za-z]{3,}\b', t)) < 2 and not re.fullmatch(r'[A-Z][a-z]{3,}', t.strip(' .:?')): return False   # OCR scraps such as GLOBULAR or CH2OH
    return sum(1 for x in big if x[0].isupper()) / len(big) >= 0.75


def join(lines):
    out = ''
    for l in lines:
        l = l.strip()
        if not out: out = l
        elif re.search(r'[A-Za-z]-$', out): out += l
        else: out += ' ' + l
    return out


DIALOG = re.compile(r'^(?:[A-Z][A-Za-z.]{0,14}(?: [A-Z][A-Za-z.]{0,14}){0,2}):\s+\S')


def split_paras(block, unwrapped):
    if unwrapped: return [[l] for l in block]
    paras, cur, n = [], [], len(block)
    dialog = sum(1 for l in block if DIALOG.match(l.strip())) >= 2   # Q: ... A: ... each line its own paragraph
    for k, l in enumerate(block):
        if dialog and cur and DIALOG.match(l.strip()):
            paras.append(cur); cur = []
        cur.append(l)
        if k + 1 < n:
            win = [len(x) for x in block[max(0, k - 12):k + 13]]
            width = max(win)
            nxt = block[k + 1].strip().split()
            nw = len(nxt[0]) if nxt else 0
            if len(l) + 1 + nw < width - 3 and re.search(r'[.!?:"”’)]$', l.strip()):
                paras.append(cur); cur = []
    if cur: paras.append(cur)
    return paras



TIER1 = ['volume', 'book', 'part', 'act']
TIER2 = ['chapter', 'scene', 'letter', 'section', 'article', 'canto', 'stave', 'lecture', 'lesson', 'essay']
WORD_RE = re.compile(r'^(?P<w>' + '|'.join(TIER1 + TIER2) + r')\s+' + NUMTOK.replace('(', '(?P<n>', 1).replace(r'(\d+', r'(?i:\d+', 1)
                     + r'\b\s*[:.\-—–]?\s*(?P<t>.*)$', re.I)
N1 = re.compile(r'^(\d{1,2}|[IVXLC]{1,7})\.?\s+([A-Z“"\'‘][^\n]{1,80})$')
NBARE = re.compile(r'^(\d{1,2}|[IVXLC]{1,7})\.?$')
N2 = re.compile(r'^(\d{1,2}\.\d{1,2})\.?\s+([A-Z“"\'‘][^\n]{1,80})$')
MD = re.compile(r'^(#{1,6})\s+(.+?)\s*#*\s*$')
ADORN = re.compile(r'^([=\-~^"\'`#*+_.:])\1{2,}$')
CODE = re.compile(r'[{};=<>]|^\s*(def|class|import|from|return|if|for|while|var|let|const|function|SELECT|CREATE|INSERT|\$|>>>)\b')
BULLET = re.compile(r'^\s*(?:[*\-•–]|\d{1,3}[.)])\s+\S')


ROLE = re.compile(r':[a-z]+(?::[a-z]+)?:`~?([^`<]*?)\s*(?:<[^>]*>)?`')
TIDY = False
def tidy_inline(t):
    """Roles and literals that were split over two lines."""
    t = re.sub(r':[a-z]+(?::[a-z]+)?:`~?([^`<]*?)\s*(?:<[^>]*>)?`', lambda m: m.group(1).rsplit('.', 1)[-1] if '~' in m.group(0) else m.group(1), t)
    return re.sub(r'``([^`]+)``', r'\1', t)


def tidy_markup(L):
    """Light clean-up of reStructuredText / Markdown inline markup, so it reads as plain text.
    Code blocks (after '::' or a code directive, or fenced with ```) are left alone."""
    hits = sum(1 for l in L if '``' in l or ROLE.search(l) or l.lstrip().startswith(('.. ', '```')))
    global TIDY
    if hits < 3: return L, []
    TIDY = True
    out, code, fence, indent_code = [], False, False, None
    dropped = 0
    for l in L:
        st = l.strip()
        if st.startswith('```'):
            fence = not fence; out.append(''); continue
        if fence: out.append('    ' + l); continue
        if indent_code is not None:
            if st and not l[:1] in ' \t': indent_code = None
            else: out.append(l); continue
        m = re.match(r'^\.\. ([a-z-]+)::\s*(.*)$', st)
        if m and not l[:1] in ' \t':
            d = m.group(1)
            if d in ('code-block', 'code', 'sourcecode', 'console', 'parsed-literal'):
                indent_code = True; out.append(''); continue
            if d in ('note', 'warning', 'tip', 'important', 'caution', 'seealso', 'admonition', 'versionadded', 'versionchanged', 'deprecated'):
                label = {'seealso': 'See also', 'versionadded': 'New in version', 'versionchanged': 'Changed in version'}.get(d, d.title())
                out.append(label + (' ' + m.group(2) if m.group(2) else '') + ':'); continue
            dropped += 1; out.append(''); continue
        if re.match(r'^\.\. (_[^:]+:|\|[^|]+\|)', st) or st == '..': dropped += 1; out.append(''); continue
        t = ROLE.sub(lambda m: m.group(1).rsplit('.', 1)[-1] if '~' in m.group(0) else m.group(1), l)
        t = re.sub(r'``([^`]+)``', r'\1', t)
        t = re.sub(r'`([^`<]+?)\s*<[^>]+>`_{1,2}', r'\1', t)
        t = re.sub(r'`([^`]+)`_{1,2}', r'\1', t)
        t = re.sub(r'(?<![\w*])\*\*([^*]+)\*\*', r'\1', t)
        t = re.sub(r'(?<!`)`([^`]+)`(?!`)', r'\1', t)
        t = re.sub(r'\b([A-Za-z]\w*)_(?=[\s.,;:)]|$)', r'\1', t)   # rst link targets like fields_
        if t.rstrip().endswith('::') and not t.strip().startswith('..'):
            t = t.rstrip()[:-1] if t.rstrip()[-3:-2] != ' ' else t.rstrip()[:-3]
            indent_code = True
        out.append(t)
    return out, ([f'tidied text markup (roles, literals); dropped {dropped} directive lines'] if dropped or hits else [])


def blank(L, i):
    return i < 0 or i >= len(L) or not L[i].strip()


def title_ok(t):
    return not t or t[0].isupper() or t[0] in '"“\'‘' or t[0].isdigit()


def find_marks(L, ch_re, sec_re):
    """Return {line index: mark}; a mark is {key, rank, num, title, skip}."""
    marks, n = {}, len(L)
    prev_ok = lambda i: blank(L, i - 1) or END.search(L[i - 1].strip()) or ADORN.match(L[i - 1].strip())
    rst_order = []
    i = 0
    while i < n:
        s = L[i].strip()
        if not s or len(s) > 110: i += 1; continue
        # forced patterns from the command line
        for key, rx in (('custom1', ch_re), ('custom2', sec_re)):
            m = rx.match(s) if rx else None
            if m and prev_ok(i):
                g = m.groups()
                num = g[0] if g else ''
                t = (g[1] if len(g) > 1 else '') or ''
                marks[i] = {'key': key, 'num': str(numval(num) or num or ''), 'title': t.strip(' :.-—–'), 'skip': 0}
                break
        if i in marks: i += 1; continue
        if L[i][:1] in ' \t': i += 1; continue   # headings are never indented (code, verse, quotes)
        # reStructuredText: title underlined (optionally overlined) with a repeated punctuation character
        if i + 1 < n and ADORN.match(L[i + 1].strip()) and len(L[i + 1].strip()) >= len(s) and not ADORN.match(s) and blank(L, i - 1) | (i > 0 and ADORN.match(L[i - 1].strip() or ' ') is not None):
            over = i > 0 and ADORN.match(L[i - 1].strip() or ' ') is not None and L[i - 1].strip()[0] == L[i + 1].strip()[0]
            key = 'rst' + ('o' if over else '') + L[i + 1].strip()[0]
            if key not in rst_order: rst_order.append(key)
            marks[i] = {'key': key, 'num': '', 'title': s, 'skip': 1}
            i += 2; continue
        m = MD.match(s)
        if m and blank(L, i - 1) | (i == 0):
            marks[i] = {'key': 'md' + str(len(m.group(1))), 'num': '', 'title': m.group(2).strip(), 'skip': 0}
            i += 1; continue
        m = WORD_RE.match(s)
        if m and s[0].isupper() and prev_ok(i) and title_ok(m.group('t').strip()):
            num = m.group('n')
            if num.isalpha() and not (num.isupper() or num[0].isupper() or num.lower() in WORDNUM): m = None
            if m:
                marks[i] = {'key': 'w:' + m.group('w').lower(), 'num': str(numval(num) or num), 'title': m.group('t').strip(' :.-—–'), 'skip': 0}
                i += 1; continue
        m = N2.match(s) or N1.match(s)
        if m:
            t = m.group(2).strip()
            words = t.split()
            short_end = END.search(t) and t.endswith('.') and len(words) <= 8   # "1. The Imitation Game."
            ok_end = not END.search(t) or short_end
            prev_caps = i > 0 and L[i - 1].strip().isupper()
            around = (blank(L, i - 1) or prev_ok(i) or prev_caps) and blank(L, i + 1) or \
                ((prev_ok(i) or prev_caps) and short_end and i + 1 < n and L[i + 1].strip()[:1].isupper())   # PDFs often lose blank lines
            caps = [w for w in words if len(w) > 3]
            titley = not caps or sum(w[0].isupper() or not w[0].isalpha() for w in caps) >= 0.6 * len(caps)
            roman = not m.group(1)[0].isdigit()
            if ok_end and around and titley and not t.endswith(('-', ',')):
                key = 'n2' if '.' in m.group(1) else 'n1r' if roman else 'n1'
                marks[i] = {'key': key, 'num': str(numval(m.group(1)) or m.group(1)), 'title': t.rstrip('.'), 'skip': 0}
                i += 1; continue
        m = NBARE.match(s)
        if m and (blank(L, i - 1) or prev_ok(i)) and (blank(L, i + 1) or i + 1 < n and L[i + 1].strip()[:1].isupper() and len(L[i + 1].strip()) < 60):
            marks[i] = {'key': 'n1' if m.group(1).isdigit() else 'n1r', 'num': str(numval(m.group(1)) or m.group(1)), 'title': '', 'skip': 0}
            i += 1; continue
        low = s.lower().strip(' :.')
        if low in NAMED and prev_ok(i) and blank(L, i + 1):
            marks[i] = {'key': 'named', 'num': '', 'title': s.strip(' :.').title() if s.isupper() else s.strip(' :.'), 'skip': 0}
        i += 1
    # a contents list: three or more headings in a row with almost no text between them
    def words_between(a_, b_): return sum(len(L[k].split()) for k in range(a_ + 1, b_))
    for key in {v['key'] for v in marks.values()} - {'named'}:
        idx = sorted(k for k, v in marks.items() if v['key'] == key)
        dense = [k for a_, k, b_ in zip([None] + idx, idx, idx[1:] + [None])
                 if (a_ is not None and words_between(a_, k) < 90) or (b_ is not None and words_between(k, b_) < 90)]
        if len(dense) >= 3 and len(dense) < len(idx):
            for k in dense:
                if k < max(idx) * 0.3 or k < len(L) * 0.1: del marks[k]
    # a heading whose title appears twice (contents, then text): keep the last
    seen = {}
    for k in sorted(marks):
        t = re.sub(r'\W+', '', marks[k]['title'].lower())
        if t and len(t) > 3:
            if (marks[k]['key'], t) in seen: del marks[seen[(marks[k]['key'], t)]]
            seen[(marks[k]['key'], t)] = k
    # numbered headings only count when they run in sequence
    for key in ('n1', 'n1r', 'n2'):
        idx = [k for k, v in marks.items() if v['key'] == key]
        nums = [marks[k]['num'] for k in sorted(idx)]
        if key in ('n1', 'n1r'):
            vals = [int(x) if str(x).isdigit() else 0 for x in nums]
            good = sum(1 for a_, b_ in zip(vals, vals[1:]) if b_ in (a_ + 1, 1))
            ok = len(vals) >= 3 and good >= 0.7 * (len(vals) - 1)
        else:
            ok = len(nums) >= 3
        if not ok:
            for k in idx: del marks[k]
    # a single word marker is probably a mention, not a heading
    cnt = collections.Counter(v['key'] for v in marks.values())
    for k in [k for k, v in marks.items() if v['key'].startswith('w:') and cnt[v['key']] < 2]:
        del marks[k]
    return marks, rst_order


def rank(key, rst_order):
    if key == 'custom1': return (0, 0)
    if key == 'custom2': return (0, 1)
    if key.startswith('rst'): return (1, rst_order.index(key))
    if key.startswith('md'): return (1, int(key[2:]))
    if key.startswith('w:'):
        w = key[2:]
        return (2, 0 if w in TIER1 else 1, (TIER1 + TIER2).index(w))
    if key == 'n1r': return (3, 0)
    if key == 'n1': return (3, 0)
    if key == 'n2': return (3, 1)
    return (9, 0)


def family(key):
    return 'custom' if key.startswith('custom') else 'markup' if key[:2] in ('rs', 'md') else 'word' if key.startswith('w:') else 'num'


def choose_levels(marks, rst_order):
    """Pick which marker kinds are top units and sections; deeper ones become subheadings."""
    cnt = collections.Counter(v['key'] for v in marks.values() if v['key'] != 'named')
    if not cnt: return None, None, [], None
    fam = collections.Counter()
    for k, c in cnt.items(): fam[family(k)] += c
    best = 'custom' if fam['custom'] else max(fam, key=fam.get)
    keys = sorted([k for k in cnt if family(k) == best], key=lambda k: rank(k, rst_order))
    doc_title = None
    # a heading used once, at the very start, above everything else is the document's title
    if len(keys) > 1 and cnt[keys[0]] == 1:
        first = min(marks)
        if marks[first]['key'] == keys[0]:
            doc_title = marks[first]['title']; marks[first]['key'] = 'title'; keys = keys[1:]
    # word markers of the same tier (e.g. Book and Part) can't nest; keep the more frequent
    if best == 'word' and len(keys) > 1 and rank(keys[0], rst_order)[1] == rank(keys[1], rst_order)[1]:
        keys.sort(key=lambda k: (rank(k, rst_order)[1], -cnt[k]))
    top = keys[0]
    sec = keys[1] if len(keys) > 1 else None
    return top, sec, keys[2:], doc_title


def unit_names(top, sec, words=0):
    def nm(k, dflt):
        if k and k.startswith('w:'): return k[2:].title()
        return dflt
    if top in ('n1', 'n1r') and words < 30000:   # a numbered article or paper: Sections, not Chapters
        return 'Section', nm(sec, 'Subsection')
    return nm(top, 'Chapter'), nm(sec, 'Section')


def label_lines(L):
    """Short, mostly capitalised lines that recur at the start of blocks: speaker names, interviewer tags."""
    c = collections.Counter()
    for i, l in enumerate(L):
        s = l.strip()
        if not s or len(s) > 40 or not blank(L, i - 1) or blank(L, i + 1): continue
        letters = [ch for ch in s if ch.isalpha()]
        if len(letters) < 2 or sum(ch.isupper() for ch in letters) < 0.8 * len(letters): continue
        if SCENE.match(s) or END.search(s) and not s.endswith('.'): continue
        c[s.rstrip('.:')] += 1
    return {k for k, v in c.items() if v >= 3}


def classify_block(block, width, labels):
    """Split a block of consecutive lines into items. Returns a list of {k, t} or None for ordinary prose."""
    out = []
    first = block[0].strip().rstrip('.:')
    if first in labels:
        out.append({'k': 'lbl', 't': first})
        block = block[1:]
        if not block: return out
    raw = [l.rstrip() for l in block]
    if all(l.startswith(('    ', '\t')) for l in raw if l.strip()) and len(raw) >= 1:
        ind = min(len(l) - len(l.lstrip()) for l in raw if l.strip())
        codey = sum(1 for l in raw if CODE.search(l))
        wordy = sum(len(re.findall(r'[A-Za-z]{2,}', l)) for l in raw) / max(1, len(raw))
        prose = wordy >= 6 and sum(1 for l in raw if re.search(r'[{}:;(,\\]$', l.strip())) <= 0.2 * len(raw)
        out.append({'k': 'code' if codey >= 0.4 * len(raw) and not prose else 'pre', 't': '\n'.join(l[ind:] for l in raw)})
        return out
    if BULLET.match(raw[0]) and sum(1 for l in raw if BULLET.match(l)) >= 1:
        items, cur = [], []
        for l in raw:
            if BULLET.match(l) and cur: items.append(cur); cur = []
            cur.append(l)
        if cur: items.append(cur)
        for it in items:
            t = join(it)
            t = re.sub(r'^\s*[*\-•–]\s+', '', t)
            if TIDY: t = tidy_inline(t)
            out.append({'k': 'li', 't': t})
        return out
    lens = [len(l.strip()) for l in raw if l.strip()]
    caps = sum(1 for l in raw if l.strip() and (l.strip()[0].isupper() or not l.strip()[0].isalpha()))
    if len(lens) >= (2 if out else 3) and max(lens) < 0.8 * width and sum(lens) / len(lens) < 0.68 * width and caps >= 0.6 * len(lens) \
            :
        out.append({'k': 'v', 't': '\n'.join(l.strip() for l in raw)})
        return out
    if out:
        out.append(None)   # label then ordinary prose
        return out
    return None


def parse(L, ch_re, sec_re, keep_front):
    long_lines = [len(l) for l in L if len(l.strip()) > 40]
    med = sorted(long_lines)[len(long_lines) // 2] if long_lines else 0
    unwrapped = med > 260
    allens = sorted(len(l.rstrip()) for l in L if l.strip())
    width = max(allens[int(len(allens) * 0.95)] if allens else 72, 72)
    if unwrapped: width = 90
    marks, rst_order = find_marks(L, ch_re, sec_re)
    top, seck, deeper, doc_title = choose_levels(marks, rst_order)
    utop, usec = unit_names(top, seck, sum(len(l.split()) for l in L))
    labels = label_lines(L)
    explicit = top is not None and family(top) in ('markup', 'custom') or seck is not None
    chapters, warn = [], []
    n = len(L)
    front = {'label': '', 'title': 'Opening', 'epis': [], 'secs': [{'title': None, 'items': []}], 'front': True}
    ch = front; sec = front['secs'][0]
    prev_last = '.'
    stopped = None

    def lookahead_title(i):
        j = i
        while j < n and not L[j].strip(): j += 1
        cand = L[j].strip() if j < n else ''
        if cand and len(cand) <= 80 and blank(L, j + 1) and j not in marks and (not END.search(cand) or cand.endswith('?') or (cand.endswith('.') and len(cand.split()) <= 6)) \
                and cand.rstrip('.:') not in labels and not SCENE.match(cand) and cand[0] not in '[(':
            return (cand[:-1] if cand.endswith('.') and not cand.endswith('..') else cand), j + 1
        return None, i

    def new_chapter(mk, i):
        nonlocal ch, sec, prev_last
        title = mk['title']
        if not title and mk['key'] != 'named':
            t, i2 = lookahead_title(i)
            if t: title, i = t, i2
            else: title = f"{utop} {mk['num']}".strip()
        ch = {'label': mk['num'] if mk['key'] != 'named' else '', 'title': title, 'epis': [], 'secs': []}
        chapters.append(ch)
        while True:   # epigraphs: a quotation, then a line naming who said it
            while i < n and not L[i].strip(): i += 1
            j, found, nonblank = i, None, 0
            while j < n and nonblank < 8 and j not in marks:
                t = L[j].strip()
                if t:
                    nonblank += 1
                    attrib = (t[:1] in '-—–' and 1 < len(t) < 110 and not SCENE.match(t) and not BULLET.match(L[j])) or \
                             (j > i and re.match(r'^[A-Z][A-Z.\'’-]+(?:\s+[A-Z][A-Za-z.\'’-]*){0,4}\s*(?:,|$)', t) and len(t) < 110
                              and sum(1 for w in t.split(',')[0].split() if w.isupper()) >= 2)
                    # an attribution without a dash: a short line with no closing punctuation after a quotation that has it
                    if not attrib and j > i and len(t) < 110 and not END.search(t) and not t.endswith(':') and nonblank >= 2:
                        pj = j - 1
                        while pj > i and not L[pj].strip(): pj -= 1
                        attrib = bool(END.search(L[pj].strip())) and (pj < j - 1 or unwrapped)
                    if attrib and j > i: found = j; break
                    if len(t) > 400: break
                j += 1
            if found is None: break
            q = [x.strip() for x in L[i:found] if x.strip()]
            if not q or sum(len(x) for x in q) > 700: break
            ch['epis'].append({'q': q, 'by': L[found].strip().lstrip('-—– ').strip()})
            i = found + 1
        sec = {'title': None, 'items': []}; ch['secs'].append(sec)
        prev_last = '.'
        return i

    i = 0
    while i < n:
        s = L[i].strip()
        if STOP.match(s) and chapters and i > n * 0.6:
            stopped = s; break
        mk = marks.get(i)
        if mk and mk['key'] == 'title':
            i += 1 + mk['skip']; continue
        if mk and (mk['key'] == top or (mk['key'] == 'named' and top)):
            i = new_chapter(mk, i + 1 + mk['skip']); continue
        if mk and mk['key'] == seck:
            i += 1 + mk['skip']
            if ch is front:   # sections before any top unit: start an unnamed one
                ch = {'label': '', 'title': utop + ' 1' if top else 'Text', 'epis': [], 'secs': []}; chapters.append(ch)
            title = mk['title']
            if not title:
                t, i2 = lookahead_title(i)
                if t: title, i = t, i2
                else: title = f"{usec} {mk['num']}".strip()
            sec = {'title': title, 'items': []}; ch['secs'].append(sec); prev_last = '.'
            continue
        if mk and mk['key'] in deeper:
            sec['items'].append({'k': 'h3', 't': mk['title']}); i += 1 + mk['skip']; prev_last = '.'; continue
        if not s: i += 1; continue
        if SCENE.match(s) and not ADORN.match(s):
            sec['items'].append({'k': 'sep', 't': ''}); i += 1; prev_last = '.'; continue
        if not explicit and ch is not front and is_heading(L, i) and not unwrapped and s.rstrip('.:') not in labels:
            sec = {'title': s, 'items': []}; ch['secs'].append(sec)
            i += 1; prev_last = '.'; continue
        j = i
        while j < n and L[j].strip() and j not in marks and not (SCENE.match(L[j].strip()) and not ADORN.match(L[j].strip())):
            if j > i and ch is not front and not unwrapped and not explicit and is_heading(L, j): break
            j += 1
        if j == i: j = i + 1
        block = L[i:j]
        cls = classify_block(block, width, labels)
        if cls is not None:
            rest = None
            if cls and cls[-1] is None:
                cls = cls[:-1]; rest = block[1:]
            for x in cls: sec['items'].append(x)
            if rest is None:
                prev_last = '.'; i = j; continue
            block = rest
        for k, p in enumerate(split_paras(block, unwrapped)):
            t = join(p)
            kind = 'p'
            its = sec['items']
            if t[:1].islower() and len(its) >= 2 and its[-2]['k'] in ('p', 'q') and not END.search(its[-2]['t']) \
                    and re.search(r'[a-z,-]$', its[-2]['t']) \
                    and its[-1]['k'] in ('p', 'q') and END.search(its[-1]['t']) and not re.search(r'[,;:]["”’]$', its[-1]['t']) and len(its[-1]['t'].split()) <= 100:
                # a footnote printed at a page break, in the middle of a sentence: rejoin the sentence, keep the note after it
                note = its.pop(); last = its[-1]
                last['t'] = last['t'][:-1] + t if re.search(r'[A-Za-z]-$', last['t']) else last['t'] + ' ' + t
                note['k'] = 'aside'; its.append(note); prev_last = last['t']; continue
            if sec['items'] and sec['items'][-1]['k'] in ('p', 'q') and not END.search(sec['items'][-1]['t']) \
                    and (t[:1].islower() or sec['items'][-1]['t'].endswith('-')) and not TERM.search(sec['items'][-1]['t']):
                last = sec['items'][-1]   # a paragraph broken by a page break: rejoin it
                last['t'] = last['t'][:-1] + t if re.search(r'[A-Za-z]-$', last['t']) else last['t'] + ' ' + t
                prev_last = last['t']; continue
            if k == 0 and not END.search(prev_last) and sec['items'] and sec['items'][-1]['k'] == 'p':
                if t[:1].islower() or prev_last.endswith('-'):
                    last = sec['items'][-1]
                    last['t'] = last['t'][:-1] + t if re.search(r'[A-Za-z]-$', last['t']) else last['t'] + ' ' + t
                    prev_last = last['t']; continue
                kind = 'q'
            if unwrapped and not explicit and kind == 'p' and ch is not front and len(re.findall(r'[A-Za-z]', t)) >= 3 and t[:1] not in '-—–' \
                    and (len(re.findall(r'[A-Za-z]{3,}', t)) >= 2 or re.fullmatch(r'[A-Z][a-z]{3,}', t.strip(' .:'))) \
                    and not (',' in t and sum(1 for w in t.split(',')[0].split() if w.isupper() and len(w) > 1) >= 2) and len(t) < 75 and not TERM.search(t) and len(t.split()) <= 10 \
                    and not re.search(r'\s[-—–]\S', t) and sum(w[0].isupper() for w in t.split() if w[0].isalpha()) >= 0.5 * len(t.split()):
                sec = {'title': t, 'items': []}; ch['secs'].append(sec); prev_last = '.'; continue
            if TIDY: t = tidy_inline(t)
            if kind == 'p' and len(p) == 1 and not DIALOG.match(t) and is_sub(t) and ch is not front: kind = 'h3'
            sec['items'].append({'k': kind, 't': t})
            prev_last = t
        i = j
    front_words = sum(len(x['t'].split()) for x in front['secs'][0]['items'])
    if not chapters and front_words:
        # no outline at all: the whole text is one unit, split into parts of about 2,500 words
        items = front['secs'][0]['items']
        first = next((x['t'] for x in items), '')
        if not doc_title and first and len(first) < 90 and not END.search(first):
            doc_title = first; items = items[1:]
        ch = {'label': '', 'title': doc_title or 'The text', 'epis': [], 'secs': []}
        cur, w = None, 0
        for x in items:
            if cur is None or (w > 2500 and x['k'] in ('p', 'h3')):
                cur = {'title': f'Part {len(ch["secs"]) + 1}', 'items': []}; ch['secs'].append(cur); w = 0
            cur['items'].append(x); w += len(x['t'].split())
        if len(ch['secs']) == 1: ch['secs'][0]['title'] = None
        chapters = [ch]; front_words = 0; utop, usec = 'Part', 'Part'
        warn.append('no headings found: the text was split into parts of about 2,500 words; pass --chapter-regex if it has headings')
    if (keep_front or doc_title) and front_words:
        front['title'] = 'Introduction' if doc_title and not any(re.sub(r'\W', '', c['title'].lower()) == 'introduction' for c in chapters) else 'Opening'
        chapters.insert(0, front)
    elif front_words:
        warn.append(f'skipped {front_words} words before the first {utop.lower()} (title page, contents, etc.); use --keep-front to keep them')
    # a long unit with no sections but several subheadings: the subheadings become its sections
    for c in chapters:
        if any(s_['title'] for s_ in c['secs']): continue
        items = [x for s_ in c['secs'] for x in s_['items']]
        if sum(len(x['t'].split()) for x in items) > 4000 and sum(1 for x in items if x['k'] == 'h3') >= 2:
            secs = [{'title': None, 'items': []}]
            for x in items:
                if x['k'] == 'h3': secs.append({'title': x['t'], 'items': []})
                else: secs[-1]['items'].append(x)
            c['secs'] = secs
    # empty leading sections (no title, no text) are dropped
    for c in chapters:
        c['secs'] = [s for k, s in enumerate(c['secs']) if s['title'] or s['items'] or k == 0] or [{'title': None, 'items': []}]
    if stopped: warn.append(f'stopped at "{stopped}"; everything after it was left out')
    if labels: warn.append(f'{len(labels)} recurring name labels shown as labels, e.g. ' + '; '.join(sorted(labels)[:6]))
    if unwrapped: warn.append('text is not hard-wrapped: treated each line as a paragraph')
    info = {'unit': utop, 'section_unit': usec, 'doc_title': doc_title,
            'markers': {'top': top, 'section': seck, 'deeper': deeper}}
    return chapters, warn, info


def place_figures(F, chs):
    """Each figure or table from extract.py goes after the first passage that mentions it ("Fig. 2", "Figure 2",
    "Table 1"); one never mentioned goes at the end of the last unit before the references."""
    figs, links, where = {}, {}, []
    back = re.compile(r'(?i)^(references|bibliography|notes|acknowledg|works cited|sources)')
    body = [i for i, c in enumerate(chs, 1) if not back.match(c['title'])] or [len(chs)]
    norm = lambda t: re.sub(r'[^a-z0-9]', '', t.lower())
    items = [(f'ch{i}-s{j}-p{k}', norm(x['t'])) for i, c in enumerate(chs, 1) for j, sec in enumerate(c['secs']) for k, x in enumerate(sec['items'])]
    def where_text(t, last=False):
        """The passage that holds this paragraph of the source (matched on its first or last words)."""
        k = norm(t); probe = k[-60:] if last else k[:60]
        if len(probe) < 12: return None
        return next((pid for pid, it in items if probe in it), None)
    for f in F:
        if not f.get('label'):   # a picture from an EPUB, Word or HTML file: it goes where it stood
            pid = (where_text(f['after'], last=True) if f.get('after') else None) or (where_text(f['next']) if f.get('next') else None)
            if not pid:
                c = chs[body[-1] - 1]; j = len(c['secs']) - 1
                pid = f'ch{body[-1]}-s{j}-p{max(0, len(c["secs"][j]["items"]) - 1)}'
            cap = (f.get('title') or '').strip() or (f.get('alt', '') if len(f.get('alt', '').split()) > 3 else '')
            cap = cap[:1].upper() + cap[1:]
            fig = {'label': '', 'caption': cap, 'alt': f.get('alt') or cap, 'src': f['src']}
            figs.setdefault(pid, []).append(fig)
            where.append(f"picture after {pid}")
            continue
        n = re.escape(f['label'].split()[-1])
        word = r'(?:Fig(?:ure)?s?\.?)' if f['kind'] == 'figure' else re.escape(f['label'].split()[0]) + 's?'
        pat = re.compile(r'\b((?i:' + word + r')\s*' + n + r')(?![\w.]\d)')   # table 3 as well as "Table 3"
        pid, phrases = None, set()
        for i, c in enumerate(chs, 1):
            if back.match(c['title']): continue
            for j, sec in enumerate(c['secs']):
                for k, x in enumerate(sec['items']):
                    for m in pat.finditer(x['t']):
                        phrases.add(m.group(1)); pid = pid or f'ch{i}-s{j}-p{k}'
        stood = (where_text(f['after'], last=True) if f.get('after') else None) or (where_text(f['next']) if f.get('next') else None)
        pid = stood or pid
        if not pid:
            c = chs[body[-1] - 1]; j = len(c['secs']) - 1
            pid = f'ch{body[-1]}-s{j}-p{max(0, len(c["secs"][j]["items"]) - 1)}'
        cap = f.get('title', '').rstrip('.')
        cap = (cap + '. ' if cap else '') + f.get('caption', '')
        fig = {'label': f['label'] + '.', 'caption': cap.strip(), 'alt': f.get('alt') or f.get('title') or f['label']}
        for k_ in ('src', 'table', 'note'):
            if f.get(k_): fig[k_] = f[k_]
        lst = figs.setdefault(pid, []); lst.append(fig)
        fid = f'fig-{pid}' + (f'-{len(lst)}' if len(lst) > 1 else '')
        for ph in phrases: links.setdefault(ph, fid)
        where.append(f"{f['label']} after {pid}")
    return figs, links, f'{len(F)} figures and tables placed: ' + ', '.join(where[:6]) + ('…' if len(where) > 6 else '')


REF_UNIT = re.compile(r'^(references?|bibliography|works cited|literature cited|sources|notes and references)\b', re.I)
def relist_references(chs):
    """A numbered reference list broken across lines and pages ("1. Luft FC ... [PubMed:" / "11230299]")
    is rejoined and split again into one list item per reference."""
    for c in chs:
        if not REF_UNIT.match(c['title'] or ''): continue
        # a reference list has no epigraph: lines taken for one are its first entries
        lead = [t for ep in c.get('epis', []) for t in (ep.get('q') or []) + ([ep['by']] if ep.get('by') else [])]
        for si, s in enumerate(c['secs']):
            text = ' '.join((lead if si == 0 else []) + [x['t'] for x in s['items']])
            starts = list(re.finditer(r'(?:(?<=\s)|^)(?:\[(\d{1,4})\]|(\d{1,4})\.)\s+(?=[^\s\d])', text))
            # keep only starts that count up 1, 2, 3 ... so years and page numbers are not taken for new entries
            keep, want = [], 1
            for m in starts:
                n = int(m.group(1) or m.group(2))
                if want <= n <= want + 2: keep.append(m); want = n + 1   # allow an entry or two that did not split
            if len(keep) < 5 or len(keep) < len(s['items']) * 0.3: continue
            items = [{'k': 'p', 't': text[:keep[0].start()].strip()}] if text[:keep[0].start()].strip() else []
            for i, m in enumerate(keep):
                end = keep[i + 1].start() if i + 1 < len(keep) else len(text)
                items.append({'k': 'li', 't': re.sub(r'\s+', ' ', text[m.start():end]).strip()})
            s['items'] = items
            if si == 0 and lead: c['epis'] = []

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('out')
    ap.add_argument('--chapter-regex', help='regex for a top-level heading line; group 1 = number, group 2 = title (optional). Prefix (?i) to ignore case.')
    ap.add_argument('--section-regex', help='regex for a section heading line inside a top unit; same groups')
    ap.add_argument('--keep-front', action='store_true')
    ap.add_argument('--drop-line', action='append', default=[], help='regex for lines to delete (running heads, etc.)')
    ap.add_argument('--no-dedupe', action='store_true')
    a = ap.parse_args()
    ch_re = re.compile(a.chapter_regex) if a.chapter_regex else None
    sec_re = re.compile(a.section_regex) if a.section_regex else None
    L, notes = load(a.src, [re.compile(r) for r in a.drop_line], not a.no_dedupe)
    L, tn = tidy_markup(L); notes += tn
    chs, warn, info = parse(L, ch_re, sec_re, a.keep_front)
    relist_references(chs)
    out = {'format': 'readers-edition-structure', 'version': 2, **info, 'chapters': chs}
    fp = os.path.splitext(a.src)[0] + '.figures.json'
    if os.path.isfile(fp):
        figs, links, placed = place_figures(json.load(open(fp, encoding='utf-8')), chs)
        out['figures'], out['links'] = figs, links
        out['asset_dir'] = os.path.dirname(os.path.abspath(fp))
        notes.append(f'{placed}; mentions such as "Fig. 2" and "Table 1" link to them')
    json.dump(out, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False)
    kinds = collections.Counter(x['k'] for c in chs for s in c['secs'] for x in s['items'])
    print(f"Outline: {info['unit']}s" + (f" → {info['section_unit']}s" if info['markers']['section'] else '') +
          (f"   (document title: {info['doc_title']})" if info['doc_title'] else ''))
    for c in chs:
        np_ = sum(len(s['items']) for s in c['secs'])
        w = sum(len(x['t'].split()) for s in c['secs'] for x in s['items'] if x['k'] != 'lbl')
        print(f"{(info['unit'] + ' ' + c['label']) if c['label'] else '•'}  {c['title'][:70]}  — {w} words, {np_} items, {len(c['epis'])} epigraphs")
        for s in c['secs']:
            if s['title']: print('      ·', s['title'][:80])
    print('item kinds: ' + ', '.join(f'{k} {v}' for k, v in kinds.most_common()))
    shorts = collections.Counter(l.strip() for l in L if 3 < len(l.strip()) < 60 and l[:1] not in ' \t')
    labels = label_lines(L)
    rep = [t for t, k in shorts.items() if k >= 5 and not TERM.search(t) and t.rstrip('.:') not in labels and not ADORN.match(t)]
    if rep: warn.append('lines repeated 5+ times (possible running heads; drop with --drop-line): ' + '; '.join(rep[:6]))
    src_words = len(' '.join(L).split())
    out_words = sum(len(x['t'].split()) for c in chs for s in c['secs'] for x in s['items']) + \
        sum(len(c['title'].split()) + len(c['label'].split()) for c in chs) + sum(len((s['title'] or '').split()) for c in chs for s in c['secs'])
    print(f'\nwords in file {src_words:,}; words in body text and headings {out_words:,}')
    for x in notes + warn: print('NOTE:', x)


if __name__ == '__main__':
    main()
