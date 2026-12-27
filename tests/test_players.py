import asyncio
from datetime import datetime,timedelta,timezone
from types import SimpleNamespace as Obj
from native import media
from server.app import Dashboard

class Session:
    def __init__(self,name):
        self.source_app_user_model_id=name
        self.status='PLAYING'
        self.pos=30
        self.end=240
        self.title='A'

    def get_playback_info(self):
        return Obj(playback_status=Obj(name=self.status),playback_rate=1)

    def get_timeline_properties(self):
        return Obj(end_time=timedelta(seconds=self.end),position=timedelta(seconds=self.pos),
                   last_updated_time=datetime.now(timezone.utc))

    async def try_get_media_properties_async(self):
        return Obj(artist='Artist',title=self.title,album_title='Album',thumbnail=None)

def test_dual_players_and_seek(tmp_path,monkeypatch):
    async def run():
        b=Dashboard(tmp_path)
        m,p=b.monitor,b.player
        spotify=Session('SpotifyAB.SpotifyMusic')
        cloud=Session('cloudmusic.exe')
        sessions=[spotify]
        m.manager=Obj(get_sessions=lambda:sessions)
        for name in ('A','B'):
            (p.folder/(name+'.lrc')).write_text('[00:30]'+name+'\n[02:00]next')
        await m.sample()
        await p.query
        assert p.track['app']=='Spotify' and abs(p.track['pos']-30)<.2
        spotify.pos=120
        await m.sample()
        assert abs(p.track['pos']-120)<.2
        sessions.append(cloud)
        await m.sample()
        assert p.track['app']=='网易云音乐'
        cloud.title='B'
        await m.sample()
        assert not p.lyric['lines']
        await p.query
        assert p.lyric['lines'][0][1]=='B'
        cloud.status='PAUSED'
        await m.sample()
        assert p.track['app']=='Spotify'
        spotify.status='STOPPED'
        cloud.end=0
        monkeypatch.setattr(media,'window_time',lambda:[71,220])
        await m.sample()
        assert p.track['pos']==71 and not p.track['playing']
        monkeypatch.setattr(media,'window_time',lambda:None)
        await m.sample()
        assert p.track['pos'] is None
        sessions.clear()
        await m.sample()
        assert not p.track
        b.db.close()
    asyncio.run(run())

def test_delayed_cover(tmp_path,monkeypatch):
    async def run():
        b=Dashboard(tmp_path)
        gate=asyncio.Event()
        async def slow(ref):
            await gate.wait()
            return b'old'
        monkeypatch.setattr(media,'cover',slow)
        b.player.track={'id':'first'}
        pending=asyncio.create_task(b.monitor.load_cover('first',object()))
        await asyncio.sleep(0)
        b.player.track={'id':'second'}
        gate.set()
        await pending
        assert b.player.cover is None
        await b.monitor.load_cover('second',object())
        assert b.player.cover==b'old' and b.wake.is_set()
        b.db.close()
    asyncio.run(run())
