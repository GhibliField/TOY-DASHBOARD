import asyncio, hashlib, re, time
from winrt.windows.storage.streams import DataReader
from native.probe import Manager

def window_time():
    import uiautomation as ui
    with ui.UIAutomationInitializerInThread():
        window=ui.WindowControl(searchDepth=1,ClassName='OrpheusBrowserHost')
        if not window.Exists(0,0):
            return None
        values=[]
        for i,(control,_) in enumerate(ui.WalkControl(window,maxDepth=12)):
            if i>450:
                break
            m=re.fullmatch(r'(\d{1,3}):(\d\d)(?:\s*/\s*(\d+):(\d\d))?',control.Name or '')
            if m:
                values.append(int(m[1])*60+int(m[2]))
                if m[3]:
                    values.append(int(m[3])*60+int(m[4]))
                if len(values)==2:
                    return values if values[0]<=values[1] else None

async def cover(ref):
    with await ref.open_read_async() as stream:
        if 0<stream.size<=5000000:
            with DataReader(stream) as reader:
                n=await reader.load_async(stream.size)
                buf=bytearray(n)
                reader.read_bytes(buf)
                return bytes(buf)

class Monitor:
    def __init__(self,player):
        self.player=player
        self.start={}
        self.generation=0
        self.manager=None
        self.next_cover=0
        self.art_task=None

    async def load_cover(self,key,ref):
        try:
            data=await asyncio.wait_for(cover(ref),3)
        except Exception:
            return
        if data and self.player.track.get('id')==key:
            self.player.cover=data
            self.player.board.wake.set()

    async def sample(self):
        if self.manager is None:
            self.manager=await Manager.request_async()
        self.generation+=1
        choices=[]
        playing={}
        for s in self.manager.get_sessions():
            name=s.source_app_user_model_id.lower()
            app='Spotify' if 'spotify' in name else '网易云音乐' if 'cloudmusic' in name or 'neteasemusic' in name else None
            if not app:
                continue
            info=s.get_playback_info()
            status=info.playback_status.name.lower()
            if status not in ('playing','paused'):
                continue
            live=status=='playing'
            if live:
                playing[name]=self.start.get(name,self.generation)
            choices.append(((live,playing.get(name,0),app==self.player.track.get('app')),app,s,info))
        self.start=playing
        if not choices:
            if self.player.track:
                self.player.accept({})
            return
        (live,_,_),app,s,info=max(choices,key=lambda x:x[0])
        p=await s.try_get_media_properties_async()
        if not p.title:
            self.player.accept({})
            return
        tl=s.get_timeline_properties()
        duration=round(tl.end_time.total_seconds())
        rate=info.playback_rate or 1
        try:
            age=time.time()-tl.last_updated_time.timestamp()
        except (OverflowError,ValueError,OSError):
            age=float('inf')
        pos=tl.position.total_seconds()
        if duration<=0 or pos<0 or pos>duration or (live and (age>duration+2 or age < -3)):
            pos=None
            if app=='网易云音乐':
                try:
                    result=await asyncio.to_thread(window_time)
                    if result:
                        pos,duration=result
                except Exception:
                    pass
        elif live:
            pos=min(duration,pos+max(0,age)*rate)
        fields=dict(app=app,title=p.title,artist=p.artist or '',album=p.album_title or '',duration=max(0,duration))
        key=hashlib.sha256(repr(fields).encode()).hexdigest()
        if key!=self.player.track.get('id'):
            self.next_cover=0
        self.player.accept(dict(**fields,id=key,playing=live,pos=pos,rate=rate,sampled=time.time()))
        if p.thumbnail and not self.player.cover and time.monotonic()>=self.next_cover:
            self.next_cover=time.monotonic()+10
            if self.art_task and not self.art_task.done():
                self.art_task.cancel()
            self.art_task=asyncio.create_task(self.load_cover(key,p.thumbnail))

    async def run(self):
        while True:
            try:
                await asyncio.wait_for(self.sample(),4)
            except Exception:
                self.manager=None
                self.player.accept({})
                await asyncio.sleep(2)
            await asyncio.sleep(.75)
