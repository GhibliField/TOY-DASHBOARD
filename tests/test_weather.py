import pytest
import asyncio,time
from server.app import Dashboard
from services.weather import category

def test_weather(tmp_path):
    assert [category(i) for i in (0,2,3,45,71,61,95)]==list(('晴','多云','阴','雾','雪','雨','雷雨'))
    b=Dashboard(tmp_path)
    b.update(city='测试')
    b.weather.online=True
    b.weather.data=dict(at=time.time()-3600,temp=20,kind='晴')
    assert not b.weather.valid() and '已过期' in b.weather.view()['source']
    b.db.close()


@pytest.mark.parametrize('code,day,expected',[
    (0,1,'sun'),(0,0,'moon'),(1,1,'cloud'),(3,1,'overcast'),(45,0,'mist'),
    (61,0,'rain'),(71,1,'snow'),(95,1,'storm'),(0,None,''),(0,False,''),(0,'0','')])
def test_effects(tmp_path,code,day,expected):
    b=Dashboard(tmp_path)
    try:
        b.update(city='测试')
        w=b.weather
        w.online=True
        from services.weather import reading
        w.data=reading(category(code),20,time.time()-2,day)
        assert w.view()['effect']==expected
        w.online=False
        assert not w.view()['effect']
        w.online=True
        w.data['at']-=1800
        assert not w.view()['effect']
    finally:
        b.db.close()
