"""Use MTA before pycaw imports comtypes. WinRT thumbnails need asynchronous
callbacks on a server thread without a Windows UI message pump.
"""
import sys

sys.coinit_flags = 0  # COINIT_MULTITHREADED
