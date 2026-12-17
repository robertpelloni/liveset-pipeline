"""Extract existing tracklists from the 9 already-tagged files (Dec 16)."""
import json
from mutagen.id3 import ID3

url_map = json.load(open(r'C:\Users\hyper\Music\_tracklist_harvest\url_map.json', encoding='utf-8'))
SAMPLE = {'Astrix - 2023 - Boom Festival 2023 (Full Set Movie) (live).mp3',
          'Ital - 2023 - Rukapillan Blessings Live Set [Trancentral Mix 205] (live).mp3',
          'Jumpstreet - 2018 - Ozora 2018 Mainstage (Full Set) (live).mp3'}
FILES = [r['file'] for r in url_map if r['has_tracklist']
         and r['file'].split('\\')[-1] not in SAMPLE
         and not r['file'].startswith(r'C:\Users\hyper\Music\Volcano')]
out = {}
for p in FILES:
    tags = ID3(p)
    tracks = []
    for f in tags.getall('CHAP'):
        tit = f.sub_frames.get('TIT2')
        tracks.append({'t_sec': f.start_time // 1000,
                       'title': str(tit[0]) if tit else ''})
    tracks.sort(key=lambda t: t['t_sec'])
    uslt = tags.getall('USLT')
    out[p] = {'chap_tracks': tracks,
              'uslt_present': bool(uslt),
              'comm_tracklist': any(f.desc == 'Tracklist' for f in tags.getall('COMM'))}
    print(p.split('\\')[-1][:60], 'chapters:', len(tracks), 'uslt:', bool(uslt), flush=True)
json.dump(out, open(r'C:\Users\hyper\Music\_tracklist_harvest\existing_tracks.json', 'w', encoding='utf-8'), indent=1)
print('EXISTING_DONE', flush=True)
