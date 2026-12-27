"""Opt-in live acceptance test. Claims the board and changes Spotify playback."""
import asyncio
import io
import json
import os
import time
from native.media import Manager
from PIL import Image
import httpx
from websockets.asyncio.client import connect


async def run():
    manager=await Manager.request_async()
    s=next(x for x in manager.get_sessions() if 'spotify' in x.source_app_user_model_id.lower())
    host='127.0.0.1:'+os.getenv('TOY_PORT','8765')
    origin='http://'+host
    async with connect('ws://'+host+'/live',origin=origin,proxy=None) as ws:
        await ws.send(json.dumps({'op':'claim'}))
        token=json.loads(await ws.recv())['token']

        async def until(label,condition,timeout=8):
            start=time.monotonic()
            async with asyncio.timeout(timeout):
                while True:
                    state=json.loads(await ws.recv())
                    t=state.get('track',{})
                    if t.get('app')!='Spotify' or not condition(t,state):
                        continue
                    elapsed=time.monotonic()-start
                    lines=state['lyric']['lines']
                    pos=t['pos']
                    index=sum(line[0]<=pos for line in lines)
                    print(label,round(elapsed,3),t['title'],t['artist'],t['playing'],round(pos,3),
                          'line',index,'of',len(lines),'art',state['cover'])
                    return state

        async def check_art():
            st=await until('art',lambda t,a:a['cover'])
            async with httpx.AsyncClient(trust_env=False) as client:
                r=await client.get(origin+'/media/'+st['track']['id'],headers={'X-Session':token})
                img=Image.open(io.BytesIO(r.raise_for_status().content))
                img.load()
                print(img.format,img.size)

        first=await until('start',lambda t,a:t['playing'])
        await check_art()
        for target in (30,120):
            if not await s.try_change_playback_position_async(target*10000000):
                raise RuntimeError('seek rejected')
            await until('seek',lambda t,a:abs(t['pos']-target)<3)
        if not await s.try_pause_async():
            raise RuntimeError('pause rejected')
        try:
            paused=await until('pause',lambda t,a:not t['playing'])
            later=await until('hold',lambda t,a:a['sent']>=paused['sent']+5)
            assert later['track']['pos']==paused['track']['pos']
        finally:
            await s.try_play_async()
        await until('resume',lambda t,a:t['playing'])
        await until('advance',lambda t,a:t['pos']>paused['track']['pos']+3)
        if not await s.try_skip_next_async():
            raise RuntimeError('next rejected')
        new=await until('next',lambda t,a:t['id']!=first['track']['id'])
        assert not first['lyric']['lines'] or new['lyric']!=first['lyric']
        await check_art()
        await until('new track',lambda t,a:a['sent']>=new['sent']+5)


if __name__=='__main__':
    asyncio.run(run())
