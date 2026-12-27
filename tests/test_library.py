import pytest
from server.app import Dashboard
from services.library import validate
from services.music import parse

def test_store(tmp_path):
    b=Dashboard(tmp_path)
    assert len(b.lib.rows)>=500 and len(set(r[0] for r in b.lib.rows))==4
    assert len(b.lib.images)==6
    with pytest.raises(ValueError):
        b.lib.add(b'bad')
    with pytest.raises(ValueError):
        b.lib.add(next(iter(b.lib.images.values())).read_bytes())
    with pytest.raises(ValueError,match='2'):
        validate(b'a,b\nc')
    row=['测试','中文，"abc",\n下一行']
    b.lib.save([row])
    b.update(photo=15,card=8)
    for p in b.lib.images.values():
        p.unlink()
    b.db.close()
    b=Dashboard(tmp_path)
    assert b.lib.rows==[row] and not b.lib.images and b.cfg['card']==8
    b.lib.save([])
    assert not b.lib.rows
    b.db.close()

def test_timing(tmp_path):
    b=Dashboard(tmp_path)
    try:
        b.update(photo=15,card=8)
        view=b.slides.view
        first=view(0)
        assert view(8)['card']!=first['card'] and view(8)['image']==first['image']
        b.player.track={'id':'a','playing':False}
        b.update(effects=False)
        assert view(15)['image']!=first['image'] and view(15)['card']==view(8)['card']
        assert view(16)['card']==b.lib.rows[2]
        assert view(120)['card']==b.lib.rows[15] and view(120)['index']==2
        b.update(card=3)
        assert view(121)['photo_left']==14 and view(121)['card_left']==3
        b.lib.rows.pop(15)
        assert view(122)['card']==b.lib.rows[15]
        b.lib.rows.clear()
        assert view(135)['card']==[] and view(135)['index']==3
    finally:
        b.db.close()
