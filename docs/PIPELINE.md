# The pipeline, stage by stage

Formalized Dec 17, 2026. This is the process as actually run on the
laptop library (C:\Users\hyper\Music) during Oct–Dec 2026. Any lane can
run it from this document plus the scripts.

## Stage 0 — Library standard (already applied; do not redo)

- Bake chain (historical, for NEW non-MP3 material only): high-pass
  25 Hz / low-pass 19 kHz; 10-band global-reference EQ ±6 dB; two-pass
  loudnorm −18 LUFS / −1 dBTP / LRA 11; MP3 VBR q0 via libmp3lame
  (note: `-b:a 320k` + `-q:a 0` together yield VBR q0, not 320k CBR);
  ID3v2.3 via mutagen. Existing MP3s are never re-baked.
- Naming: filename `Artist - YYYY - Title.ext`; liveset album/title
  tags `YYYY - Title (live)`; studio tags carry no year prefix; year
  lives in the filename and the date tag.
- Every file carries its source YouTube URL in a COMM frame (desc='')
  from the fall download pipeline. That frame is provenance — never
  modified by any later stage.

## Stage 1 — Intake

`scripts/library/_intake.py` — bakes non-MP3 sources to the standard,
tags MP3 sources only, flags unknown years as `20XX` (never guessed).
New arrivals from the YouTube gap list enter here, then flow through
Stages 3 and 6 like everything else.

## Stage 2 — ReplayGain

`scripts/library/replaygain_pass.py` — full-library track-gain pass;
a run is only "done" after a full re-scan verifies every file
(549/549 in the Dec 11–12 runs 1 and 2, identical stats).

## Stage 3 — Tracklist harvest + tag write

Scripts in `scripts/tracklist/`, run on the LAPTOP (its residential IP
passes YouTube where datacenter IPs get bot-walled; yt-dlp is vendored
at `Music\_ytdlp_lib`, used via PYTHONPATH with Python 3.12):

1. `tracklist_url_scan.py` — read each file's COMM source URL; build
   the target list (265 songs). Files without a tag URL fall back to
   the fall download records; still-unmatched files go to step 4.
2. `tracklist_harvest_bulk.py` — yt-dlp fetch of description + top
   comments per video; raw JSON kept per video (checkpointed, resumable).
3. `tracklist_search_match.py` — for no-source files: YouTube search by
   set name, candidate accepted ONLY on duration match
   (±max(20s, 3%)) plus artist token in the video title.
4. `tracklist_build_bulk.py` — parse tracklists (leading/trailing/
   bracketed timestamps, `00:00min` suffixes, numbered lists) into
   `data/tracklists.jsonl` + a tag payload. Statuses: harvested,
   harvested_search_matched, tagged_sample, already_in_tags,
   none_found, no_source_url. Every file gets a record either way.
5. `tracklist_tag_write_bulk.py` — the write, under the write protocol
   (docs/PROTOCOLS.md): USLT (desc 'Tracklist') + COMM (desc
   'Tracklist') + CHAP/CTOC chapters, fill/merge only, copy-test first,
   backup before write, ffprobe read-back after. Checkpoint CSV makes
   re-runs skip verified files.
   - Chapters are built from tracks sorted by start time (published
     text order is preserved verbatim in USLT/COMM); tracks starting
     at/past the file's end stay in the text but cannot be chapters.
   - Dec 16 result: 84/265 songs carry tracklists (1,410 tracks);
     83 written+verified, 1 pending a file lock (Ajja & Tanina —
     see curation/STATE.md era notes; retry script exists).

## Stage 4 — Song-ID (fingerprinting other recordings)

Scripts in `scripts/songid/`. For OBS segments / memos (NOT livesets —
those use Stage 3 ground truth):

- Extract 25s windows on the source machine (ffmpeg, 16 kHz mono):
  midpoint, +60s, −60s (extract_*.ps1 patterns).
- Fingerprint with `probe_run.py` (shazamio through the egress proxy),
  **one file per process** — a batched run silently returned no-match
  for every file once (Dec 16); known hits are used as canaries.
- Resolution: probe majority wins; outvoted lone hits are recorded as
  rejected probes, never dropped silently; different winners at
  different probe positions = in-segment transition; consecutive
  same-track segments merge into spans.
- Dec 16 result: 43 OBS segments → 34 identified, 27 unique tracks,
  9 honest misses (report: songid/BULK-REPORT-2026-12-16.md in the
  working workspace).

## Stage 5 — Curation

See `curation/FRAMEWORK.md` and `curation/STATE.md`. Signals (record
only, never machine taste): Robert's Dec 11 root/ok\ sort, collection
depth per artist, singled-out items, chapter navigability, actual room
playback (Stage 4 output), Suno iteration depth (out of scope since
the Dec 17 narrowing — livesets only). Tiers: C candidates →
B shortlist → A only by Robert's ear picks, delivered as ruling
batches of ~20.

## Stage 6 — Archive.org preservation

`scripts/archive/_ia_bulk_upload.py` driven by the manifest
(`_archive_manifest_20261201.csv` on the laptop; 448 rows) and the
results file (authoritative for what's uploaded). Daily trickle task:
10 uploads at 900s intervals, with rate-limit backoff (30 min, one
retry, then stop — as designed). No already-uploaded item is ever
deleted on scope changes.

**Re-upload pass** (sequenced, after tag writes + Robert's file moves):
hash-compare library files against their archive items; replace only
changed files inside their existing items; re-sync the manifest to
current paths. The 83 tracklist-written files are the current
re-upload set.

## Stage 7 — Gap analysis (recurring)

- OK\ promotion: score the set-aside shelf on the curation signals;
  shortlist with reasons; Robert rules; promoted sets rejoin the
  keeper shelf (his move, our manifest re-sync).
- YouTube gaps: for deep artists, search the most-viewed full sets;
  a candidate is a gap only if absent from BOTH the library and the
  pink download pool (M:\Music). Gap list with sources goes to Robert
  before any download; approved items enter at Stage 1.
