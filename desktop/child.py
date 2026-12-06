"""Omotač posla: python -m desktop.child <modul> [argumenti…]

Pokreće modul kao `python -m <modul>`, a u pozadini prati proces programa za računar (PID u GUITARLAB_PARENT_PID).
Kad program nestane (zatvoren prozor konzole, pad), posao se ugasi, umjesto da razdvajanje radi dalje bez prozora.
Ne čita stdin: na Windowsu nit koja čeka na stdin blokira uvoz numpy/torch. Samo standardna biblioteka: radi i iz .venv-sep.
"""
import os
import runpy
import sys
import threading
import time
import traceback

PARENT_ENV = "GUITARLAB_PARENT_PID"


def alive(pid: int) -> bool:
    """Da li proces s tim PID-om još radi."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.OpenProcess.restype = wintypes.HANDLE
        k32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        k32.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
        k32.CloseHandle.argtypes = (wintypes.HANDLE,)
        h = k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        try:
            code = wintypes.DWORD()
            return bool(k32.GetExitCodeProcess(h, ctypes.byref(code))) and code.value == 259  # STILL_ACTIVE
        finally:
            k32.CloseHandle(h)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _watch(pid: int) -> None:
    while alive(pid):
        time.sleep(1.0)
    os._exit(3)


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit("upotreba: python -m desktop.child <modul> [argumenti]")
    parent = os.environ.get(PARENT_ENV, "")
    if parent.isdigit():
        threading.Thread(target=_watch, args=(int(parent),), daemon=True).start()
    module, sys.argv = sys.argv[1], sys.argv[1:]
    code = 0
    try:
        runpy.run_module(module, run_name="__main__", alter_sys=True)
    except SystemExit as e:
        if isinstance(e.code, int):
            code = e.code
        elif e.code is not None:
            print(e.code, file=sys.stderr)
            code = 1
    except BaseException:
        traceback.print_exc()
        code = 1
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(code)  # bez čekanja niti koja prati program


if __name__ == "__main__":
    main()
