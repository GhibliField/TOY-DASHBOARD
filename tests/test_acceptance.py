"""Local-only regressions for the Windows release. Never send paid requests."""
import asyncio
import time
from contextlib import closing

import httpx
import pytest

from server.app import Dashboard
from services import music
from services.weather import Weather, reading


def test_invalid_weather_cannot_prevent_display(tmp_path):
    board = Dashboard(tmp_path)
    with closing(board.db):
        board.update(city='测试')
        board.put('weather', dict(at=10**40, kind='晴', temp=12))
        board.weather=Weather(board)
        assert '暂不可用' in board.snapshot()['weather']['label']
        for temp,at in [(float('nan'),time.time()),(20,time.time()+7200),(20,0)]:
            with pytest.raises(ValueError):
                reading('晴',temp,at)


def test_two_days_of_logical_rotation_without_network(tmp_path,monkeypatch):
    def deny(*args,**kwargs):
        pytest.fail('unexpected external request during offline rotation')
    monkeypatch.setattr(httpx,'AsyncClient',deny)
    board=Dashboard(tmp_path,audio=lambda value=None:16)
    with closing(board.db):
        board.update(photo=15,card=8)
        images=set()
        cards=set()
        for second in range(48*3600):
            state=board.slides.view(second)
            images.add(state['image'])
            cards.add(state['card'][1])
        assert len(cards)==len(board.lib.rows)>=500
        assert images==set(board.lib.images)


def test_cold_start_after_offline_migration(tmp_path,monkeypatch):
    from tools.transfer import backup,restore
    source=tmp_path/'source'
    archive=tmp_path/'backup.zip'
    dest=tmp_path/'新电脑 路径'
    before=Dashboard(source)
    fake_today='2026-12-26'
    with closing(before.db):
        before.update(city='甲',lat=22,lon=114,effects=False,photo=15,card=8)
        before.put('weather',dict(at=time.time()-4000,kind='雨',temp=19))
        before.token='session-only'
        first=next(iter(before.lib.images))
        with before.db:
            before.db.execute('CREATE TABLE jobs(k PRIMARY KEY,day,status,task,created,original)')
            for k in range(5):
                before.db.execute('INSERT INTO jobs VALUES (?,?,?,?,?,?)',
                    (str(k),fake_today,'reserved',None,time.time(),first))
        (source/'lyrics'/'offline.lrc').write_text('[00:01]QA-1',encoding='utf8')
    backup(source,archive)
    restore(archive,dest)
    b=Dashboard(dest)
    def reject(*a,**kw):
        pytest.fail('offline display must not make an external call')
    monkeypatch.setattr(httpx,'AsyncClient',reject)
    with closing(b.db):
        assert b.token is None and b.db.execute('SELECT count(*) FROM jobs').fetchone()==(5,)
        assert b.cfg==before.cfg
        assert '已过期' in b.snapshot()['weather']['source']
        async def read_local():
            result=await music.lookup(
                b.player.folder,dict(id='only-local',title='offline',artist='QA',album='',duration=120))
            assert len(result['lines'])==1
        asyncio.run(read_local())
        assert len(b.lib.images)==6 and b.lib.rows==before.lib.rows


def test_upgrade_filters_retired_settings_and_keeps_custom_values(tmp_path):
    with closing(Dashboard(tmp_path).db) as db:
        import json
        legacy=dict(mode='album',pause=9,workspace='example',redraw=True,
                    city='A',lat=21,lon=100,photo=45,card=23)
        with db:
            db.execute("INSERT OR REPLACE INTO kv VALUES ('settings',?)",(json.dumps(legacy),))
    board=Dashboard(tmp_path)
    with closing(board.db):
        assert board.cfg==dict(effects=True,city='A',lat=21,lon=100,photo=45,card=23)
        assert board.get('settings')==legacy
        assert board.control(dict(op='redraw',value=True))
        assert board.control(dict(op='mode',value='text'))
        assert set(board.cfg).isdisjoint({'mode','redraw','pause','workspace'})
        assert board.snapshot()['effects']
        board.control(dict(op='effects',value=False))
        assert not board.snapshot()['effects']
    again=Dashboard(tmp_path)
    with closing(again.db):
        assert again.cfg==board.cfg and not again.cfg['effects']


def test_card_clock_stable_across_updates_and_single_photo(tmp_path):
    b=Dashboard(tmp_path)
    with closing(b.db):
        b.update(photo=12,card=5)
        view=b.slides.view
        first=view(0)
        original=b.lib.rows.copy()
        b.lib.rows.insert(0,['QA','new'])
        assert view(3)['card']==first['card'] and view(3)['card_left']==2
        b.lib.images.pop(first['image'])
        assert view(4)['image']!=first['image'] and view(4)['card_left']==1
        assert view(5)['card']==original[1]
        b.lib.images.clear()
        assert not view(6)['image'] and view(6)['card_left']==4
        b.update(photo=300)
        assert view(7)['card_left']==3
        b.lib.rows=original[:1]
        assert view(8)['card']==original[0]
        assert view(9999)['card']==original[0]
