# Protocols — the safety rules every stage obeys

## Write protocol (tags)

1. Work on a staged copy first; verify the copy (frames present,
   chapters read back via ffprobe, counts exact).
2. Back up the original (full file) before touching it.
3. Fill/merge only: add frames that are absent; never overwrite or
   remove existing content. The source-URL COMM frame (desc='') is
   never touched.
4. Write, then verify the original the same way as the copy, plus:
   ReplayGain frames intact, duration unchanged, MP3↔video duration
   delta sane (≤30s across the Dec 16 run).
5. Checkpoint every file's result (WRITTEN_VERIFIED / FAIL + reason)
   so re-runs resume instead of repeating.
6. Known traps, all hit and fixed Dec 16: read-only files propagate
   the attribute to stage copies (chmod the copy); published
   tracklists can be non-monotonic (sort chapters, keep text order);
   timestamps past the file end (text only, no chapter); a file can
   be locked by another process (leave it, log it, retry later —
   never force).

## Execution protocol (remote machines)

- Long jobs run DETACHED (scheduled task / Win32_Process.Create),
  never as SSH/session children — session deaths silently kill
  children mid-run.
- Filenames contain &, spaces, parentheses: never inline-quote them
  through SSH/PowerShell. Copy a .ps1/.py file to the machine and run
  the file. Remote scp paths with spaces split despite quoting —
  transfer under space-free names or as archives, rename at the
  destination.
- Laptop Python: C:\Users\hyper\AppData\Local\Programs\Python\
  Python312\python.exe, PYTHONIOENCODING=utf-8 (console is cp1252).
- The library lives in the `hyper` profile (C:\Users\hyper\Music),
  not the SSH login profile.

## Rate-limit protocol

- archive.org: 10 uploads/day at 900s intervals. On rate-limit:
  back off 30 min, retry once, stop for the day. Never intensify.
- Any provider 429: stop requests to that scope; do not retry in a
  loop or route around it.
- YouTube: harvest from the laptop (residential IP); the VM gets
  bot-walled. No cookie exports.

## Sequencing (Robert, Dec 16)

Tagging/harvest first → Robert's file moves → archive.org re-upload
pass (hash-compared, changed files only) → manifest re-sync. Never
re-upload ahead of tagging. If Robert is mid-move on a file, hold it
out of the trickle's view until the manifest re-syncs.

## Verification doctrine

Presence is not roundtrip: a file existing, a badge saying connected,
or a results row saying OK proves nothing by itself. Verify at the
destination (read the tags back, ffprobe the chapters, ls-remote the
push, read the repo back after creating it). Report verified facts,
reported claims, and unknowns distinctly. A miss is a valid result —
never force a match, a year, or a green check.
