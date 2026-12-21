#!/usr/bin/env python3
"""Fetch pictures from Wikimedia Commons for a reader: portraits for a who's who, views of places, pictures of
things a text describes. Each picture is saved beside reader.json with its credit and licence, ready for a
customizer's changes.json ("img" on a who's-who entry or place, or "src" on a figure).

Usage:
  python3 wikimedia.py wanted.json pics.json [--dir figs] [--width 500]

wanted.json is a list. Each entry names what is wanted and how to find it, best first:
  {"name": "Abraham Lincoln", "wiki": "Abraham Lincoln"}            the lead picture of that English Wikipedia article
  {"name": "Cooper Union", "file": "File:Cooper Union Building.jpg"}  one exact file on Commons
  {"name": "Harpers Ferry", "search": "Harpers Ferry 1859 engraving"}  the first picture a Commons search finds
pics.json gets, for each picture found:
  {"name": ..., "src": "figs/wm-abraham-lincoln.jpg", "credit": "Alexander Gardner, public domain, via Wikimedia Commons",
   "page": "https://commons.wikimedia.org/wiki/File:...", "description": "...", "licence": "Public domain"}
and the names it could not find. Look at each picture before using it: a search can find the wrong one.

Needs network access to en.wikipedia.org, commons.wikimedia.org and upload.wikimedia.org (thumb.wikimedia.org too,
for small copies; without it the original is fetched and made smaller here, which needs Pillow).
Only pictures whose licence allows reuse are kept (public domain, CC0, CC BY, CC BY-SA); their credit must be
shown with them (the build shows it on the who's-who page and in figure captions).
"""
import json, os, re, sys, time, html, urllib.parse, urllib.request

UA = 'ReadersEditionPictureFetcher/1.0 (reading-app picture fetcher; python-urllib)'
API = 'https://commons.wikimedia.org/w/api.php'
OK_LICENCE = re.compile(r'(?i)public domain|^pd\b|pd-|cc0|cc[- ]by(?:-sa)?(?:[- ][\d.]+)?|attribution')


def get(url, binary=False):
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                data = r.read()
                if binary: return data
                js = json.loads(data.decode('utf-8'))
                if 'busy' in str(js.get('error', {}).get('code', '')) and attempt < 2: time.sleep(3 + attempt * 4); continue
                return js
        except urllib.error.HTTPError as ex:
            if ex.code == 429 and attempt < 2:   # too many requests: wait as long as the server asks
                time.sleep(min(60, int(ex.headers.get('Retry-After') or 0) or 10 * (attempt + 1))); continue
            raise


def plain(h):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', h or ''))).strip()


def file_from_wiki(title):
    """The lead picture of an English Wikipedia article, as a Commons file name."""
    q = urllib.parse.urlencode({'action': 'query', 'format': 'json', 'prop': 'pageimages', 'piprop': 'name',
                                'redirects': 1, 'titles': title})
    pages = get('https://en.wikipedia.org/w/api.php?' + q).get('query', {}).get('pages', {})
    for p in pages.values():
        if p.get('pageimage'): return 'File:' + p['pageimage']
    return None


def file_from_search(terms):
    q = urllib.parse.urlencode({'action': 'query', 'format': 'json', 'list': 'search', 'srnamespace': 6,
                                'srlimit': 10, 'srsearch': terms})
    for hit in get(API + '?' + q).get('query', {}).get('search', []):
        if re.search(r'(?i)\.(jpe?g|png|gif|tiff?|webp)$', hit['title']): return hit['title']
    return None


def info(filename, width):
    q = urllib.parse.urlencode({'action': 'query', 'format': 'json', 'titles': filename, 'prop': 'imageinfo',
                                'iiprop': 'url|extmetadata|mime|size', 'iiurlwidth': width})
    for p in get(API + '?' + q).get('query', {}).get('pages', {}).values():
        ii = (p.get('imageinfo') or [None])[0]
        if ii: return ii
    return None


def slug(s):
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')[:50] or 'picture'


def main():
    args = sys.argv[1:]
    if len(args) < 2: sys.exit(__doc__)
    wanted, out = json.load(open(args[0], encoding='utf-8')), args[1]
    d = args[args.index('--dir') + 1] if '--dir' in args else 'figs'
    width = int(args[args.index('--width') + 1]) if '--width' in args else 500   # Wikimedia's standard sizes (250, 330, 500, 960) are served fastest
    base = os.path.dirname(os.path.abspath(out))
    os.makedirs(os.path.join(base, d), exist_ok=True)
    got, missing = [], []
    for w in wanted:
        name = w.get('name') or w.get('wiki') or w.get('file') or w.get('search')
        try:
            fn = w.get('file') or (file_from_wiki(w['wiki']) if w.get('wiki') else None) \
                 or (file_from_search(w['search']) if w.get('search') else None)
            if not fn and w.get('wiki') and not w.get('search'): fn = file_from_search(w['wiki'])
            ii = info(fn, width) if fn else None
        except Exception as ex:
            print(f'{name}: {ex}'); missing.append(name); continue
        if not ii: missing.append(name); print(f'{name}: no picture found'); continue
        md = ii.get('extmetadata', {})
        lic = plain(md.get('LicenseShortName', {}).get('value')) or plain(md.get('License', {}).get('value'))
        if not OK_LICENCE.search(lic or ''):
            missing.append(name); print(f'{name}: {fn} skipped, licence "{lic or "unknown"}" may not allow reuse'); continue
        artist = plain(md.get('Artist', {}).get('value')) or 'unknown author'
        artist = artist[:120]
        data = None
        for url in [u for u in (ii.get('thumburl'), ii.get('url') if ii.get('size', 0) < 40_000_000 else None) if u]:
            try: data = get(url, binary=True); break   # the small copy first; the original if that host is not reachable
            except Exception as ex: err = ex
        if data is None: print(f'{name}: download failed: {err}'); missing.append(name); continue
        path = f'{d}/wm-{slug(name)}.jpg'
        try:   # one modest JPEG, so the page stays light
            from PIL import Image
            import io
            im = Image.open(io.BytesIO(data)); im.thumbnail((width, width * 2))
            if im.mode in ('RGBA', 'LA', 'P'):
                bg = Image.new('RGB', im.size, 'white'); im = im.convert('RGBA'); bg.paste(im, mask=im.split()[-1]); im = bg
            im.convert('RGB').save(os.path.join(base, path), 'JPEG', quality=86)
        except Exception as ex:
            if not isinstance(ex, ImportError): print(f'{name}: not a picture this script can read ({ex.__class__.__name__})'); missing.append(name); continue
            path = f'{d}/wm-{slug(name)}' + (os.path.splitext(urllib.parse.urlparse(url).path)[1].lower() or '.jpg')
            open(os.path.join(base, path), 'wb').write(data)
        credit = f'{artist}, {"public domain" if re.search(r"(?i)public domain|^pd", lic) else lic}, via Wikimedia Commons'
        got.append({'name': name, 'src': path, 'credit': credit, 'licence': lic, 'file': fn,
                    'page': ii.get('descriptionurl', ''), 'description': plain(md.get('ImageDescription', {}).get('value'))[:300]})
        print(f'{name}: {fn} ({lic})')
        time.sleep(1.5)
    json.dump({'pictures': got, 'not_found': missing}, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'wrote {out}: {len(got)} pictures, {len(missing)} not found')


if __name__ == '__main__':
    main()
