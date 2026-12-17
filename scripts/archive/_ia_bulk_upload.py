"""Bulk upload Bob's Psytrance Collection to archive.org from _archive_manifest_20261201.csv.
Live items first, then studio. Idempotent: skips items that already contain the MP3.
Log: _ia_upload_20261202.log | Results appended: _ia_upload_results_20261202.csv
"""
import os, sys, csv, time, argparse
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from internetarchive import upload, get_item

_ap = argparse.ArgumentParser()
_ap.add_argument("--limit", type=int, default=0, help="stop after N newly uploaded items (0 = unlimited)")
_ap.add_argument("--interval", type=int, default=900, help="seconds between items (default 900 = gentle trickle)")
ARGS = _ap.parse_args()

BASE = r"C:\Users\hyper\Music"
MANIFEST = os.path.join(BASE, "_archive_manifest_20261201.csv")
LOG = os.path.join(BASE, "_ia_upload_20261202.log")
OUT = os.path.join(BASE, "_ia_upload_results_20261202.csv")

def log(m):
    line = f"[ia] {m}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f: f.write(line + "\n")

def description(row):
    kind_line = ("Live set / festival recording." if row["kind"] == "live"
                 else "Studio release (full album/EP).")
    return f"""Bob's Psytrance Collection

{row['title']}
{kind_line}

PROVENANCE
The audio was taken from publicly posted full albums, live sets and DJ sets gathered into the curator's local collection (downloaded with yt-dlp where a platform upload was identified, or extracted from M4A video files in the curator's Videos/Music library), as part of a library-wide collection and normalization project carried out in November-December 2026.

EXACTLY WHAT WAS DONE TO THIS FILE
1. Audio decoded from the source video/audio file.
2. Filtered: high-pass at 25 Hz and low-pass at 19,000 Hz.
3. Global-reference EQ: a smooth 10-band correction (ffmpeg firequalizer, maximum +/-6 dB) toward the median spectrum computed across the library in a 399-track spectral survey, so all tracks share one tonal reference.
4. Two-pass loudness normalization (EBU R128 loudnorm): integrated loudness -18.0 LUFS, true-peak ceiling -1.0 dBTP, loudness range 11 LU.
5. Encoded as MP3, constant bitrate 320 kbps.
6. ID3 tags normalized: artist / album / title / year standardized (live sets carry a year prefix in album and title); filename follows Artist - Year - Title.
No edits were made to the musical content, track order, speed, or pitch.

RIGHTS
All rights in the underlying recordings belong to the artists and their labels. This item is shared for listening and preservation; rights holders may request removal through archive.org."""

with open(MANIFEST, encoding="utf-8") as f:
    rows = list(csv.DictReader(f))
rows.sort(key=lambda r: (0 if r["kind"] == "live" else 1, r["title"].lower()))
log(f"bulk upload queue: {len(rows)} items (live first)")

done_ids = set()
if os.path.exists(OUT):
    with open(OUT, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("result") == "OK": done_ids.add(r["identifier"])
if done_ids: log(f"resume: skipping {len(done_ids)} already uploaded")

results = []
ok = skip = fail = 0
for i, row in enumerate(rows, 1):
    ident = row["identifier"]
    if ident in done_ids:
        skip += 1; continue
    fpath = row["file"]
    result = {"identifier": ident, "file": fpath, "result": "", "url": f"https://archive.org/details/{ident}"}
    try:
        if not os.path.exists(fpath):
            raise FileNotFoundError(fpath)
        item = get_item(ident)
        have = {f["name"] for f in item.files} if item.exists else set()
        if os.path.basename(fpath) in have:
            result["result"] = "OK"; ok += 1; skip += 1
            log(f"{i}/{len(rows)} SKIP exists {ident}")
            results.append(result)
            with open(OUT, "a", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=["identifier", "file", "result", "url"])
                if f.tell() == 0: w.writeheader()
                w.writerow(result)
            continue
        meta = {"title": row["title"], "creator": row["creator"], "date": row["date"],
                "mediatype": "audio", "collection": "opensource_audio",
                "subject": row["subjects"], "description": description(row), "language": "eng"}
        try:
            r = upload(ident, files=[fpath], metadata=meta, retries=3, verbose=False)
        except Exception as e1:
            if "reduce your request rate" in str(e1) or "spam" in str(e1).lower():
                log(f"rate-limit hit on {ident}; backing off 30 minutes then retrying once")
                time.sleep(1800)
                try:
                    r = upload(ident, files=[fpath], metadata=meta, retries=3, verbose=False)
                except Exception as e2:
                    result["result"] = f"FAIL RATELIMIT: {e2}"; fail += 1
                    log(f"{i}/{len(rows)} FAIL-RATELIMIT {ident} :: provider still rate-limiting, STOPPING run (resume next scheduled run)")
                    results.append(result)
                    with open(OUT, "a", newline="", encoding="utf-8") as f:
                        w = csv.DictWriter(f, fieldnames=["identifier", "file", "result", "url"])
                        if f.tell() == 0: w.writeheader()
                        w.writerow(result)
                    log(f"STOPPED EARLY. ok={ok} skip={skip} fail={fail}")
                    sys.exit(2)
            else:
                raise
        codes = [x.status_code for x in r]
        if codes and all(c < 400 for c in codes):
            result["result"] = "OK"; ok += 1
            log(f"{i}/{len(rows)} OK {ident} {codes}")
        else:
            result["result"] = f"FAIL codes {codes}"; fail += 1
            log(f"{i}/{len(rows)} FAIL {ident} {codes}")
    except Exception as e:
        result["result"] = f"FAIL {type(e).__name__}: {e}"; fail += 1
        log(f"{i}/{len(rows)} FAIL {ident} :: {result['result']}")
    results.append(result)
    time.sleep(ARGS.interval)  # stay well under archive.org request-rate heuristics
    with open(OUT, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["identifier", "file", "result", "url"])
        if f.tell() == 0: w.writeheader()
        w.writerow(result)
    if ARGS.limit and ok >= ARGS.limit:
        log(f"reached --limit {ARGS.limit} (ok={ok}); stopping this run - next scheduled run continues")
        break

log(f"DONE. ok={ok} skip={skip} fail={fail}")
