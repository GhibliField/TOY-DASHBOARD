import asyncio, json, secrets, sqlite3, time
from pathlib import Path
from fastapi import FastAPI, Request, WebSocket, HTTPException, WebSocketDisconnect
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from native.audio import volume

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = dict(effects=True, photo=30, card=15, city='', lat=0, lon=0)

class Board:
    def __init__(self, folder=ROOT/'data', audio=volume):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.folder/'board.sqlite', check_same_thread=False)
        self.db.execute('CREATE TABLE IF NOT EXISTS kv(k PRIMARY KEY,v)')
        saved = self.get('settings', {})
        self.cfg = {key: saved.get(key, default) for key, default in DEFAULT.items()}
        self.csrf = secrets.token_urlsafe()
        self.token = self.peer = None
        self.seq = 0
        self.audio = audio
        self.level = None
        self.wake = asyncio.Event()

    def get(self, key, default=None):
        row = self.db.execute('SELECT v FROM kv WHERE k=?',(key,)).fetchone()
        return json.loads(row[0]) if row else default

    def put(self, key, value):
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO kv VALUES (?,?)',(key,json.dumps(value)))

    def update(self, **changes):
        self.put('settings', self.cfg | changes)
        self.cfg.update(changes)
        self.wake.set()

    def snapshot(self):
        self.seq += 1
        return dict(seq=self.seq, sent=time.time(), clock=time.strftime('%Y-%m-%dT%H:%M:%S'),
                    volume=self.level, effects=self.cfg['effects'])

    def control(self, msg):
        op, v = msg.get('op'), msg.get('value')
        if op=='effects' and type(v) is bool:
            if v != self.cfg['effects']:
                self.update(effects=v)
        elif op=='volume' and type(v) is int and v in range(0,101,20):
            self.level = self.audio(v)
            if self.level is None:
                return '无法读取音频设备'
        elif op!='sync':
            return '无效操作'

    def authorize(self, req):
        if not self.token or req.headers.get('x-session') != self.token:
            raise HTTPException(403)

    async def connect(self, ws):
        if ws.headers.get('origin') != 'http://'+ws.headers['host']:
            return await ws.close(1008)
        await ws.accept()
        try:
            first = await asyncio.wait_for(ws.receive_json(), 8)
            if not isinstance(first,dict):
                return
            if first.get('op')=='claim':
                self.token = secrets.token_urlsafe()
            elif not self.token or first.get('op')!='resume' or first.get('token')!=self.token:
                return await ws.close(4001)
            if first.get('op')=='resume':
                self.token=secrets.token_urlsafe()
            old, self.peer = self.peer, ws
            if old:
                asyncio.create_task(retire(old))
            await ws.send_json(dict(token=self.token))
            while self.peer is ws:
                await ws.send_json(self.snapshot())
                msg = await ws.receive_json()
                if self.peer is not ws:
                    break
                error = self.control(msg) if isinstance(msg,dict) else '无效请求'
                if error:
                    await ws.send_json(dict(error=error))
        except (WebSocketDisconnect, RuntimeError, ValueError, TimeoutError, OSError):
            pass
        finally:
            if self.peer is ws:
                self.peer = None

    async def push(self):
        while True:
            self.wake.clear()
            ws = self.peer
            if ws:
                try:
                    await asyncio.wait_for(ws.send_json(self.snapshot()),3)
                except (OSError, RuntimeError, TimeoutError):
                    if self.peer is ws:
                        self.peer = None
                    await retire(ws)
            try:
                await asyncio.wait_for(self.wake.wait(),1)
            except TimeoutError:
                pass

async def retire(ws):
    try:
        await ws.close(4001)
    except (OSError,RuntimeError):
        pass

def apps(board, port=8766):
    display, admin = [FastAPI(openapi_url=None,docs_url=None,redoc_url=None) for _ in range(2)]
    for app, name in ((display,'display'),(admin,'admin')):
        folder = ROOT/'web'/name
        app.mount('/ui',StaticFiles(directory=folder))
        app.mount('/shared',StaticFiles(directory=ROOT/'web/shared'))
        def home(path):
            async def index():
                return FileResponse(path)
            return index
        app.add_api_route('/',home(folder/'index.html'),methods=['GET'])

    @display.middleware('http')
    async def frame_guard(req:Request, call_next):
        res=await call_next(req)
        res.headers['Content-Security-Policy']="frame-ancestors 'self'"
        res.headers['X-Content-Type-Options']='nosniff'
        return res

    @admin.middleware('http')
    async def guard(req:Request, call_next):
        host = req.headers.get('host')
        origin = req.headers.get('origin')
        if (not req.client or req.client.host!='127.0.0.1'
            or host not in (f'localhost:{port}',f'127.0.0.1:{port}')
            or origin and origin!='http://'+host
            or req.method!='GET' and (not origin or req.headers.get('x-csrf')!=board.csrf)):
            return PlainTextResponse('仅限本机管理',403)
        res = await call_next(req)
        res.headers['X-Frame-Options']='DENY'
        res.headers['Cache-Control']='no-store'
        return res

    @display.websocket('/live')
    async def live(ws:WebSocket):
        await board.connect(ws)
    return display, admin
