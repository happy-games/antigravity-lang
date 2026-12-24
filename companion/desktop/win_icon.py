"""Embed the application ICO in a fresh copy of the Electron Windows runtime."""
import ctypes as c
from pathlib import Path
import struct
from tempfile import TemporaryDirectory


def apply_icon(runtime, icon):
    data = icon.read_bytes()
    count = struct.unpack_from('<H',data,4)[0]
    group = bytearray(data[:6])
    resources = []
    for i in range(count):
        start = 6+16*i
        length, offset = struct.unpack_from('<II',data,start+8)
        group.extend(data[start:start+12]+struct.pack('<H',i+1))
        resources.append((3,i+1,data[offset:offset+length]))
    resources.append((14,1,bytes(group)))
    api=c.WinDLL('kernel32',use_last_error=True)
    api.BeginUpdateResourceW.argtypes=[c.c_wchar_p,c.c_int]
    api.BeginUpdateResourceW.restype=c.c_void_p
    api.UpdateResourceW.argtypes=[c.c_void_p,c.c_void_p,c.c_void_p,c.c_ushort,c.c_void_p,c.c_uint]
    api.EndUpdateResourceW.argtypes=[c.c_void_p,c.c_int]
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/'Companion.exe'
        path.write_bytes(runtime)
        handle=api.BeginUpdateResourceW(str(path),False)
        if not handle:
            raise c.WinError(c.get_last_error())
        try:
            for kind,idx,payload in resources:
                if not api.UpdateResourceW(handle,kind,idx,1033,payload,len(payload)):
                    raise c.WinError(c.get_last_error())
        except BaseException:
            api.EndUpdateResourceW(handle,True)
            raise
        if not api.EndUpdateResourceW(handle,False):
            raise c.WinError(c.get_last_error())
        return path.read_bytes()
