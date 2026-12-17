"""Stage 2b (Dec 16): for files with NO source URL anywhere, search YouTube
by the set's name and accept a candidate ONLY on duration match (+-max(20s,3%))
plus artist-token presence. Produces search_matches.json for the builder."""
import json, os, re, subprocess, time

PY = r'C:\Users\hyper\AppData\Local\Programs\Python\Python312\python.exe'
LIB = r'C:\Users\hyper\Music\_ytdlp_lib'
BASE = r'C:\Users\hyper\Music\_tracklist_harvest'
FFPROBE = r'C:\ProgramData\chocolatey\bin\ffprobe.exe'
env = dict(os.environ, PYTHONPATH=LIB, PYTHONIOENCODING='utf-8')
url_map = json.load(open(os.path.join(BASE, 'url_map.json'), encoding='utf-8'))
targets = json.load(open(os.path.join(BASE, 'harvest_targets.json'), encoding='utf-8'))
todo = [r for r in url_map if not r['video_id'] and r['file'] not in targets]
print(f'search todo: {len(todo)}', flush=True)


def mp3_dur(p):
    r = subprocess.run([FFPROBE, '-v', 'error', '-show_entries', 'format=duration',
                        '-of', 'csv=p=0', p], capture_output=True, text=True, timeout=120)
    return float(r.stdout.strip())


out = {}
for i, rec in enumerate(todo):
    f = rec['file']
    stem = os.path.basename(f).rsplit('.', 1)[0]
    query = re.sub(r'\s+', ' ', stem.replace('(live)', '')).strip()
    artist = stem.split(' - ')[0].lower()
    try:
        dur = mp3_dur(f)
        r = subprocess.run([PY, '-m', 'yt_dlp', f'ytsearch4:{query}',
                            '--skip-download', '--dump-single-json'],
                           capture_output=True, text=True, timeout=420, env=env)
        info = json.loads(r.stdout)
        best = None
        for e in info.get('entries') or []:
            vd = e.get('duration')
            if not vd:
                continue
            tol = max(20, dur * 0.03)
            title = (e.get('title') or '').lower()
            if abs(vd - dur) <= tol and artist.split()[0] in title:
                if best is None or abs(vd - dur) < abs(best['duration'] - dur):
                    best = e
        if best:
            out[f] = {'video_id': best['id'], 'video_duration': best['duration'],
                      'mp3_duration': dur, 'title': best.get('title')}
            print(f'[{i+1}/{len(todo)}] MATCH {best["id"]} d={best["duration"]} vs mp3 {dur:.0f} :: {stem[:55]}', flush=True)
        else:
            print(f'[{i+1}/{len(todo)}] no match :: {stem[:55]}', flush=True)
    except Exception as e:
        print(f'[{i+1}/{len(todo)}] ERROR {str(e)[:110]} :: {stem[:55]}', flush=True)
    time.sleep(1)
json.dump(out, open(os.path.join(BASE, 'search_matches.json'), 'w', encoding='utf-8'), indent=1)
print(f'SEARCH_DONE matched={len(out)} of {len(todo)}', flush=True)
