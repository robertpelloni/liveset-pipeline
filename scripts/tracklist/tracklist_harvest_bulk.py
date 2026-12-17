"""Bulk harvest (Dec 16): for each unique target video, pull description +
top comments via the vendored yt-dlp; save compact raw JSON per video.
Checkpointed (skips existing), resumable, gentle pacing."""
import json, os, subprocess, sys, time

PY = r'C:\Users\hyper\AppData\Local\Programs\Python\Python312\python.exe'
LIB = r'C:\Users\hyper\Music\_ytdlp_lib'
BASE = r'C:\Users\hyper\Music\_tracklist_harvest'
RAW = os.path.join(BASE, 'raw')
os.makedirs(RAW, exist_ok=True)
env = dict(os.environ, PYTHONPATH=LIB, PYTHONIOENCODING='utf-8')
targets = json.load(open(os.path.join(BASE, 'harvest_targets.json'), encoding='utf-8'))
vids = sorted({v['video_id'] for v in targets.values()})
print(f'unique videos: {len(vids)}', flush=True)
ok = skip = fail = 0
for i, vid in enumerate(vids):
    dst = os.path.join(RAW, f'raw_{vid}.json')
    err_dst = os.path.join(RAW, f'err_{vid}.txt')
    if os.path.exists(dst):
        skip += 1
        continue
    url = f'https://www.youtube.com/watch?v={vid}'
    try:
        r = subprocess.run([PY, '-m', 'yt_dlp', '--skip-download', '--write-comments',
                            '--extractor-args', 'youtube:max_comments=80,all,top;comment_sort=top',
                            '--dump-single-json', url],
                           capture_output=True, text=True, timeout=420, env=env)
        if r.returncode != 0:
            raise RuntimeError((r.stderr or '')[-240:])
        info = json.loads(r.stdout)
        keep = {'id': info.get('id'), 'title': info.get('title'), 'uploader': info.get('uploader'),
                'duration': info.get('duration'), 'description': info.get('description'),
                'comments': [{'author': c.get('author'), 'text': c.get('text'),
                              'like_count': c.get('like_count'), 'is_pinned': c.get('is_pinned')}
                             for c in (info.get('comments') or [])]}
        json.dump(keep, open(dst, 'w', encoding='utf-8'), indent=1)
        ok += 1
        print(f'[{i+1}/{len(vids)}] OK {vid} comments={len(keep["comments"])}', flush=True)
    except Exception as e:
        fail += 1
        open(err_dst, 'w', encoding='utf-8').write(str(e)[-400:])
        print(f'[{i+1}/{len(vids)}] FAIL {vid}: {str(e)[:130]}', flush=True)
    time.sleep(2)
print(f'HARVEST_BULK_DONE ok={ok} skip={skip} fail={fail}', flush=True)
