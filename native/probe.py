import asyncio, time
from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as Manager
from pycaw.pycaw import AudioUtilities

async def probe():
    manager = await Manager.request_async()
    for _ in range(3):
        sessions = manager.get_sessions()
        print("sessions", len(sessions))
        for s in sessions:
            if any(k in s.source_app_user_model_id.lower() for k in ('spotify','cloudmusic','netease')):
                p = await s.try_get_media_properties_async()
                print(s.source_app_user_model_id, bool(p.title), bool(p.artist), bool(p.thumbnail),
                      s.get_playback_info().playback_status, s.get_timeline_properties().position, time.time())
        await asyncio.sleep(1)
    print("volume", AudioUtilities.GetSpeakers().EndpointVolume.GetMasterVolumeLevelScalar())

if __name__ == "__main__":
    asyncio.run(probe())
