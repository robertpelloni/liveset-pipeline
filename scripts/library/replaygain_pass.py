"""
ReplayGain tag pass v2 (Dec 11, 2026) - TAG-ONLY, no re-encode, no renames.
Repairs over v1:
- Scope follows the current library layout: Music root + ok\ (+ old\ if it
  ever reappears). v1 crashed when old\ was moved to ok\ mid-run.
- Done-set keyed by BASENAME (unique across the library) so files already
  tagged keep their done status wherever they now live.
- stdout/stderr forced to UTF-8 with errors=replace: v1 died on a
  UnicodeEncodeError printing a filename containing CJK brackets.
- Measure failures are logged per-file and never kill the run.
Reference -18.00 LUFS; album gain/peak = track (single-file albums).
"""
import csv, os, re, subprocess, sys, threading
from concurrent.futures import ThreadPoolExecutor

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

BASE = r'C:\Users\hyper\Music'
DIRS = [BASE] + [os.path.join(BASE, d) for d in ('ok', 'old')
                 if os.path.isdir(os.path.join(BASE, d))]
MANIFEST = os.path.join(BASE, '_replaygain_manifest_20261211.csv')
REF_LUFS = -18.00

sys.path.insert(0, r'C:\Users\hyper\AppData\Local\Programs\Python\Python312\Lib\site-packages')
from mutagen.id3 import ID3, TXXX, TCON, TIT2, TALB

lock = threading.Lock()
done = set()
if os.path.exists(MANIFEST):
    with open(MANIFEST, newline='', encoding='utf-8') as fh:
        for row in csv.DictReader(fh):
            if row.get('status') == 'OK':
                done.add(os.path.basename(row['file']))

mf = open(MANIFEST, 'a', newline='', encoding='utf-8')
w = csv.writer(mf)
if os.path.getsize(MANIFEST) == 0:
    w.writerow(['file', 'I_LUFS', 'peak_dB', 'peak_linear', 'track_gain_dB',
                'album_gain_dB', 'genre_fixed', 'ampfix', 'status', 'error'])
    mf.flush()

def safe_print(*args):
    try:
        print(*args, flush=True)
    except Exception:
        print(' '.join(str(a) for a in args).encode('ascii', 'replace').decode(), flush=True)

def measure(path):
    p = subprocess.run(
        ['ffmpeg', '-hide_banner', '-nostats', '-i', path,
         '-af', 'ebur128,volumedetect', '-f', 'null', '-'],
        capture_output=True, text=True, errors='replace')
    out = p.stderr
    i_vals = re.findall(r'^\s*I:\s*(-?\d+(?:\.\d+)?) LUFS', out, re.M)
    pk = re.findall(r'max_volume:\s*(-?\d+(?:\.\d+)?) dB', out)
    if not i_vals or not pk:
        raise RuntimeError('measure parse failed')
    return float(i_vals[-1]), float(pk[-1])

def process(path):
    rel = os.path.relpath(path, BASE)
    base = os.path.basename(path)
    if base in done:
        return
    genre_fixed = ''
    ampfix = ''
    try:
        I, peak_db = measure(path)
        peak_lin = min(1.0, 10 ** (peak_db / 20.0))
        gain = REF_LUFS - I
        tags = ID3(path)
        def set_rg(desc, val):
            key = 'TXXX:' + desc
            if key in tags:
                del tags[key]
            tags.add(TXXX(encoding=3, desc=desc, text=[val]))
        set_rg('replaygain_track_gain', f'{gain:+.2f} dB')
        set_rg('replaygain_track_peak', f'{peak_lin:.6f}')
        set_rg('replaygain_album_gain', f'{gain:+.2f} dB')
        set_rg('replaygain_album_peak', f'{peak_lin:.6f}')
        if 'TCON' in tags and [str(x).strip() for x in tags['TCON'].text] == ['Music']:
            tags['TCON'] = TCON(encoding=3, text=['Psytrance'])
            genre_fixed = 'Music->Psytrance'
        for frame_id in ('TIT2', 'TALB'):
            if frame_id in tags:
                txt = [str(x) for x in tags[frame_id].text]
                new = [re.sub(r'^(\d{4} - )& ', r'\1', t) for t in txt]
                if new != txt:
                    cls = TIT2 if frame_id == 'TIT2' else TALB
                    tags[frame_id] = cls(encoding=3, text=new)
                    ampfix = '& removed'
        tags.save(path, v2_version=3)
        with lock:
            w.writerow([rel, f'{I:.2f}', f'{peak_db:.1f}', f'{peak_lin:.6f}',
                        f'{gain:+.2f}', f'{gain:+.2f}', genre_fixed, ampfix, 'OK', ''])
            mf.flush()
            done.add(base)
        safe_print('OK', rel, f'I={I:.2f} gain={gain:+.2f}', genre_fixed, ampfix)
    except Exception as e:
        with lock:
            w.writerow([rel, '', '', '', '', '', genre_fixed, ampfix, 'FAIL', str(e)[:200]])
            mf.flush()
        safe_print('FAIL', rel, str(e)[:200])

files = []
for d in DIRS:
    for fn in sorted(os.listdir(d)):
        if fn.lower().endswith('.mp3'):
            files.append(os.path.join(d, fn))
safe_print(f'dirs={DIRS} total={len(files)} already_done={len(done)}')

with ThreadPoolExecutor(max_workers=2) as ex:
    list(ex.map(process, files))
safe_print('RUN COMPLETE')
