import json
import shutil
import subprocess
import sys
import os
from pathlib import Path

from native.buddy import Buddy, record
from server.core import Board
from tools.hooks import change, hooks


def test_settings_round_trip(tmp_path):
    path=tmp_path/'settings.json'
    user={'language':'中文','hooks':{'Stop':[{'hooks':[{'type':'command','command':'other'}]}]}}
    path.write_text(json.dumps(user),encoding='utf8')
    before=path.read_bytes()
    backup=change(path,tmp_path,True)
    assert backup.read_bytes()==before
    installed=json.loads(path.read_text(encoding='utf8'))
    assert len(installed['hooks']['Stop'])==2
    assert change(path,tmp_path,True) is None
    installed['extra']='retain'
    path.write_text(json.dumps(installed),encoding='utf8')
    change(path,tmp_path,False)
    assert json.loads(path.read_text(encoding='utf8'))==dict(user,extra='retain')
    assert change(path,tmp_path,False) is None


def event(kind, turn, at, **extra):
    payload = dict(session_id='private-session', generation_id=turn,
                   hook_event_name=kind, prompt='private-text', **extra)
    return dict(record(payload), at=at)


def test_delayed_stop_and_restart(tmp_path):
    board = Board(tmp_path)
    buddy = Buddy(board)
    buddy.apply(event('UserPromptSubmit', 'old', 1))
    buddy.apply(event('UserPromptSubmit', 'current', 2))
    buddy.apply(event('PermissionRequest', 'current', 3))
    buddy.apply(event('Stop', 'old', 4))
    assert buddy.notice is None and buddy.last['state']=='等待确认'
    buddy.apply(event('Stop', 'current', 5))
    assert buddy.notice == 5
    board.db.close()
    board = Board(tmp_path)
    buddy = Buddy(board)
    buddy.apply(event('UserPromptSubmit', 'current', 6))
    buddy.apply(event('Stop', 'current', 7))
    assert buddy.notice is None
    board.db.close()


def test_interrupted(tmp_path):
    board = Board(tmp_path)
    buddy = Buddy(board)
    buddy.apply(event('UserPromptSubmit', 'a', 1))
    buddy.apply(event('Stop', 'a', 2, stop_reason='interrupted'))
    assert buddy.notice is None and buddy.last['state']=='异常'
    board.db.close()


def test_interruption_and_lost_session_never_send_success(tmp_path):
    """Exercise terminal states through actual dashboard snapshots, without a live player."""
    import time
    from server.app import Dashboard

    board = Dashboard(tmp_path)
    start = time.time()
    try:
        for i, (kind, extra, expected) in enumerate([
            ('StopFailure', {}, '异常'),
            ('Stop', {'interrupted': True}, '异常'),
            ('SessionEnd', {}, '状态未知'),
        ]):
            turn = str(i)
            now = start + i
            for j, (name, fields, status) in enumerate([
                ('UserPromptSubmit', {}, '执行中'),
                ('PermissionRequest', {}, '等待确认'),
                (kind, extra, expected),
                ('Stop', {}, expected),
            ]):
                board.buddy.apply(event(name, turn, now+j/10, **fields))
                board.work = board.buddy.poll()
                state = board.snapshot()
                assert state['work'] == status
                assert state['notice'] is None
        board.buddy.apply(event('UserPromptSubmit', 'recovery', start+4))
        board.buddy.apply(event('Stop', 'recovery', start+5))
        board.work = board.buddy.poll()
        assert board.snapshot()['notice'] == start+5
        assert board.snapshot()['notice'] is None
    finally:
        board.db.close()


def test_lost_permission_session(tmp_path,monkeypatch):
    import time,psutil
    from types import SimpleNamespace
    now=time.time()
    board=Board(tmp_path)
    buddy=Buddy(board)
    try:
        buddy.apply(event('SessionStart',None,now-1100))
        assert buddy.last['state']=='空闲'
        buddy.apply(event('UserPromptSubmit','test',now-1050))
        assert buddy.poll()=='状态未知'
        buddy.apply(event('PermissionRequest','test',now-1000))
        running=[SimpleNamespace(info=dict(name='WorkBuddy-app.exe',create_time=now-1200))]
        monkeypatch.setattr(psutil,'process_iter',lambda attrs:iter(running))
        assert buddy.poll()=='等待确认'
        running.clear()
        assert buddy.poll()=='状态未知'
        running.append(SimpleNamespace(info=dict(name='WorkBuddy-app.exe',create_time=now)))
        assert buddy.poll()=='状态未知'
        assert buddy.notice is None
        buddy.apply(event('StopFailure','test',now))
        assert buddy.poll()=='异常' and buddy.notice is None
    finally:
        board.db.close()


def test_hook_process_and_queue(tmp_path):
    root = tmp_path / '安装测试 path'
    (root/'native').mkdir(parents=True)
    script = root/'native'/'buddy.py'
    shutil.copyfile(Path(__file__).parents[1]/'native'/'buddy.py', script)
    # Run the generated command through the Windows shell with a Unicode path.
    if os.name=='nt':
        cmd=hooks(root)['SessionStart'][0]['hooks'][0]['command']
        cmd=cmd.replace((root/'.venv/Scripts/python.exe').as_posix(),Path(sys.executable).as_posix())
        subprocess.run(cmd,shell=True,input=b'{"session_id":"private-session"}',check=True,timeout=5)
        assert list((root/'data/events').glob('*.json'))
    board = Board(root/'data')
    buddy = Buddy(board)
    (buddy.folder/'0.json').write_text('null')
    (buddy.folder/'1.json').write_text('{')
    for kind,expected in [('SessionStart','空闲'),('UserPromptSubmit','执行中'),
                          ('PermissionRequest','等待确认'),('PostToolUse','执行中'),
                          ('Stop','已完成'),('SessionEnd','状态未知')]:
        data=dict(session_id='private-session',generation_id='private-turn',
                  hook_event_name=kind,prompt='private-text')
        result=subprocess.run([sys.executable,str(script)],input=json.dumps(data).encode(),
                              capture_output=True,timeout=5,check=True)
        assert not result.stdout and not result.stderr
        assert all('private' not in f.read_text() for f in buddy.folder.glob('*.json'))
        assert buddy.poll()==expected
    assert (buddy.folder/'1.invalid').exists()
    board.db.close()


def test_websocket_notice_and_privacy(tmp_path):
    import time
    from fastapi.testclient import TestClient
    from server.app import Dashboard, routes

    board = Dashboard(tmp_path)
    display, _ = routes(board)
    now = time.time()
    with TestClient(display) as client:
        with client.websocket_connect('/live',headers={'origin':'http://testserver'}) as ws:
            ws.send_json({'op':'claim'})
            ws.receive_json()
            assert ws.receive_json()['work']=='状态未知'
            for i,(kind,status) in enumerate([
                ('UserPromptSubmit','执行中'),('Notification','等待确认'),
                ('PostToolUse','执行中'),('Stop','已完成'),('Stop','已完成')]):
                entry=event(kind,'secret-turn',now+i/100,notification_type='permission_prompt')
                board.buddy.apply(entry)
                board.work=board.buddy.poll()
                ws.send_json({'op':'sync'})
                state=ws.receive_json()
                assert state['work']==status
                assert bool(state['notice']) == (i==3)
                for private in ('private-text','private-session','secret-turn',entry['sid'],entry['turn']):
                    assert private not in str(state)
    board.db.close()
