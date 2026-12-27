"""Export Drupal 6 dump to Astro content collections.

Usage: uv run --with markdownify --with pyyaml python scripts/export_drupal.py ../willthames.db
"""
import html
import json
import os
import re
import sys
import unicodedata
from datetime import datetime, timezone

import yaml
from markdownify import markdownify

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import drupal_dump  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTENT = os.path.join(ROOT, 'src', 'content')
OLD_HOSTS = r'https?://(?:www\.)?(?:triathlon\.willdyke\.org|willdyke\.org|will\.thames\.id\.au)'

TABLES = [
    'node', 'node_revisions', 'url_alias', 'term_data', 'term_node',
    'boxes', 'menu_links', 'menu_custom',
    'content_type_race', 'content_type_race_part', 'content_type_race_part_inst',
    'content_type_traininglog', 'content_field_distance_km', 'content_field_race_component',
    'content_field_training_date', 'content_field_training_duration',
    'content_field_training_purpose', 'content_field_category', 'content_field_url',
]

COLLECTION = {
    'blog': 'blog', 'page': 'pages', 'checklist': 'pages', 'trainingplan': 'pages',
    'race': 'races', 'traininglog': 'training',
}
URL_PREFIX = {'blog': '/blog/', 'pages': '/', 'races': '/races/', 'training': '/training/'}


def slugify(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-') or 'untitled'


def iso(ts):
    return datetime.fromtimestamp(int(ts), timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


BLOCK = r'(?:p|div|ul|ol|li|table|thead|tbody|tr|td|th|h[1-6]|blockquote|pre|hr|br|dl|dt|dd|object|embed|script|iframe)'


def autop(text):
    """Approximate Drupal's line break filter (applied to both input formats)."""
    text = text.replace('\r\n', '\n').replace('\r', '\n').strip()
    if re.search(r'<pre\b', text, re.I):
        return text
    out = []
    for chunk in re.split(r'\n\s*\n', text):
        lines = chunk.split('\n')
        buf = ''
        for i, line in enumerate(lines):
            buf += line
            if i < len(lines) - 1:
                ends_block = re.search(r'</?' + BLOCK + r'\b[^>]*>\s*$', line, re.I)
                next_block = re.match(r'\s*</?' + BLOCK + r'\b', lines[i + 1], re.I)
                buf += '\n' if ends_block or next_block else '<br />\n'
        if not re.match(r'\s*<' + BLOCK + r'\b', buf, re.I):
            buf = '<p>' + buf + '</p>'
        out.append(buf)
    return '\n\n'.join(out)


def main(dump):
    data, _ = drupal_dump.load(dump, TABLES)
    by_vid = lambda t: {r['vid']: r for r in data.get(t, [])}  # noqa: E731
    rev = by_vid('node_revisions')
    alias = {a['src']: a['dst'] for a in data['url_alias']}
    terms = {t['tid']: t['name'] for t in data['term_data']}
    node_terms = {}
    for tn in data['term_node']:
        node_terms.setdefault(tn['vid'], []).append(terms[tn['tid']])
    nodes = {n['nid']: n for n in data['node']}

    # Assign slugs/URLs for published nodes in exported types
    used, url_of, plan = set(), {}, []
    for n in sorted(data['node'], key=lambda n: int(n['nid'])):
        coll = COLLECTION.get(n['type'])
        if not coll or n['status'] != '1':
            continue
        base = slugify(alias.get('node/' + n['nid'], n['title']).split('/')[-1])
        slug, i = base, 2
        while (coll, slug) in used:
            slug, i = f'{base}-{i}', i + 1
        used.add((coll, slug))
        url = URL_PREFIX[coll] + slug
        url_of['node/' + n['nid']] = url
        if 'node/' + n['nid'] in alias:
            url_of[alias['node/' + n['nid']]] = url
        plan.append((n, coll, slug))

    def fix_links(html):
        html = re.sub(OLD_HOSTS + r'/', '/', html)
        html = re.sub(r'(["\'(])/?sites/default/files/', r'\1/images/', html)

        def repl(m):
            path = m.group(2).strip('/')
            return m.group(1) + url_of.get(path, '/' + path) + m.group(3)
        return re.sub(r'(href=["\'])/((?!images/)[^"\'#?]*)([^"\']*["\'])', repl, html)

    images = os.path.join(ROOT, 'public', 'images')

    def fix_image(m):
        # Drupal renamed duplicate uploads to name_0.ext; later sites used name.ext
        name = m.group(1)
        if not os.path.exists(os.path.join(images, name)):
            alt = re.sub(r'_0(\.\w+)$', r'\1', name)
            if os.path.exists(os.path.join(images, alt)):
                name = alt
        return '/images/' + name

    def keep_embed(tag):
        # Garmin Connect's old embed URLs are dead: turn them into links
        g = re.search(r'connect\.garmin\.com(?::80)?/activity/embed/(\d+)', tag)
        if g:
            return f'<p><a href="https://connect.garmin.com/modern/activity/{g.group(1)}">Garmin Connect activity</a></p>'
        return tag.replace('http://', 'https://')

    def to_md(body):
        body = body.replace('<!--break-->', '')
        html = fix_links(autop(body))
        html = re.sub(r'/images/([^"\')\s]+)', fix_image, html)
        # markdownify drops script/iframe/object: stash them and restore as raw HTML
        embeds = []

        def stash(m):
            embeds.append(keep_embed(m.group(0)))
            return f'<p>EMBEDPLACEHOLDER{len(embeds) - 1}</p>'
        html = re.sub(r'<(script|iframe|object)\b.*?</\1>', stash, html, flags=re.S | re.I)
        md = markdownify(html, heading_style='ATX', bullets='-')
        md = re.sub(r'EMBEDPLACEHOLDER(\d+)', lambda m: '\n' + embeds[int(m.group(1))] + '\n', md)
        return re.sub(r'\n{3,}', '\n\n', md).strip() + '\n'

    def describe(md):
        text = re.sub(r'!?\[([^\]]*)\]\([^)]*\)', r'\1', md)
        text = re.sub(r'[*_#>`\\]', '', text)
        text = ' '.join(text.split())
        return text[:157] + '...' if len(text) > 160 else text

    # CCK lookups
    km = {r['vid']: r['field_distance_km_value'] for r in data['content_field_distance_km']}
    cat = {r['vid']: r['field_category_value'] for r in data['content_field_category']}
    race = by_vid('content_type_race')
    rpart = by_vid('content_type_race_part')
    rinst = by_vid('content_type_race_part_inst')
    comps = {}
    for r in sorted(data['content_field_race_component'], key=lambda r: int(r['delta'])):
        comps.setdefault(r['vid'], []).append(r['field_race_component_nid'])
    tl = by_vid('content_type_traininglog')
    tdate = {r['vid']: r['field_training_date_value'] for r in data['content_field_training_date']}
    tdur = {r['vid']: r['field_training_duration_value'] for r in data['content_field_training_duration']}
    tpurp = {r['vid']: r['field_training_purpose_value'] for r in data['content_field_training_purpose']}

    def clean(v):
        return None if v in (None, '', 'None') else v

    counts = {}
    for n, coll, slug in plan:
        vid = n['vid']
        r = rev[vid]
        md = to_md(r['body'])
        fm = {'title': html.unescape(n['title']), 'description': describe(md), 'pubDate': iso(n['created'])}
        if n['changed'] != n['created']:
            fm['updatedDate'] = iso(n['changed'])
        if node_terms.get(vid):
            fm['tags'] = sorted(set(node_terms[vid]))
        if coll == 'pages':
            fm['kind'] = n['type']
        elif coll == 'races':
            rc = race.get(vid, {})
            fm['raceDate'] = clean(rc.get('field_race_date_value'))
            fm['status'] = clean(rc.get('field_race_status_value'))
            t = clean(rc.get('field_race_time_value'))
            fm['finishTime'] = t.split(' ')[-1] if t else None
            parts = []
            for inid in comps.get(vid, []):
                inst_node = nodes.get(inid)
                if not inst_node:
                    continue
                inst = rinst.get(inst_node['vid'], {})
                part_node = nodes.get(inst.get('field_race_part_nid'))
                if not part_node:
                    continue
                pv = part_node['vid']
                parts.append({k: v for k, v in {
                    'name': part_node['title'],
                    'discipline': clean(cat.get(pv)),
                    'distanceKm': float(km[pv]) if clean(km.get(pv)) else None,
                    'order': int(inst['field_race_part_order_value']) if clean(inst.get('field_race_part_order_value')) else None,
                    'time': clean(inst.get('field_race_part_time_value')) and inst['field_race_part_time_value'].split(' ')[-1],
                }.items() if v is not None})
            fm['parts'] = sorted(parts, key=lambda p: p.get('order', 0))
        elif coll == 'training':
            fm['trainingDate'] = clean(tdate.get(vid))
            fm['duration'] = clean(tdur.get(vid))
            fm['purpose'] = clean(tpurp.get(vid))
            fm['discipline'] = clean(cat.get(vid))
            fm['distanceKm'] = float(km[vid]) if clean(km.get(vid)) else None
            fm['pace'] = clean(tl.get(vid, {}).get('field_pace_value'))
        fm = {k: v for k, v in fm.items() if v not in (None, [], '')}
        out = os.path.join(CONTENT, coll, slug + '.md')
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, 'w', encoding='utf-8') as f:
            f.write('---\n' + yaml.safe_dump(fm, allow_unicode=True, sort_keys=False) + '---\n\n' + md)
        counts[coll] = counts.get(coll, 0) + 1

    # Sidebar: custom menus + useful boxes
    titles = {m['menu_name']: m['title'] for m in data['menu_custom']}
    menus = {}
    for m in sorted(data['menu_links'], key=lambda m: (m['menu_name'], int(m['weight']))):
        if m['menu_name'].startswith('menu-') and m['hidden'] == '0':
            menus.setdefault(titles.get(m['menu_name'], m['menu_name']), []).append(
                {'title': m['link_title'], 'url': url_of.get(m['link_path'], m['link_path'])})
    boxes = [{'title': b['info'], 'html': fix_links(b['body']).strip()}
             for b in data['boxes'] if b['info'] in ('Challenge Routes', 'Ironman routes')]
    os.makedirs(os.path.join(ROOT, 'src', 'data'), exist_ok=True)
    with open(os.path.join(ROOT, 'src', 'data', 'sidebar.json'), 'w') as f:
        json.dump({'menus': menus, 'boxes': boxes}, f, indent=2, ensure_ascii=False)
    print(counts)


if __name__ == '__main__':
    main(sys.argv[1])
