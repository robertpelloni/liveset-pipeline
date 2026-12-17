"""Bulk tag writer (Dec 16, 2026): same protocol as the verified sample -
backup -> staged copy test -> write original -> verify. Fill/merge only.
Checkpointed via tag_results.csv; skips files already carrying a tracklist;
stops if C: free drops under 3 GB (backup relocation decision point)."""
import csv, json, os, shutil, subprocess, sys
from mutagen.id3 import ID3, USLT, COMM, CHAP, CTOC, TIT2

FFPROBE = r'C:\ProgramData\chocolatey\bin\ffprobe.exe'
MUSIC = r'C:\Users\hyper\Music'
BASE = os.path.join(MUSIC, '_tracklist_harvest')
BACKUP = os.path.join(MUSIC, '_tracklist_backups')
STAGE = os.path.join(MUSIC, '_tracklist_stage')
os.makedirs(BACKUP, exist_ok=True)
os.makedirs(STAGE, exist_ok=True)
payload = json.load(open(os.path.join(BASE, 'tag_payload_bulk.json'), encoding='utf-8'))
RESULTS = os.path.join(BASE, 'tag_results.csv')
done = set()
if os.path.exists(RESULTS):
    for row in csv.DictReader(open(RESULTS, encoding='utf-8')):
        if row['status'].startswith('WRITTEN'):
            done.add(row['file'])
rf = open(RESULTS, 'a', newline='', encoding='utf-8')
w = csv.writer(rf)
if not done:
    w.writerow(['file', 'status', 'tracks', 'detail'])


def probe_dur(path):
    r = subprocess.run([FFPROBE, '-v', 'error', '-show_entries', 'format=duration',
                        '-of', 'csv=p=0', path], capture_output=True, text=True, timeout=120)
    return float(r.stdout.strip())


def probe_chapters(path):
    r = subprocess.run([FFPROBE, '-v', 'error', '-show_chapters', '-of', 'json', path],
                       capture_output=True, text=True, timeout=120)
    try:
        return len(json.loads(r.stdout).get('chapters', []))
    except Exception:
        return -1


def tag_text(entry):
    lines = [f"Tracklist (source: {entry['source']}; {entry['url']})", '']
    lines += [f"{t['ts']} {t['title']}" for t in entry['tracks']]
    return '\n'.join(lines)


def write_tags(path, entry, dur, chapters=True):
    tags = ID3(path)
    text = tag_text(entry)
    if not any(isinstance(f, USLT) and f.text.strip() for f in tags.getall('USLT')):
        tags.add(USLT(encoding=3, lang='eng', desc='Tracklist', text=text))
    if not any(f.desc == 'Tracklist' for f in tags.getall('COMM')):
        tags.add(COMM(encoding=3, lang='eng', desc='Tracklist', text=[text]))
    if not chapters:
        tags.save(path, v2_version=3)
        return
    # Chapters must be monotonic for players/ffmpeg: build them from the
    # tracks sorted by start (the published text order is preserved as-is in
    # USLT/COMM). Dedupe identical starts, ends from the next start. Tracks
    # starting at/past the file's end (source-list typos) can't be chapters -
    # they stay in the text frames only.
    dur_ms = int(dur * 1000)
    tracks = sorted((t for t in entry['tracks'] if t['t_sec'] * 1000 < dur_ms),
                    key=lambda t: t['t_sec'])
    tracks = [t for i, t in enumerate(tracks) if i == 0 or t['t_sec'] != tracks[i - 1]['t_sec']]
    ids = []
    for i, t in enumerate(tracks):
        cid = f'chp{i}'
        ids.append(cid)
        end = tracks[i + 1]['t_sec'] * 1000 if i + 1 < len(tracks) else int(dur * 1000)
        tags.add(CHAP(element_id=cid, start_time=t['t_sec'] * 1000, end_time=end,
                      sub_frames=[TIT2(encoding=3, text=t['title'])]))
    tags.add(CTOC(element_id='toc', flags=3, child_element_ids=ids))
    tags.save(path, v2_version=3)


def expected_chapters(entry, dur):
    dur_ms = int(dur * 1000)
    ts = sorted(t['t_sec'] for t in entry['tracks'] if t['t_sec'] * 1000 < dur_ms)
    return len([s for i, s in enumerate(ts) if i == 0 or s != ts[i - 1]])


def readback(path):
    tags = ID3(path)
    uslt = tags.getall('USLT')
    return {'uslt_lines': len(uslt[0].text.splitlines()) if uslt else 0,
            'comm_tl': any(f.desc == 'Tracklist' for f in tags.getall('COMM')),
            'comm_url': any(f.desc == '' for f in tags.getall('COMM')),
            'chap': len(tags.getall('CHAP')), 'ctoc': bool(tags.getall('CTOC')),
            'rg': bool(tags.getall('TXXX:replaygain_track_gain'))}


n_ok = n_skip = n_fail = 0
for path, entry in payload.items():
    name = os.path.basename(path)
    if path in done:
        n_skip += 1
        continue
    try:
        pre = readback(path)
        if pre['chap'] or pre['uslt_lines']:
            w.writerow([path, 'SKIP_ALREADY', pre['chap'], '']); rf.flush()
            n_skip += 1
            print(f'SKIP already tagged: {name[:60]}', flush=True)
            continue
        if shutil.disk_usage('C:\\').free < 3e9:
            w.writerow([path, 'STOP_LOW_DISK', '', '']); rf.flush()
            print('STOP: C: free under 3 GB - backup relocation needed', flush=True)
            break
        dur = probe_dur(path)
        bak = os.path.join(BACKUP, name)
        if not os.path.exists(bak):
            shutil.copy2(path, bak)
        assert os.path.getsize(bak) == os.path.getsize(path), 'backup size mismatch'
        stage = os.path.join(STAGE, name)
        shutil.copy2(path, stage)
        os.chmod(stage, 0o666)  # some originals carry read-only; stage must be writable
        write_tags(stage, entry, dur)
        rb = readback(stage)
        exp = expected_chapters(entry, dur)
        assert rb['uslt_lines'] >= len(entry['tracks']) and rb['comm_tl'] and \
            rb['chap'] == exp and rb['ctoc'] and rb['rg'], f'copy readback bad: {rb} exp_chap={exp}'
        assert probe_chapters(stage) == exp, 'ffprobe chapter count mismatch on copy'
        write_tags(path, entry, dur)
        rb2 = readback(path)
        dur2 = probe_dur(path)
        assert rb2['chap'] == exp and rb2['rg'] and abs(dur2 - dur) < 0.6, \
            f'original verify bad: {rb2} dur {dur}->{dur2}'
        assert probe_chapters(path) == exp, 'ffprobe chapters mismatch on original'
        try:
            os.remove(stage)
        except OSError:
            pass
        vd = entry.get('video_duration_sec')
        w.writerow([path, 'WRITTEN_VERIFIED', len(entry['tracks']),
                    f"chapters={exp}; dur_delta_vs_video={dur - vd:.1f}s" if vd else f'chapters={exp}'])
        rf.flush()
        n_ok += 1
        print(f'OK ({n_ok}) {name[:60]} tracks={len(entry["tracks"])}', flush=True)
    except Exception as e:
        w.writerow([path, 'FAIL', '', str(e)[:160]]); rf.flush()
        n_fail += 1
        print(f'FAIL {name[:60]}: {str(e)[:130]}', flush=True)
print(f'TAG_BULK_DONE written={n_ok} skipped={n_skip} failed={n_fail}', flush=True)

# --- text-only completion for files that already carry chapters ---
tpath = os.path.join(BASE, 'tag_payload_textonly.json')
if os.path.exists(tpath):
    text_only = json.load(open(tpath, encoding='utf-8'))
    t_ok = t_fail = 0
    for path, entry in text_only.items():
        name = os.path.basename(path)
        if path in done:
            continue
        try:
            pre = readback(path)
            if pre['uslt_lines']:
                continue
            if shutil.disk_usage('C:\\').free < 3e9:
                print('STOP (text-only): C: free under 3 GB', flush=True)
                break
            dur = probe_dur(path)
            bak = os.path.join(BACKUP, name)
            if not os.path.exists(bak):
                shutil.copy2(path, bak)
            assert os.path.getsize(bak) == os.path.getsize(path)
            stage = os.path.join(STAGE, name)
            shutil.copy2(path, stage)
            os.chmod(stage, 0o666)
            write_tags(stage, entry, dur, chapters=False)
            rb = readback(stage)
            assert rb['uslt_lines'] >= len(entry['tracks']) and rb['comm_tl'] and \
                rb['chap'] == pre['chap'] and rb['rg'], f'text-only copy readback bad: {rb} vs pre {pre}'
            write_tags(path, entry, dur, chapters=False)
            rb2 = readback(path)
            assert rb2['uslt_lines'] >= len(entry['tracks']) and rb2['chap'] == pre['chap'], 'text-only verify bad'
            try:
                os.remove(stage)
            except OSError:
                pass
            w.writerow([path, 'WRITTEN_TEXTONLY', len(entry['tracks']), 'chapters pre-existing, untouched'])
            rf.flush()
            t_ok += 1
            print(f'TEXTONLY OK {name[:60]} tracks={len(entry["tracks"])}', flush=True)
        except Exception as e:
            w.writerow([path, 'FAIL_TEXTONLY', '', str(e)[:160]]); rf.flush()
            t_fail += 1
            print(f'TEXTONLY FAIL {name[:60]}: {str(e)[:130]}', flush=True)
    print(f'TEXTONLY_DONE written={t_ok} failed={t_fail}', flush=True)
rf.close()
