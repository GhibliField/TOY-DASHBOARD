import comtypes
from pycaw.pycaw import AudioUtilities

def volume(level=None):
    comtypes.CoInitializeEx()
    try:
        endpoint = AudioUtilities.GetSpeakers().EndpointVolume
        if level is not None:
            endpoint.SetMasterVolumeLevelScalar(level/100, None)
            endpoint.SetMute(level == 0, None)
        return 0 if endpoint.GetMute() else round(endpoint.GetMasterVolumeLevelScalar()*100)
    except Exception:
        return None
    finally:
        comtypes.CoUninitialize()
