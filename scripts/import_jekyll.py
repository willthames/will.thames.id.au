"""Import Octopress/Jekyll posts (_posts) and training entries (_training) that post-date the Drupal dump into src/content/blog.

Usage: uv run --with pyyaml python scripts/import_jekyll.py ../octopress/source
Skips posts whose title already exists in src/content (i.e. came from Drupal).
"""
import base64
import html
import glob
import os
import re
import sys

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTENT = os.path.join(ROOT, 'src', 'content')
yaml.SafeLoader.add_constructor('!binary', lambda l, n: base64.b64decode(l.construct_scalar(n)).decode())
FM = re.compile(r'\s*---\s*\n(.*?)\n---\s*\n', re.S)


def split(path):
    text = open(path, encoding='utf-8-sig').read()
    m = FM.match(text)
    return (yaml.safe_load(m.group(1)) or {}, text[m.end():]) if m else ({}, text)


def hms(v):
    """YAML 1.1 reads 01:33:13 as sexagesimal int 5593: turn it back into H:MM:SS."""
    if isinstance(v, int):
        return f'{v // 3600:02d}:{v % 3600 // 60:02d}:{v % 60:02d}'
    return str(v)


def describe(md):
    text = re.sub(r'<[^>]+>|!?\[([^\]]*)\]\([^)]*\)', r'\1', md)
    text = ' '.join(re.sub(r'[*_#>`\\]', '', text).split())
    return text[:157] + '...' if len(text) > 160 else text


def convert(body):
    # {% fancybox group /path "caption" %} and {% img class /path caption %}
    body = re.sub(r'{%\s*fancybox\s+\S+\s+(\S+)\s*(?:"([^"]*)")?\s*%}', lambda m: f'![{m.group(2) or ""}]({m.group(1)})', body)
    body = re.sub(r'{%\s*img\s+(?:[a-z-]+\s+)?(/\S+)\s*(.*?)\s*%}', lambda m: f'![{m.group(2)}]({m.group(1)})', body)
    # Octopress permalinks: /article|training/YYYY/MM/DD/slug/ -> /blog|training/slug
    body = re.sub(r'(?:https?://will\.thames\.id\.au)?/(article|training)/\d{4}/\d\d/\d\d/([^/)"\s]+)/?',
                  lambda m: ('/blog/' if m.group(1) == 'article' else '/training/') + m.group(2), body)
    return body.strip() + '\n'


def main(source_dir):
    # Content already exported from Drupal: skip same-titled posts up to the dump's newest date
    existing, cutoff = set(), ''
    for f in glob.glob(os.path.join(CONTENT, '*', '*.md')):
        meta = split(f)[0]
        existing.add(str(meta.get('title', '')).strip())
        cutoff = max(cutoff, str(meta.get('pubDate', ''))[:10])
    counts = {}
    for sub, coll in (('_posts', 'blog'), ('_training', 'training')):
        files = glob.glob(os.path.join(source_dir, sub, '*.md')) + glob.glob(os.path.join(source_dir, sub, '*.markdown'))
        for path in sorted(files):
            meta, body = split(path)
            title = html.unescape(str(meta.get('title', '')).strip())
            base = os.path.splitext(os.path.basename(path))[0]
            date = str(meta.get('date') or base[:10])
            if title in existing and date[:10] <= cutoff:
                continue
            md = convert(body)
            fm = {'title': title, 'description': describe(md), 'pubDate': date}
            cats = meta.get('categories')
            if cats:
                fm['tags'] = cats.split() if isinstance(cats, str) else list(cats)
            if coll == 'training':
                fm['trainingDate'] = date
                km = re.match(r'([\d.]+)\s*km', str(meta.get('distance', '')))
                if km:
                    fm['distanceKm'] = float(km.group(1))
                if meta.get('duration'):
                    fm['duration'] = hms(meta['duration'])
            elif meta.get('distance') or meta.get('duration'):
                fm.update({k: hms(meta[k]) for k in ('distance', 'duration') if meta.get(k)})
            if meta.get('data_url'):
                fm['dataUrl'] = str(meta['data_url'])
            if meta.get('uses_d3') or '/assets/activity/' in md:
                fm['usesD3'] = True
            os.makedirs(os.path.join(CONTENT, coll), exist_ok=True)
            out = os.path.join(CONTENT, coll, base[11:] + '.md')
            if os.path.exists(out):
                out = out[:-3] + '-' + base[:4] + '.md'
            with open(out, 'w', encoding='utf-8') as f:
                f.write('---\n' + yaml.safe_dump(fm, allow_unicode=True, sort_keys=False) + '---\n\n' + md)
            counts[coll] = counts.get(coll, 0) + 1
    print('imported', counts)


def import_asides(source_dir):
    """Octopress sidebar race results and personal bests -> entries in the races collection."""
    asides = os.path.join(source_dir, '_includes', 'custom', 'asides')
    races = open(os.path.join(asides, 'races.html'), encoding='utf-8').read()

    def items(list_id):
        block = re.search(r'<ul id="' + list_id + r'">(.*?)</ul>', races, re.S).group(1)
        return [li.strip() for li in re.findall(r'<li[^>]*>(.*?)</li>', block, re.S)]

    def dmy(d):
        day, month, year = d.split('/')
        return f'{year}-{month}-{day}'

    # Each result becomes an entry in the races collection (Drupal's races stop in 2012)
    n = 0
    for li in items('race results'):
        m = re.match(r'<date>([\d/]+)</date>\s*(.*)', li, re.S)
        date, rest = dmy(m.group(1)), convert(m.group(2)).strip()
        link = re.search(r'href="([^"]+)"', rest)
        pb = 'class="pb"' in rest
        text = ' '.join(re.sub(r'<[^>]+>', '', rest).split())
        t = re.search(r'\s(\d+:\d\d(?::\d\d)?)$', text)
        if t:
            name, note = text[:t.start()].strip(), None
            finish = t.group(1) if t.group(1).count(':') == 2 else '00:' + t.group(1)
        else:
            name, _, note = (x.strip() for x in text.partition(' - '))
            finish = None
        status = 'DNF' if note and 'DNF' in note else 'Completed'
        name = name.replace('*', '')
        fm = {'title': name, 'pubDate': date, 'raceDate': date, 'status': status}
        if finish:
            fm['finishTime'] = finish
        if pb:
            fm['pb'] = True
        if link:
            fm['report'] = link.group(1)
        body = ''
        if note:
            body += note[0].upper() + note[1:] + '.\n\n'
        if link:
            body += f'Read the [race report]({link.group(1)}).\n'
        slug = re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-') + '-' + date[:4]
        with open(os.path.join(CONTENT, 'races', slug + '.md'), 'w', encoding='utf-8') as f:
            f.write('---\n' + yaml.safe_dump(fm, allow_unicode=True, sort_keys=False) + '---\n\n' + body)
        n += 1
    pbs = []
    for li in items('personal bests'):
        m = re.match(r'(\S+)\s+([\d:]+)\s+(.*?)\s+([\d/]+)$', li)
        pbs.append({'distance': m.group(1), 'time': m.group(2), 'race': m.group(3), 'date': dmy(m.group(4))})
    # PBs set at races missing from the results list become race entries too
    race_dates = {os.path.basename(f)[:-3]: split(f)[0].get('raceDate') for f in glob.glob(os.path.join(CONTENT, 'races', '*.md'))}
    for pb in pbs:
        if pb['date'] in {str(d)[:10] for d in race_dates.values()}:
            continue
        fm = {'title': pb['race'], 'pubDate': pb['date'], 'raceDate': pb['date'], 'status': 'Completed',
              'finishTime': pb['time'] if pb['time'].count(':') == 2 else '00:' + pb['time'], 'pb': True,
              'parts': [{'name': pb['distance'], 'distanceKm': float(pb['distance'].rstrip('km'))}]}
        slug = re.sub(r'[^a-z0-9]+', '-', pb['race'].lower()).strip('-') + '-' + pb['date'][:4]
        with open(os.path.join(CONTENT, 'races', slug + '.md'), 'w', encoding='utf-8') as f:
            f.write('---\n' + yaml.safe_dump(fm, allow_unicode=True, sort_keys=False) + '---\n')
        n += 1

    print(f'sidebar: {n} race results added to races, {len(pbs)} PBs')


if __name__ == '__main__':
    main(sys.argv[1])
    import_asides(sys.argv[1])
