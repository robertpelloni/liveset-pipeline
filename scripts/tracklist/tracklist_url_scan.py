"""Bulk stage 1 (Dec 16): read each live MP3's COMM desc='' for its source
YouTube URL; note existing tracklist frames; total the sizes (backup sizing)."""
import csv, json, os, re
from mutagen.id3 import ID3

MUSIC = r'C:\Users\hyper\Music'
rows = list(csv.DictReader(open(os.path.join(MUSIC, '_live_rows_20261216.csv'), encoding='utf-8')))
URLRE = re.compile(r'youtube\.com/watch\?v=([\w-]{11})')
out = []
total = 0
for r in rows:
    p = r['file']
    rec = {'file': p, 'identifier': r['identifier'], 'video_id': None, 'url': None,
           'has_tracklist': False, 'size': 0, 'error': None}
    try:
        rec['size'] = os.path.getsize(p)
        total += rec['size']
        tags = ID3(p)
        for f in tags.getall('COMM'):
            if f.desc == '':
                m = URLRE.search(' '.join(str(x) for x in f.text))
                if m:
                    rec['video_id'] = m.group(1)
                    rec['url'] = f'https://www.youtube.com/watch?v={m.group(1)}'
        rec['has_tracklist'] = bool(tags.getall('CHAP')) or \
            any(f.desc == 'Tracklist' for f in tags.getall('COMM')) or bool(tags.getall('USLT'))
    except Exception as e:
        rec['error'] = str(e)[:120]
    out.append(rec)
dst = os.path.join(MUSIC, '_tracklist_harvest', 'url_map.json')
json.dump(out, open(dst, 'w', encoding='utf-8'), indent=1)
have = sum(1 for r in out if r['video_id'])
done = sum(1 for r in out if r['has_tracklist'])
print(f'files={len(out)} with_url={have} already_tagged={done} errors={sum(1 for r in out if r["error"])}')
print(f'total_live_bytes={total} = {total/1e9:.1f} GB; free_C={shutil_free:.1f} GB' if False else
      f'total_live_bytes={total} = {total/1e9:.1f} GB')
import shutil
print(f'free_C_GB={shutil.disk_usage("C:\\\\").free/1e9:.1f}')
print('URL_SCAN_DONE')
