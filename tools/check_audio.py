"""Explicit real endpoint test only. Stop playback before running."""
from native.audio import volume
from pycaw.pycaw import AudioUtilities as A

def quiet():
    return not any(s.State==1 for s in A.GetAllSessions())

if __name__=='__main__':
    device=A.GetSpeakers()
    ep=device.EndpointVolume
    level,mute=ep.GetMasterVolumeLevelScalar(),ep.GetMute()
    if not quiet():
        raise SystemExit('Active audio, skip test')
    try:
        for value in range(0,101,20):
            if not quiet() or device.id!=A.GetSpeakers().id:
                raise SystemExit('Output changed, stopping')
            result=volume(value)
            print(value,result)
            assert result==value
    finally:
        ep.SetMasterVolumeLevelScalar(level,None)
        ep.SetMute(mute,None)
        print('restored',level,ep.GetMasterVolumeLevelScalar(),mute,ep.GetMute())
