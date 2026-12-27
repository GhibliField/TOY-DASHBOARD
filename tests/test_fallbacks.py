"""Independent acceptance cases. All external clients here use test transports."""
import asyncio
import time
import zipfile

import httpx
import pytest
from fastapi.testclient import TestClient

from server import app
from server.app import Dashboard, routes
from services import music
from tools.transfer import backup, restore


@pytest.fixture
def board(tmp_path):
    b = Dashboard(tmp_path / 'data', audio=lambda level=None: 16)
    try:
        yield b
    finally:
        b.db.close()


def local_client(b):
    _, admin = routes(b)
    base = 'http://127.0.0.1:8766'
    return TestClient(admin, base_url=base, client=('127.0.0.1', 1234),
                      headers={'origin':base, 'x-csrf':b.csrf})


@pytest.mark.parametrize('empty,interval,field',[('images',8,'card'),('rows',15,'image')])
def test_single_library_keeps_its_own_interval(board, empty, interval, field):
    board.update(pause=10,photo=15,card=8)
    getattr(board.lib,empty).clear()
    view=board.slides.view
    initial=view(0)[field]
    assert initial and view(interval-.1)[field]==initial
    second=view(interval)[field]
    assert second!=initial
    assert view(interval*2)[field] not in (initial,second)


def test_local_text_available_during_outage(board,monkeypatch):
    async def run():
        entered=asyncio.Event()
        release=asyncio.Event()
        async def slow(req):
            entered.set()
            await release.wait()
            raise httpx.ConnectError('offline')
        client=httpx.AsyncClient
        monkeypatch.setattr(music.httpx,'AsyncClient',
                            lambda **kw:client(transport=httpx.MockTransport(slow),**kw))
        player=board.player
        (player.folder/'Sample.lrc').write_text('本地测试标记',encoding='utf8')
        player.accept(dict(id='test1',title='Sample',artist='QA',album='',duration=200,playing=True))
        await asyncio.wait_for(entered.wait(),2)
        assert player.lyric['plain']=='本地测试标记'
        release.set()
        await player.query
        assert player.lyric['plain']=='本地测试标记'
        player.accept({})
        assert not any(player.lyric.values())
    asyncio.run(run())


def test_weather_switch_offline_and_reconnect(board,monkeypatch):
    async def run():
        stage=0
        async def respond(request):
            nonlocal stage
            stage+=1
            if stage==2:
                raise httpx.ConnectError('offline')
            if stage==3:
                board.update(city='乙城',lat=21)
                board.weather.refresh.set()
            return httpx.Response(200,json={'current':dict(time=int(time.time()),
                temperature_2m=10+stage,weather_code=61 if stage==4 else 0,is_day=0)})
        client=httpx.AsyncClient
        monkeypatch.setattr(httpx,'AsyncClient',lambda **kw:client(transport=httpx.MockTransport(respond),**kw))
        board.update(city='甲城',lat=20,lon=100)
        w=board.weather
        board.wake.clear()
        job=asyncio.create_task(w.run())
        try:
            await asyncio.wait_for(board.wake.wait(),2)
            assert w.valid() and '11°C' in w.view()['label']
            board.wake.clear()
            w.refresh.set()
            await asyncio.wait_for(board.wake.wait(),2)
            assert '已过期' in w.view()['source'] and '11°C' in w.view()['label']
            assert not w.valid()
            assert board.snapshot()['image']
            w.refresh.set()
            async with asyncio.timeout(2):
                while stage<4:
                    await asyncio.sleep(.01)
            assert w.valid() and '乙城 · 雨 14°C'==w.view()['label']
            assert board.get('weather')==w.data
            assert w.view()['effect']=='rain' and w.view()['day']==0
        finally:
            job.cancel()
            await asyncio.gather(job,return_exceptions=True)
    asyncio.run(run())


def test_location_relabel_and_retired_endpoint(board):
    board.update(city='甲',lat=20,lon=100)
    board.weather.data=dict(at=time.time(),kind='雨',temp=22)
    with local_client(board) as c:
        assert c.post('/location',json=dict(city='甲市',lat=20,lon=100)).is_success
        assert '22°C' in board.weather.view()['label']
        assert c.post('/location',json=dict(city='乙',lat=19,lon=100)).is_success
        assert not board.weather.data and not board.get('weather')
        assert c.post('/key',json={}).status_code==404
        assert set(c.get('/settings').json())=={'config','csrf','port'}


@pytest.mark.parametrize('bad',['db','csv','traversal','collision'])
def test_reject_bad_backup_and_allow_retry(board,tmp_path,bad):
    board.update(photo=15,card=8)
    board.db.close()
    good=tmp_path/'good.zip'
    archive=tmp_path/'bad.zip'
    backup(board.folder,good)
    with zipfile.ZipFile(archive,'x') as z:
        z.writestr('board.sqlite',b'bad' if bad=='db' else (board.folder/'board.sqlite').read_bytes())
        z.writestr('cards.csv',b'bad' if bad=='csv' else b'ok,record')
        if bad=='traversal':
            z.writestr('lyrics/../../outside','bad')
        if bad=='collision':
            z.writestr('images/photo.png','a')
            z.writestr('images/Photo.png','b')
    dest=tmp_path/'restored'
    with pytest.raises(ValueError):
        restore(archive,dest)
    assert not dest.exists() and not (tmp_path/'outside').exists()
    assert not list(tmp_path.glob('restore-*'))
    restore(good,dest)
    new=Dashboard(dest)
    try:
        assert new.cfg==board.cfg and new.lib.rows==board.lib.rows
        assert set(new.lib.images)==set(board.lib.images)
    finally:
        new.db.close()
