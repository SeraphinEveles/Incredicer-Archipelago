"""Finding, reading and writing the game process on Windows."""
import ctypes
import os
from ctypes import wintypes

EXE_NAME = "incredicer.exe"
PROCESS_ACCESS = 0x0008 | 0x0010 | 0x0020 | 0x0400     # VM_OPERATION, VM_READ, VM_WRITE, QUERY_INFORMATION
PAGE_EXECUTE_READWRITE = 0x40
STILL_ACTIVE = 259


class ProcessGone(Exception):
    pass


class _ProcessEntry(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD),
                ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                ("pcPriClassBase", wintypes.LONG), ("dwFlags", wintypes.DWORD), ("szExeFile", wintypes.WCHAR * 260)]


def _kernel32() -> "ctypes.WinDLL":
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    k.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    k.Process32FirstW.argtypes = k.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_ProcessEntry)]
    k.OpenProcess.restype = wintypes.HANDLE
    k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    k.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    k.ReadProcessMemory.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
                                    ctypes.POINTER(ctypes.c_size_t)]
    k.WriteProcessMemory.argtypes = k.ReadProcessMemory.argtypes
    k.VirtualProtectEx.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD,
                                   ctypes.POINTER(wintypes.DWORD)]
    k.FlushInstructionCache.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_size_t]
    k.K32EnumProcessModulesEx.argtypes = [wintypes.HANDLE, ctypes.POINTER(ctypes.c_void_p), wintypes.DWORD,
                                          ctypes.POINTER(wintypes.DWORD), wintypes.DWORD]
    return k


def find_processes() -> list[int]:
    """Process ids of every running Incredicer."""
    k = _kernel32()
    snapshot = k.CreateToolhelp32Snapshot(0x2, 0)
    found: list[int] = []
    entry = _ProcessEntry()
    entry.dwSize = ctypes.sizeof(entry)
    more = k.Process32FirstW(snapshot, ctypes.byref(entry))
    while more:
        if entry.szExeFile.lower() == EXE_NAME:
            found.append(entry.th32ProcessID)
        more = k.Process32NextW(snapshot, ctypes.byref(entry))
    k.CloseHandle(snapshot)
    return found


class WindowsMemory:
    def __init__(self, pid: int) -> None:
        self.k = _kernel32()
        self.pid = pid
        self.handle = self.k.OpenProcess(PROCESS_ACCESS, False, pid)
        if not self.handle:
            raise ProcessGone(f"Could not open process {pid} (error {ctypes.get_last_error()}).")
        module = ctypes.c_void_p()
        needed = wintypes.DWORD()
        if not self.k.K32EnumProcessModulesEx(self.handle, ctypes.byref(module), ctypes.sizeof(module),
                                              ctypes.byref(needed), 3) or not module.value:
            self.close()
            raise ProcessGone("The game is still starting.")
        self.base: int = module.value

    def close(self) -> None:
        if self.handle:
            self.k.CloseHandle(self.handle)
            self.handle = None

    def is_alive(self) -> bool:
        code = wintypes.DWORD()
        return bool(self.handle and self.k.GetExitCodeProcess(self.handle, ctypes.byref(code))
                    and code.value == STILL_ACTIVE)

    def read(self, address: int, size: int) -> bytes:
        buffer = ctypes.create_string_buffer(size)
        done = ctypes.c_size_t()
        if not self.k.ReadProcessMemory(self.handle, address, buffer, size, ctypes.byref(done)) or done.value != size:
            raise ProcessGone(f"Reading the game's memory failed (error {ctypes.get_last_error()}).")
        return buffer.raw

    def write(self, address: int, data: bytes) -> None:
        done = ctypes.c_size_t()
        if not self.k.WriteProcessMemory(self.handle, address, data, len(data), ctypes.byref(done)) \
                or done.value != len(data):
            raise ProcessGone(f"Writing the game's memory failed (error {ctypes.get_last_error()}).")

    def write_code(self, address: int, data: bytes) -> None:
        old = wintypes.DWORD()
        if not self.k.VirtualProtectEx(self.handle, address, len(data), PAGE_EXECUTE_READWRITE, ctypes.byref(old)):
            raise ProcessGone(f"Patching the game failed (error {ctypes.get_last_error()}).")
        try:
            self.write(address, data)
        finally:
            self.k.VirtualProtectEx(self.handle, address, len(data), old.value, ctypes.byref(old))
            self.k.FlushInstructionCache(self.handle, address, len(data))


def steam_install() -> str | None:
    """Looks through the Steam libraries for the game."""
    import re
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
            steam = winreg.QueryValueEx(key, "SteamPath")[0]
    except OSError:
        return None
    libraries = [steam]
    try:
        with open(os.path.join(steam, "steamapps", "libraryfolders.vdf"), encoding="utf-8") as f:
            libraries += [path.replace("\\\\", "\\") for path in re.findall(r'"path"\s+"([^"]+)"', f.read())]
    except OSError:
        pass
    for library in libraries:
        exe = os.path.join(library, "steamapps", "common", "Incredicer", "Incredicer.exe")
        if os.path.isfile(exe):
            return os.path.normpath(exe)
    return None
