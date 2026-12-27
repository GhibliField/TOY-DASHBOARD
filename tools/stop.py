import os,httpx,time

url='http://127.0.0.1:'+str(int(os.getenv('TOY_ADMIN_PORT','8766')))
with httpx.Client(base_url=url,trust_env=False,timeout=3) as client:
    try:
        csrf=client.get('/settings').raise_for_status().json()['csrf']
        client.post('/stop',headers={'origin':url,'x-csrf':csrf}).raise_for_status()
        for _ in range(30):
            time.sleep(.2)
            client.get('/settings')
    except httpx.ConnectError:
        print('Service stopped')
    else:
        raise SystemExit('Please check service status')
