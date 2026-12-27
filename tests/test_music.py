import asyncio
from services.music import choose

def test_multiple_uploads():
    track=dict(title='A',artist='B',album='MAYHEM',duration=229)
    row=dict(trackName='A',artistName='B',albumName='MAYHEM',duration=229,syncedLyrics='[00:03]ok')
    other=dict(row,albumName='Live')
    assert choose(track,[dict(row,duration=230),dict(row,duration=None),other,row])==row
    assert choose(dict(track,album=''),[other,row]) is None
    assert choose(track,[dict(row,duration=225),other]) is None
    assert choose(track,[dict(row,syncedLyrics=None),dict(row,duration=229.3)])['duration']==229.3
from services.music import parse,matches,Player
from native.buddy import Buddy,record
from server.core import Board

def test_lyrics(tmp_path):
    assert parse('[offset:500]\n[00:01.30][02:00]句')['lines']==[[.8,'句'],[119.5,'句']]
    assert parse('纯文本')['plain']=='纯文本'
    t=dict(title='A',artist='B',album='C',duration=120,id='one')
    assert not matches(t,dict(trackName='A',artistName='B',albumName='C',duration=130))
    async def check():
        b=Board(tmp_path)
        p=Player(b)
        (p.folder/'B - A.lrc').write_text('[02:00]line')
        p.accept(t)
        await p.query
        assert p.lyric['lines']==[[120,'line']]
        assert p.track==t
        p.accept({})
        assert not p.lyric['lines']
        b.db.close()
    asyncio.run(check())

def test_events(tmp_path):
    b=Board(tmp_path)
    buddy=Buddy(b)
    for i,event in enumerate(['UserPromptSubmit','PermissionRequest','Stop','Stop','UserPromptSubmit','StopFailure','Stop']):
        e=record(dict(hook_event_name=event,session_id='abc',prompt='secret'))
        assert 'secret' not in str(e)
        buddy.apply(dict(e,at=i+1))
        if i==1:
            assert buddy.last['state']=='等待确认'
    assert buddy.notice==3 and buddy.last['state']=='异常'
    b.db.close()
