import asyncio, os, socket, signal, sys
from contextlib import nullcontext
import psutil, qrcode, uvicorn
from server.app import Dashboard,routes

class LocalServer(uvicorn.Server):
    def capture_signals(self):
        return nullcontext()

def urls(port):
    stats=psutil.net_if_stats()
    return sorted({f'http://{addr.address}:{port}/' for name,items in psutil.net_if_addrs().items()
                   if name in stats and stats[name].isup for addr in items
                   if addr.family==socket.AF_INET and not addr.address.startswith(('127.','169.254.'))})

async def main():
    port=int(os.getenv('TOY_PORT','8765'))
    local=int(os.getenv('TOY_ADMIN_PORT','8766'))
    b=Dashboard()
    d,a=routes(b,local,port)
    servers=[]
    for app,host,num in [(d,'0.0.0.0',port),(a,'127.0.0.1',local)]:
        config=uvicorn.Config(app,host=host,port=num,proxy_headers=False,access_log=False,
            log_level='warning',ws_max_size=4096,ws='websockets-sansio',timeout_graceful_shutdown=3)
        servers.append(LocalServer(config))
    for server in servers:
        with socket.socket() as sock:
            try:
                sock.bind((server.config.host,server.config.port))
            except OSError:
                print(f'端口 {server.config.port} 被占用或无权限，请确认是否已启动，或修改 TOY_PORT / TOY_ADMIN_PORT。')
                b.db.close()
                raise SystemExit(1)
    if port==local:
        raise SystemExit('看板与管理端口必须不同')
    print(f'本机管理 http://127.0.0.1:{local}/  看板 http://127.0.0.1:{port}/')
    print('仅在可信网络运行。无法连接请检查端口、防火墙和 Wi-Fi 客户端隔离。按 Ctrl+C 停止。')
    for url in urls(port):
        print(url)
        qr=qrcode.QRCode(border=2)
        qr.add_data(url)
        qr.print_ascii(invert=True)
    def stop(*_):
        for s in servers:
            s.should_exit=True
    @a.post('/stop')
    async def request_stop():
        stop()
        return True

    signal.signal(signal.SIGINT,stop)
    jobs=[asyncio.create_task(c) for c in (b.poll(),b.monitor.run(),b.weather.run(),b.push())]
    try:
        await asyncio.gather(*(s.serve() for s in servers))
    finally:
        for job in jobs:
            job.cancel()
        await asyncio.gather(*jobs,return_exceptions=True)
        b.db.close()

if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8',errors='replace',line_buffering=True)
    asyncio.run(main())
