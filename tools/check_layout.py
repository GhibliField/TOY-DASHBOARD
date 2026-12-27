"""Local browser layout checks. Separate in-memory audio and temporary settings."""
import asyncio
import time
import tempfile
from pathlib import Path

import uvicorn
from fastapi.responses import HTMLResponse

from server.app import Dashboard, routes


async def main():
    with tempfile.TemporaryDirectory() as folder:
        display = Dashboard(Path(folder), audio=lambda level=None: 16 if level is None else level)
        display.level = 16
        site, _ = routes(display)

        images=display.lib.images
        rows=display.lib.rows
        display.update(city='杭州')
        display.weather.data=dict(kind='雨',temp=18,day=1,at=time.time()-5)
        display.weather.online=True
        display.work='执行中'

        @site.post('/sample/{case}')
        async def sample(case:str):
            if case in ('play','pause','seek','back','offline'):
                sample=display.player.track
                if case=='offline':
                    display.weather.online=False
                else:
                    sample.update(playing=case=='play',sampled=time.time(),
                                  pos={'play':7,'pause':8,'seek':15,'back':2}[case])
                display.wake.set()
                return True
            display.weather.online=True
            long=case=='长文本'
            empty=case=='空库'
            display.lib.images={} if empty else images
            display.lib.rows=[] if empty else [['测试分类'*8,'长文字卡片'*100]] if long else rows
            display.player.track={} if empty else dict(id='sample',title='歌名'*90 if long else '单屏测试',
                artist='独立检查',app='模拟播放器',playing=False,pos=7,duration=60,rate=1,sampled=time.time())
            display.player.lyric=dict(lines=[[0,'测试第一行'],[5,'长句'*60 if long else '当前同步行'],[10,'测试下一行']],plain='')
            display.wake.set()
            return True

        @site.get('/check')
        async def check():
            return HTMLResponse(Path(__file__).with_suffix('.html').read_text(encoding='utf8'))

        config = uvicorn.Config(site, host='127.0.0.1', port=18765, proxy_headers=False,
                                access_log=False, log_level='warning', ws='websockets-sansio')
        server = uvicorn.Server(config)
        loop = asyncio.create_task(display.push())
        try:
            await server.serve()
        finally:
            loop.cancel()
            await asyncio.gather(loop, return_exceptions=True)
            display.db.close()


if __name__ == '__main__':
    asyncio.run(main())
