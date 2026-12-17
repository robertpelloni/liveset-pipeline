"""Bulk records builder (Dec 16, 2026): join url_map + targets + raw harvests
+ existing-tag extracts -> tracklists.jsonl (all 265) + tag_payload_bulk.json.
Parser v2 (leading / trailing / numbered timestamps) as validated in sample."""
import json, os, re

BASE = '/home/hatch/workspace/music-laptop/tracklists'
RAW = os.path.join(BASE, 'raw_all')
LEAD = re.compile(r'^\s*[\[(]?\s*(?:\d{1,2}[.)]\s*)?(\d{1,2}:\d{2}(?::\d{2})?)[\])]?\s*(?:min\s*)?[-–—:.)\]]*\s+(.*\S)\s*$')
TRAIL_TS = re.compile(r'[\[(]?(\d{1,2}:\d{2}:\d{2}|\d{1,2}:\d{2})[\])]?\s*$')
NUM = re.compile(r'^\s*\d{1,2}[.)]\s*')


def to_sec(ts):
    p = [int(x) for x in ts.split(':')]
    return p[0] * 3600 + p[1] * 60 + p[2] if len(p) == 3 else p[0] * 60 + p[1]


def fmt(sec):
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f'{h}:{m:02d}:{s:02d}' if h else f'{m}:{s:02d}'


def parse(text):
    out = []
    for ln in (text or '').replace('\r', '').splitlines():
        ln = ln.strip()
        if not ln or ln.lower().startswith(('http', 'www', 'tracklist')):
            continue
        m = LEAD.match(ln)
        if m and len(m.group(2)) >= 3:
            out.append((to_sec(m.group(1)), NUM.sub('', m.group(2))))
            continue
        m = TRAIL_TS.search(ln)
        if m:
            before = ln[:m.start()].rstrip().rstrip('[').rstrip()
            title = NUM.sub('', before).strip()
            if len(title) >= 3:
                out.append((to_sec(m.group(1)), title))
    if len(out) >= 3 and all(out[i][0] <= out[i + 1][0] for i in range(len(out) - 1)):
        return out
    return out if len(out) >= 3 else []


def best_from(rec):
    cands = [('description', parse(rec.get('description') or ''))]
    for c in rec.get('comments') or []:
        tl = parse(c.get('text') or '')
        if tl:
            kind = 'pinned comment' if c.get('is_pinned') else 'top comment'
            cands.append((f"{kind} by {c.get('author')}", tl))
    cands.sort(key=lambda x: -len(x[1]))
    return cands[0] if cands and cands[0][1] else (None, [])


url_map = json.load(open(os.path.join(BASE, 'url_map.json')))
targets = json.load(open(os.path.join(BASE, 'harvest_targets.json')))
_sm_path = os.path.join(BASE, 'search_matches.json')
if os.path.exists(_sm_path):
    for f, m in json.load(open(_sm_path)).items():
        if f not in targets:
            targets[f] = {'video_id': m['video_id'], 'id_source': 'search_match'}
existing = json.load(open(os.path.join(BASE, 'existing_tracks.json')))
prev = {}
_sample_payload = json.load(open(os.path.join(BASE, 'tag_payload.json')))
for f, e in _sample_payload.items():
    prev[f] = {'file': f, 'youtube_url': e['url'], 'video_title': None,
               'video_duration_sec': None, 'tracklist_source': e['source'],
               'tracks': e['tracks']}
SAMPLE_FILES = set(prev)

records, payload, text_only = [], {}, {}
stats = {}
for rec in url_map:
    f = rec['file']
    out = {'file': f, 'youtube_url': rec['url'], 'video_title': None,
           'video_duration_sec': None, 'tracklist_source': None, 'tracks': [],
           'status': None}
    if f in SAMPLE_FILES:
        out.update(prev[f]); out['status'] = 'tagged_sample'
    elif rec['has_tracklist'] and f in existing:
        ex = existing[f]
        out['tracks'] = [{'t_sec': t['t_sec'], 'ts': fmt(t['t_sec']), 'title': t['title']}
                         for t in ex['chap_tracks']]
        out['tracklist_source'] = 'already in file tags (chapters)'
        out['status'] = 'already_in_tags'
        if f in targets:
            out['youtube_url'] = f"https://www.youtube.com/watch?v={targets[f]['video_id']}"
        if out['tracks'] and not ex.get('uslt_present'):
            text_only[f] = {'tracks': out['tracks'],
                            'source': 'chapters already in file tags',
                            'url': out['youtube_url'] or '',
                            'video_duration_sec': None}
    elif f in targets:
        vid = targets[f]['video_id']
        out['youtube_url'] = f'https://www.youtube.com/watch?v={vid}'
        raw_p = os.path.join(RAW, f'raw_{vid}.json')
        err_p = os.path.join(RAW, f'err_{vid}.txt')
        if os.path.exists(raw_p):
            raw = json.load(open(raw_p))
            out['video_title'] = raw.get('title')
            out['video_duration_sec'] = raw.get('duration')
            src, tl = best_from(raw)
            if tl:
                out['tracklist_source'] = src
                out['tracks'] = [{'t_sec': s, 'ts': fmt(s), 'title': t} for s, t in tl]
                out['status'] = 'harvested_search_matched' if targets[f].get('id_source') == 'search_match' else 'harvested'
                payload[f] = {'tracks': out['tracks'], 'source': src,
                              'url': out['youtube_url'],
                              'video_duration_sec': raw.get('duration')}
            else:
                out['status'] = 'none_found'
        elif os.path.exists(err_p):
            out['status'] = 'video_unavailable'
        else:
            out['status'] = 'harvest_missing'
    else:
        out['status'] = 'no_source_url'
    stats[out['status']] = stats.get(out['status'], 0) + 1
    records.append(out)

with open(os.path.join(BASE, 'tracklists.jsonl'), 'w') as fh:
    for r in records:
        fh.write(json.dumps(r, ensure_ascii=False) + '\n')
json.dump(payload, open(os.path.join(BASE, 'tag_payload_bulk.json'), 'w'), indent=1, ensure_ascii=False)
json.dump(text_only, open(os.path.join(BASE, 'tag_payload_textonly.json'), 'w'), indent=1, ensure_ascii=False)
print('records:', len(records), 'payload files:', len(payload), 'text_only:', len(text_only))
print('stats:', json.dumps(stats, indent=1))
print('BUILD_DONE')
