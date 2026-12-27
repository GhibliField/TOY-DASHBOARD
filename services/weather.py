import asyncio, math, time
import httpx

def category(code):
    if code==0: return '晴'
    if code in (1,2): return '多云'
    if code==3: return '阴'
    if code in (45,48): return '雾'
    if code in (71,73,75,77,85,86): return '雪'
    if code in (95,96,99): return '雷雨'
    if code in (51,53,55,56,57,61,63,65,66,67,80,81,82): return '雨'
    raise ValueError('未知天气')

async def cities(q):
    async with httpx.AsyncClient(timeout=8) as c:
        r=await c.get('https://geocoding-api.open-meteo.com/v1/search',
                      params=dict(name=q,language='zh',count=10))
        r.raise_for_status()
        return [dict(label=' · '.join(filter(None,[p['name'],p.get('admin1'),p.get('country')])),
                     city=p['name'],lat=p['latitude'],lon=p['longitude']) for p in r.json().get('results',[])]

def reading(kind, temp, at, day=None):
    """Reject malformed or unrenderable values before replacing the last good reading."""
    temp=float(temp)
    at=int(at)
    if not isinstance(kind,str) or not kind or not math.isfinite(temp) or not 0<at<=time.time()+60:
        raise ValueError('天气数据无效')
    time.localtime(at)
    return dict(kind=kind,temp=temp,at=at,day=day if type(day) is int and day in (0,1) else None)


class Weather:
    def __init__(self,b):
        self.b=b
        cached=b.get('weather',{})
        try:
            self.data=reading(cached['kind'],cached['temp'],cached['at'],cached.get('day'))
        except (TypeError,KeyError,ValueError,OverflowError,OSError):
            self.data={}
        self.online=False
        self.refresh=asyncio.Event()

    def valid(self):
        return self.online and 0<=time.time()-self.data.get('at',0)<1800

    def view(self):
        city=self.b.cfg['city']
        if not city:
            return {}
        if not self.data:
            return dict(label=city+' · 天气暂不可用',source='Open-Meteo')
        stamp=time.strftime('%m/%d %H:%M',time.localtime(self.data['at']))
        effect=''
        kind=self.data['kind']
        if self.valid() and self.data.get('day') is not None:
            effect={'晴':'sun' if self.data['day'] else 'moon', '多云':'cloud',
                    '阴':'overcast','雾':'mist','雷雨':'storm','雨':'rain','雪':'snow'}.get(kind,'')
        return dict(effect=effect,day=self.data.get('day'),label=f"{city} · {self.data['kind']} {self.data['temp']:.0f}°C",
                    source='Open-Meteo · '+stamp+(' 更新' if self.valid() else ' 已过期'))

    async def run(self):
        while True:
            self.refresh.clear()
            cfg=self.b.cfg.copy()
            if cfg['city']:
                try:
                    async with httpx.AsyncClient(timeout=9) as c:
                        r=await c.get('https://api.open-meteo.com/v1/forecast',
                            params=dict(latitude=cfg['lat'],longitude=cfg['lon'],current='temperature_2m,weather_code,is_day',timeformat='unixtime'))
                        r.raise_for_status()
                        cur=r.json()['current']
                    if not self.refresh.is_set():
                        data=reading(category(cur['weather_code']),cur['temperature_2m'],cur['time'],cur.get('is_day'))
                        self.b.put('weather',data)
                        self.data=data
                        self.online=True
                except Exception:
                    self.online=False
                self.b.wake.set()
            try:
                await asyncio.wait_for(self.refresh.wait(),900 if self.online else 120)
            except TimeoutError:
                pass
