"""Isolated loopback check. No production data, media sessions or paid requests."""
import argparse
import asyncio
import json
import socket
import tempfile
import time
from pathlib import Path

import uvicorn
import websockets

from server.app import Dashboard, routes


async def exercise(origin, rounds, seconds):
    async def connect(token=None):
        ws = await websockets.connect('ws://' + origin + '/live', origin='http://' + origin,
                                      proxy=None, open_timeout=4, close_timeout=2)
        first = dict(op='resume', token=token) if token else dict(op='claim')
        await ws.send(json.dumps(first))
        return ws

    async def receive(ws):
        return json.loads(await asyncio.wait_for(ws.recv(), 5))

    ws = await connect()
    token = (await receive(ws))['token']
    await receive(ws)
    for i in range(rounds):
        effect = bool(i % 2)
        await ws.send(json.dumps(dict(op='effects', value=effect)))
        while (await receive(ws))['effects'] != effect:
            pass
        old = ws
        if i % 2:
            await old.close()
            ws = await connect(token)
        else:
            ws = await connect()
            await asyncio.wait_for(old.wait_closed(), 5)
            assert old.close_code == 4001
        fresh = (await receive(ws))['token']
        assert fresh != token and (await receive(ws))['effects'] == effect
        async with await connect(token) as stale:
            await asyncio.wait_for(stale.wait_closed(), 5)
            assert stale.close_code == 4001
        token = fresh

    start = time.monotonic()
    count = last = 0
    async with ws:
        while time.monotonic() - start < seconds:
            frame = await receive(ws)
            assert frame['seq'] > last and frame['effects'] == effect
            last = frame['seq']
            count += 1
    print(f'{rounds} sessions, {rounds} stale resumes refused, '
          f'{time.monotonic()-start:.2f}s, {count} ordered snapshots')


async def run(rounds, seconds):
    with tempfile.TemporaryDirectory(prefix='toy-smoke-') as temp, socket.socket() as sock:
        board = Dashboard(Path(temp), audio=lambda value=None: 16)
        display, _ = routes(board)
        sock.bind(('127.0.0.1', 0))
        origin = '127.0.0.1:' + str(sock.getsockname()[1])
        cfg = uvicorn.Config(display, host='127.0.0.1', port=0, access_log=False,
                             ws='websockets-sansio', log_level='warning', proxy_headers=False)
        server = uvicorn.Server(cfg)
        worker = asyncio.create_task(server.serve(sockets=[sock]))
        push = asyncio.create_task(board.push())
        try:
            async with asyncio.timeout(6):
                while not server.started:
                    if worker.done():
                        await worker
                        raise RuntimeError('Loopback service failed to start')
                    await asyncio.sleep(.02)
            async with asyncio.timeout(seconds+rounds*3+10):
                await exercise(origin, rounds, seconds)
        finally:
            server.should_exit = True
            push.cancel()
            await asyncio.gather(push, worker, return_exceptions=True)
            board.db.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rounds', type=int, default=100)
    parser.add_argument('--seconds', type=int, default=60)
    args = parser.parse_args()
    if args.rounds < 1 or args.seconds < 1:
        parser.error('rounds and seconds must be positive')
    asyncio.run(run(args.rounds, args.seconds))
