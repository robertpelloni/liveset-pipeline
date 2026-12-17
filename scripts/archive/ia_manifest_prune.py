"""Prune IA manifest rows whose files no longer exist (Dec 15, 2026).
Follows Robert's dedupe-delete ruling: manifest must match disk so the
daily trickle doesn't burn slots on FileNotFound rows. Backup first."""
import csv, os, shutil

MUSIC = r'C:\Users\hyper\Music'
MAN = os.path.join(MUSIC, '_archive_manifest_20261201.csv')
BAK = MAN + '.bak-dedupe-20261215'
RECORD = os.path.join(MUSIC, '_ia_manifest_pruned_20261215.csv')

shutil.copy2(MAN, BAK)
rows = list(csv.DictReader(open(MAN, encoding='utf-8')))
fields = list(rows[0].keys())
kept, pruned = [], []
for r in rows:
    (kept if os.path.exists(r['file']) else pruned).append(r)
with open(MAN, 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    w.writerows(kept)
with open(RECORD, 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    w.writerows(pruned)
print(f'MANIFEST rows before={len(rows)} kept={len(kept)} pruned={len(pruned)}')
for r in pruned:
    print('PRUNED:', r['identifier'])
print('PRUNE_DONE')
