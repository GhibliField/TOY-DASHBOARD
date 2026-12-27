import asyncio, time
from fastapi import Request, HTTPException
from fastapi.responses import FileResponse,Response,JSONResponse
from server.core import Board,apps
from native.media import Monitor
from native.buddy import Buddy
from services.music import Player
from services.library import Slides,Library,validate,inspect_csv

from services.weather import Weather,cities
class Dashboard(Board):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.lib=Library(self)
        self.weather=Weather(self)
        self.player=Player(self)
        self.monitor=Monitor(self.player)
        self.buddy=Buddy(self)
        self.slides=Slides(self)
        self.work='状态未知'

    async def poll(self):
        while True:
            self.level=self.audio()
            self.work=self.buddy.poll()
            await asyncio.sleep(2)

    def snapshot(self):
        view=self.slides.view(time.monotonic())
        view['weather']=self.weather.view()
        track=self.player.track
        notice=self.buddy.notice
        self.buddy.notice=None
        return dict(**super().snapshot(),**view,track=track,
                    cover=bool(track and self.player.cover),lyric=self.player.lyric if track else {},
                    work=self.work,notice=notice)

def routes(b,port=8766,display_port=8765):
    d,a=apps(b,port)

    @a.exception_handler(ValueError)
    async def invalid(req,exc):
        return JSONResponse({'detail':str(exc)},400)

    @a.get('/settings')
    async def settings():
        return dict(csrf=b.csrf,config=b.cfg,port=display_port)

    @a.get('/city')
    async def city(q:str):
        try:
            return await cities(q[:60])
        except Exception:
            raise ValueError('城市搜索暂不可用，请直接输入经纬度')

    @a.post('/location')
    async def location(data:dict):
        name=data.get('city')
        if not isinstance(name,str) or not 0<len(name.strip())<=32:
            raise ValueError('请填写城市')
        for key,limit in [('lat',90),('lon',180)]:
            if type(data.get(key)) not in (int,float) or not -limit<=data[key]<=limit:
                raise ValueError('坐标无效')
        if (data['lat'],data['lon'])!=(b.cfg['lat'],b.cfg['lon']):
            b.weather.online=False
            b.weather.data={}
            b.put('weather',{})
        b.update(city=name.strip(),lat=data['lat'],lon=data['lon'])
        b.weather.refresh.set()
        return True

    @a.get('/library')
    async def library():
        return dict(rows=b.lib.rows,images=list(b.lib.images))

    @a.post('/config')
    async def config(data:dict):
        for k in ('photo','card'):
            if type(data.get(k))!=int or not 1<=data[k]<=86400:
                raise ValueError('时间需要在 1–86400 秒之间')
        changes={k:data[k] for k in ('photo','card')}
        if 'effects' in data:
            if type(data['effects']) is not bool:
                raise ValueError('特效开关需要布尔值')
            changes['effects']=data['effects']
        b.update(**changes)
        return True

    @a.get('/cards.csv')
    async def export():
        return FileResponse(b.lib.path,filename='cards.csv')

    async def body(req,limit):
        data=bytearray()
        async for chunk in req.stream():
            if len(data)+len(chunk)>limit:
                raise ValueError('文件过大')
            data.extend(chunk)
        return bytes(data)

    @a.post('/inspect')
    async def inspect(req:Request):
        rows,duplicates,errors=inspect_csv(await body(req,4000000))
        return dict(valid=len(rows),duplicates=duplicates,errors=errors,existing=len(b.lib.rows))

    @a.post('/import')
    async def load(req:Request):
        b.lib.save(validate(await body(req,4000000)))
        return True

    @a.post('/edit')
    async def edit(data:dict):
        rows=b.lib.rows.copy()
        i=data.get('index')
        row=data.get('row')
        if row is not None and (not isinstance(row,list) or not all(isinstance(v,str) for v in row)):
            raise ValueError('卡片格式错误')
        if i is None and row:
            rows.insert(0,row)
        elif type(i)==int and 0<=i<len(rows) and data.get('old')==rows[i]:
            if row is None:
                rows.pop(i)
            else:
                rows[i]=row
        else:
            raise ValueError('卡片已变化，请刷新')
        b.lib.save(rows)
        return True

    @a.post('/image')
    async def upload(req:Request):
        b.lib.add(await body(req,12*1024**2))
        return True

    @a.delete('/image/{key}')
    async def delete(key:str):
        if key not in b.lib.images:
            raise HTTPException(404)
        b.lib.images[key].unlink(missing_ok=True)
        del b.lib.images[key]
        b.wake.set()
        return True

    @a.get('/image/{key}')
    async def preview(key:str):
        if key not in b.lib.images:
            raise HTTPException(404)
        return FileResponse(b.lib.images[key])

    @d.get('/media/{key}')
    async def media(key:str,req:Request):
        b.authorize(req)
        headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'}
        if key==b.player.track.get('id') and b.player.cover:
            raw=b.player.cover
            mime='image/png' if raw.startswith(b'\x89PNG\r\n\x1a\n') else 'image/jpeg'
            if raw.startswith(b'RIFF') and raw[8:12]==b'WEBP':
                mime='image/webp'
            return Response(raw,media_type=mime,headers=headers)
        if key in b.lib.images:
            return FileResponse(b.lib.images[key],headers=headers)
        raise HTTPException(404)
    return d,a
