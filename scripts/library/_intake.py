"""
_intake.py - standing intake for NEW material landing in this Music library.

Established library state this intake reproduces (campaign Oct 28 - Dec 4, 2026;
naming rule Dec 1, 2026; ReplayGain pass Dec 11, 2026):

  NAMING   Filename:  Artist - YYYY - Title.ext   (year exactly once)
           Live sets: title AND album tags = "YYYY - Title (live)"
           Studio:    title AND album tags = "Title" (no year prefix;
                      year lives in filename + date tag)
           date tag = YYYY. Unknown year -> "20XX" placeholder + flagged
           in the intake log. NEVER guess a year.
  BAKE     (only for non-MP3 sources; MP3 sources are TAG-ONLY, never
           re-encoded lossy->lossy)
           decode -> highpass 25 Hz / lowpass 19 kHz -> loudnorm
           I=-18 LUFS, TP=-1 dBTP, LRA=11 -> MP3 320k CBR 44.1 kHz.
           NOTE: the original campaign's corpus global-reference 10-band EQ
           step lives in normalize_master.py (same folder). If a new source
           needs the full EQ match, run it through normalize_master.py
           instead and use this script with --no-bake for tags/RG only.
  TAGS     genre defaults to "Psytrance" when missing or "Music".
           ReplayGain TXXX tags on EVERY processed file, measured fresh:
           reference -18.00 LUFS, track_gain = -18 - I, sample peak via
           volumedetect. Single-file releases: album gain/peak = track's.

Usage (Python 3.12 on this laptop, the one with mutagen):
  python _intake.py <file-or-folder> [--kind live|studio] [--no-bake]
                    [--artist "Name"] [--year YYYY] [--title "Title"]

Every run appends to _intake_log.csv in this folder and prints a summary.
Files are processed in place (bake replaces a non-MP3 source with a same-
stem .mp3 next to it; the source is KEPT - nothing is ever deleted).
After intake, re-run _ia_bulk_upload.py's manifest step before the next
03:00 archive.org trickle if the new file should be uploaded - the
trickle is filename/manifest driven.
"""
import argparse, csv, os, re, subprocess, sys
from pathlib import Path

HERE = Path(__file__).parent
LOG = HERE / '_intake_log.csv'
REF_LUFS = -18.00

sys.path.insert(0, r'C:\Users\hyper\AppData\Local\Programs\Python\Python312\Lib\site-packages')
from mutagen.id3 import ID3, TXXX, TCON, TIT2, TALB, TPE1, TDRC
from mutagen import File as MutagenFile

AUDIO_EXTS = {'.mp3', '.m4a', '.flac', '.wav', '.ogg', '.opus'}


def probe(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries',
                          'format=duration:format_tags', '-of', 'json', str(path)],
                         capture_output=True, text=True, errors='replace').stdout
    import json
    d = json.loads(out or '{}')
    fmt = d.get('format', {})
    return float(fmt.get('duration', 0) or 0), {k.lower(): v for k, v in fmt.get('tags', {}).items()}


def measure(path):
    p = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', str(path),
                        '-af', 'ebur128,volumedetect', '-f', 'null', '-'],
                       capture_output=True, text=True, errors='replace')
    i_vals = re.findall(r'^\s*I:\s*(-?\d+(?:\.\d+)?) LUFS', p.stderr, re.M)
    pk = re.findall(r'max_volume:\s*(-?\d+(?:\.\d+)?) dB', p.stderr)
    if not i_vals or not pk:
        raise RuntimeError('loudness measure failed')
    return float(i_vals[-1]), float(pk[-1])


def bake(src: Path) -> Path:
    dst = src.with_suffix('.mp3')
    subprocess.run(['ffmpeg', '-hide_banner', '-y', '-i', str(src),
                    '-af', 'highpass=f=25,lowpass=f=19000,'
                           'loudnorm=I=-18:TP=-1.0:LRA=11',
                    '-codec:a', 'libmp3lame', '-b:a', '320k', '-ar', '44100',
                    str(dst)], check=True, capture_output=True, text=True, errors='replace')
    return dst


def parse_name(path: Path, tags):
    stem = path.stem
    m = re.match(r'^(?P<artist>.+?) - (?P<year>\d{4}|20XX) - (?P<title>.+)$', stem)
    if m:
        return m.group('artist'), m.group('year'), m.group('title')
    artist = tags.get('artist', '')
    title = tags.get('title', stem)
    date = (tags.get('date', '') or '')[:4]
    year = date if re.fullmatch(r'\d{4}', date) else '20XX'
    title = re.sub(r'^\d{4} - ', '', title)
    return artist, year, title


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('target')
    ap.add_argument('--kind', choices=['live', 'studio'], default=None)
    ap.add_argument('--no-bake', action='store_true')
    ap.add_argument('--artist', default=None)
    ap.add_argument('--year', default=None)
    ap.add_argument('--title', default=None)
    a = ap.parse_args()

    t = Path(a.target)
    files = [t] if t.is_file() else sorted(
        p for p in t.rglob('*') if p.suffix.lower() in AUDIO_EXTS)
    newlog = not LOG.exists()
    lf = open(LOG, 'a', newline='', encoding='utf-8')
    w = csv.writer(lf)
    if newlog:
        w.writerow(['file', 'kind', 'year', 'baked', 'I_LUFS', 'track_gain_dB', 'status', 'notes'])

    for f in files:
        notes = []
        try:
            dur, tags = probe(f)
            artist, year, title = parse_name(f, tags)
            if a.artist: artist = a.artist
            if a.year: year = a.year
            if a.title: title = a.title
            kind = a.kind or ('live' if '(live)' in f.name.lower() or '(live)' in title.lower()
                              else 'studio')
            if year == '20XX':
                notes.append('YEAR UNKNOWN - 20XX placeholder, verify manually')
            work = f
            baked = 'no'
            if f.suffix.lower() != '.mp3' and not a.no_bake:
                work = bake(f)
                baked = 'yes (source kept)'
            # Canonical filename (only rename the file intake just created or
            # a file whose name is not already canonical)
            if kind == 'live' and '(live)' not in title:
                title += ' (live)'
            canon = work.parent / f'{artist} - {year} - {title}.mp3'
            if work != canon and work.suffix.lower() == '.mp3':
                if canon.exists():
                    notes.append(f'canonical name already exists: {canon.name} - left in place')
                else:
                    work = work.rename(canon)
            tag_title = f'{year} - {title}' if kind == 'live' else title
            I, peak_db = measure(work)
            peak_lin = min(1.0, 10 ** (peak_db / 20.0))
            gain = REF_LUFS - I
            id3 = ID3(str(work)) if os.path.exists(work) else ID3()
            def setf(frame):
                if frame.FrameID in id3:
                    del id3[frame.FrameID]
                id3.add(frame)
            setf(TPE1(encoding=3, text=[artist]))
            setf(TIT2(encoding=3, text=[tag_title]))
            setf(TALB(encoding=3, text=[tag_title]))
            if year != '20XX':
                setf(TDRC(encoding=3, text=[year]))
            cur_genre = (tags.get('genre') or '').strip()
            if cur_genre in ('', 'Music'):
                setf(TCON(encoding=3, text=['Psytrance']))
            for desc, val in (('replaygain_track_gain', f'{gain:+.2f} dB'),
                              ('replaygain_track_peak', f'{peak_lin:.6f}'),
                              ('replaygain_album_gain', f'{gain:+.2f} dB'),
                              ('replaygain_album_peak', f'{peak_lin:.6f}')):
                key = 'TXXX:' + desc
                if key in id3:
                    del id3[key]
                id3.add(TXXX(encoding=3, desc=desc, text=[val]))
            id3.save(str(work), v2_version=3)
            w.writerow([work.name, kind, year, baked, f'{I:.2f}', f'{gain:+.2f}',
                        'OK', '; '.join(notes)])
            lf.flush()
            print('OK', work.name, f'kind={kind} I={I:.2f} gain={gain:+.2f}', '; '.join(notes))
        except Exception as e:
            w.writerow([f.name, '', '', '', '', '', 'FAIL', str(e)[:200]])
            lf.flush()
            print('FAIL', f.name, str(e)[:200])
    lf.close()
    print('INTAKE COMPLETE - log:', LOG)


if __name__ == '__main__':
    main()
