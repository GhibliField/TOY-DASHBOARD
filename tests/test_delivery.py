from fastapi.testclient import TestClient
from server.app import Dashboard,routes
from tools.transfer import backup,restore
import pytest, time


def test_routes(tmp_path):
    b=Dashboard(tmp_path)
    d,a=routes(b)
    base='http://127.0.0.1:8766'
    local=TestClient(a,base_url=base,client=('127.0.0.1',1))
    public=TestClient(d)
    assert local.get('/').status_code==public.get('/').status_code==200
    assert public.get('/library').status_code==404
    h={'origin':base,'x-csrf':local.get('/settings').json()['csrf']}
    remote=TestClient(a,base_url=base,client=('192.0.2.8',1234))
    for path in ('/', '/settings', '/library', '/cards.csv', '/ui/admin.js'):
        assert remote.get(path,headers={'x-forwarded-for':'127.0.0.1'}).status_code==403
    assert remote.post('/config',headers=h,json=dict(pause=1,photo=1,card=1)).status_code==403
    assert local.post('/config',headers=h|{'origin':'http://other.example'},json={}).status_code==403
    assert local.post('/config',headers={'origin':base},json={}).status_code==403
    assert local.post('/config',headers={'x-csrf':h['x-csrf']},json={}).status_code==403
    for path in ('/settings','/cards.csv','/ui/admin.js'):
        assert public.get(path).status_code==404
    assert local.post('/config',headers=h,json=dict(pause=10,photo=15,card=8)).is_success
    assert local.post('/config',headers=h,json=dict(photo=0,card=8)).status_code==400
    sample=b'one,test\ntwo,test\nbad'
    report=local.post('/inspect',headers=h,content=sample).json()
    assert report['valid']==1 and report['duplicates']==[2] and len(report['errors'])==1
    assert report['existing']==len(b.lib.rows)
    assert local.post('/import',headers=h,content=sample).status_code==400
    assert local.post('/key',headers=h,json={}).status_code==404
    assert local.post('/config',headers=h,json=dict(photo=15,card=8,effects=1)).status_code==400
    assert local.post('/config',headers=h,json=dict(photo=15,card=8,effects=False)).is_success
    assert b.snapshot()['effects'] is False
    row=['生活',' 你好，"测试",\n第二行']
    assert local.post('/edit',headers=h,json={'row':row}).is_success
    data=local.get('/cards.csv').content
    changed=['名言','修改内容']
    assert local.post('/edit',headers=h,json=dict(index=0,old=row,row=changed)).is_success
    assert local.post('/edit',headers=h,json=dict(index=0,old=changed)).is_success
    assert local.post('/import',headers=h,content=data).is_success
    assert local.post('/import',headers=h,content=b'broken').status_code==400
    assert local.get('/library').json()['rows'][0]==row
    key=next(iter(b.lib.images))
    raw=local.get('/image/'+key).content
    b.token='current'
    b.player.track={'id':'spotify'}
    b.player.cover=b'\x89PNG\r\n\x1a\n'
    assert public.get('/media/spotify',headers={'x-session':'current'}).headers['content-type']=='image/png'
    b.player.track={}
    b.player.cover=None
    assert public.get('/media/'+key,headers={'x-session':'old'}).status_code==403
    assert public.get('/media/'+key,headers={'x-session':'current'}).content==raw
    assert local.delete('/image/'+key,headers=h).is_success
    assert local.post('/image',headers=h,content=raw).is_success
    assert 'csrf' not in str(b.snapshot())
    b.db.close()

def test_move(tmp_path):
    folder=tmp_path/'old'
    b=Dashboard(folder)
    b.update(effects=False,photo=70)
    key=next(iter(b.lib.images))
    (folder/'events'/'pending.json').write_text('{}')
    (folder/'lyrics'/'test.lrc').write_text('words')
    b.db.close()
    archive=tmp_path/'backup.zip'
    backup(folder,archive)
    new=tmp_path/'new'
    restore(archive,new)
    with pytest.raises(ValueError):
        restore(archive,new)
    n=Dashboard(new)
    assert n.token is None and not n.cfg['effects'] and n.cfg['photo']==70
    assert len(n.lib.rows)==540 and key in n.lib.images
    assert (new/'lyrics'/'test.lrc').exists() and not list(n.buddy.folder.iterdir())
    assert not hasattr(n,'painter')
    n.db.close()
