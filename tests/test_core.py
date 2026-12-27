import pytest
from contextlib import ExitStack
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from server.core import Board, apps

def test_sessions(tmp_path):
    calls=[]
    b=Board(tmp_path,lambda v:calls.append(v) or v)
    d,a=apps(b)
    @a.get('/settings')
    async def settings():
        return {}
    client=TestClient(d)
    def enter(op='claim', token=None):
        w=stack.enter_context(client.websocket_connect('/live',headers={'origin':'http://testserver'}))
        w.send_json(dict(op=op,token=token))
        return w,w.receive_json()['token'],w.receive_json()
    with client, ExitStack() as stack:
        w,t,_=enter()
        for v in range(0,101,20):
            w.send_json(dict(op='volume',value=v))
            assert w.receive_json()['volume']==v
        w.send_json(dict(op='volume',value=23))
        assert 'error' in w.receive_json()
        w.receive_json()
        w.send_json(dict(op='effects',value=False))
        assert w.receive_json()['effects']==False
        new,n,s=enter()
        assert s['effects']==False and n!=t
        with pytest.raises(WebSocketDisconnect):
            w.receive_json()
        with pytest.raises(WebSocketDisconnect):
            enter('resume',t)
        assert enter('resume',n)[2]['effects']==False
        assert calls==list(range(0,101,20))
        assert client.get('/settings').status_code==404
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect('/live',headers={'origin':'https://evil.example'}):
                pass
    assert TestClient(a,base_url='http://localhost:8766').get('/settings').status_code==403
    local=TestClient(a,base_url='http://localhost:8766',client=('127.0.0.1',1))
    assert local.get('/settings').status_code==200
    assert local.post('/settings').status_code==403
    assert local.get('/settings',headers={'host':'other'}).status_code==403
    b.db.close()


def test_replaced_socket_cannot_write_after_queued_frame(tmp_path):
    """Deliver an in-flight write after the new claim, before the old close finishes."""
    import asyncio

    class Socket:
        headers={'host':'example.test:8765','origin':'http://example.test:8765'}

        def __init__(self):
            self.inbox=asyncio.Queue()
            self.outbox=asyncio.Queue()
            self.inbox.put_nowait({'op':'claim'})
            self.retired=asyncio.Event()

        async def accept(self):
            pass

        async def receive_json(self):
            return await self.inbox.get()

        async def send_json(self, msg):
            self.outbox.put_nowait(msg)

        async def close(self,code):
            assert code==4001
            self.retired.set()

    async def run():
        calls=[]
        board=Board(tmp_path,lambda value:calls.append(value) or value)
        try:
            async with asyncio.timeout(4):
                for op,value in [('volume',100),('effects',False)]:
                    first,second=Socket(),Socket()
                    task=asyncio.create_task(board.connect(first))
                    await first.outbox.get()
                    await first.outbox.get()
                    owner=asyncio.create_task(board.connect(second))
                    await second.outbox.get()
                    await second.outbox.get()
                    first.inbox.put_nowait(dict(op=op,value=value))
                    await task
                    await first.retired.wait()
                    assert board.peer is second and board.cfg['effects']==True and calls==[]
                    second.inbox.put_nowait(dict(op='sync'))
                    assert (await second.outbox.get())['effects']==True
                    owner.cancel()
                    await asyncio.gather(owner,return_exceptions=True)
        finally:
            board.db.close()
    asyncio.run(run())
