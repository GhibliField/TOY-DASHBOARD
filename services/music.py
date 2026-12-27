import asyncio, hashlib, json, re, time
import httpx

STAMP = re.compile(r'\[(\d+):(\d\d(?:[.:]\d+)?)\]')

def parse(raw):
    offset = re.search(r'\[offset:([+-]?\d+)\]',raw,re.I)
    delta = int(offset[1])/1000 if offset else 0
    lines=[]
    for line in raw.splitlines():
        for m,s in STAMP.findall(line):
            text=STAMP.sub('',line).strip()
            if text:
                lines.append([max(0,int(m)*60+float(s.replace(':','.'))-delta),text])
    return dict(lines=sorted(lines),plain='' if lines else raw.strip())

def matches(track, row):
    def same(a,b):
        return a.strip().casefold()==(b or '').strip().casefold()
    return (same(track['title'],row.get('trackName')) and same(track['artist'],row.get('artistName'))
            and (not track['album'] or same(track['album'],row.get('albumName')))
            and (not track['duration'] or abs(track['duration']-(row.get('duration') or 0))<=2))

def choose(track, rows):
    hits=[row for row in rows if matches(track,row)]
    if len(hits)<2:
        return hits[0] if hits else None
    # Multiple uploads of one recording are common. Don't guess across albums.
    albums={(r.get('albumName') or '').strip().casefold() for r in hits}
    if not track['duration'] or len(albums)!=1 or not all(albums):
        return None
    def rank(row):
        timed=parse(row.get('syncedLyrics') or '')['lines']
        usable=bool(timed and timed[-1][0]<=track['duration']+2)
        return (not usable,abs(track['duration']-row['duration']),
                row.get('albumName')!=track['album'],row.get('id') or 0)
    return min(hits,key=rank)

async def lookup(folder, t, on_plain=None):
    cache=folder/(t['id']+'.lrc')
    plain=parse('')
    for name in [t['artist']+' - '+t['title'], t['title'], t['id']]:
        path=folder/(re.sub(r'[\\/:*?"<>|\x00-\x1f]','_',name)[:180]+'.lrc')
        try:
            data=path.read_bytes()
            if len(data)>512000:
                continue
            try:
                result=parse(data.decode('utf-8-sig'))
            except UnicodeError:
                result=parse(data.decode('gb18030'))
            if result['lines']:
                return result
            if not plain['plain']:
                plain=result
        except (OSError,ValueError):
            continue
    if on_plain and plain['plain']:
        on_plain(plain)
    try:
        async with httpx.AsyncClient(timeout=7,headers={'User-Agent':'TOY-DASHBOARD/1.0 (http://localhost:8765/)'}) as client:
            params=dict(track_name=t['title'],artist_name=t['artist'])
            if t['album']:
                params['album_name']=t['album']
            r=await client.get('https://lrclib.net/api/search',params=params)
            r.raise_for_status()
            hit=choose(t,r.json())
            if hit and hit.get('instrumental') and not plain['plain']:
                return dict(lines=[],plain='',instrumental=True)
            if hit and not hit.get('instrumental'):
                raw=hit.get('syncedLyrics') or plain['plain'] or hit.get('plainLyrics') or ''
                if raw and len(raw)<100000:
                    result=parse(raw)
                    try:
                        cache.write_text(raw,encoding='utf8')
                    except OSError:
                        pass
                    return result
    except (httpx.HTTPError,OSError,ValueError,TypeError,AttributeError):
        pass
    return plain

class Player:
    def __init__(self, board):
        self.board=board
        self.folder=board.folder/'lyrics'
        self.folder.mkdir(exist_ok=True)
        self.track={}
        self.cover=None
        self.lyric=parse('')
        self.query=None

    def accept(self, track):
        if track.get('id')!=self.track.get('id'):
            self.cover=None
            self.lyric=parse('')
            if self.query:
                self.query.cancel()
            if track:
                self.query=asyncio.create_task(self.fetch(track))
        self.track=track
        self.board.wake.set()

    async def fetch(self, track):
        def publish(result):
            if self.track.get('id')==track['id']:
                self.lyric=result
                self.board.wake.set()
        publish(await lookup(self.folder,track,on_plain=publish))
