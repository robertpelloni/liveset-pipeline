# liveset-pipeline

The end-to-end pipeline for Robert Pelloni's liveset library: intake,
normalization, tracklist harvesting into tags, song identification,
curation, and archive.org preservation — formalized Dec 17, 2026 from
the working system built Oct–Dec 2026.

The library: 448 MP3s on the laptop (265 livesets + 183 studio), every
release one long-form file, baked once (loudnorm −18 LUFS) and never
re-encoded. The pipeline's job is metadata, identification, curation,
and preservation — not re-baking.

## The process, end to end

1. **Intake** (`scripts/library/_intake.py`) — new sets are baked/tagged
   to the library standard on arrival; MP3 sources are tag-only.
2. **ReplayGain** (`scripts/library/replaygain_pass.py`) — track gain
   tags across the library; verified by full re-scan after each run.
3. **Tracklist harvest** (`scripts/tracklist/`) — each liveset's
   timestamped tracklist is harvested from its YouTube source
   (description or comments) and written into the MP3: USLT + COMM
   "Tracklist" + CHAP/CTOC chapters. Ground truth:
   `data/tracklists.jsonl` — one record per set, harvested or honestly
   `none_found`. Protocol: docs/PROTOCOLS.md.
4. **Song-ID** (`scripts/songid/`) — fingerprint identification
   (Shazam) of songs inside other recordings (OBS segments, memos),
   three probe windows per segment, probe-majority resolution,
   rejected probes disclosed. Liveset segments use tracklists.jsonl
   as ground truth instead of fingerprints.
5. **Curation** (`curation/`) — tiering by Robert's ear only: batches,
   an ok\ promotion shortlist, a YouTube gap list. A-tier fills solely
   with his picks; winners are marked (TXXX frame) inside the
   re-upload pass so tags and archive converge in one motion.
6. **Archive.org** (`scripts/archive/`) — manifest-driven trickle
   upload (10 items/day, 900s interval — the collection has been
   rate-limited before; do not intensify). Re-upload pass replaces
   changed files inside their existing items after tag writes land.

## Layout

- `docs/PIPELINE.md` — the formal process, stage by stage
- `docs/PROTOCOLS.md` — the safety protocols (backup/verify, detached
  runs, sequencing, rate limits)
- `curation/` — framework, state, ruling batches, promotion shortlist
- `data/tracklists.jsonl` — harvested tracklists, ground truth
- `scripts/` — the working code, grouped by stage

## Ground rules (standing)

- Tags + ReplayGain + intake only: no re-encoding of baked MP3s, no
  renames/moves of library audio (protects filenames + the archive
  manifest).
- Fill/merge tag writes only — never clobber existing tag content;
  the source-URL COMM frame is never touched.
- Every write is preceded by a full-file backup and followed by a
  read-back verification (frames, chapters via ffprobe, RG intact,
  duration unchanged).
- Archive.org pace is fixed: 10/day at 900s intervals.
