import asyncio,httpx
from services.weather import cities
async def verify():
    try:
        print('city count',len(await cities('Beijing')))
    except Exception as e:
        print(type(e).__name__,str(e)[:150])
    async with httpx.AsyncClient(timeout=10,headers={'User-Agent':'TOY-DASHBOARD/1.0 (http://localhost:8765/)'}) as c:
        for url in ['https://api.open-meteo.com/v1/forecast?latitude=39.90&longitude=116.40&current=temperature_2m,weather_code&timeformat=unixtime',
                    'https://lrclib.net/api/search?track_name=Yellow&artist_name=Coldplay']:
            try:
                r=await c.get(url)
                print(r.status_code,r.json()['current'] if 'meteo' in url else len(r.json()))
            except Exception as e:
                print(type(e).__name__,str(e)[:150])
asyncio.run(verify())
