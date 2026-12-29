"""Single-instance lock using a Windows mutex, with a lock-file fallback."""
from __future__ import annotations

import atexit
import logging
import os
import sys
from pathlib import Path

from slidecapture.paths import ensure_app_dirs, lock_path, watchdog_lock_path

log = logging.getLogger(__name__)

ERROR_ALREADY_EXISTS = 183
_handles: list[object] = []


class InstanceLock:
    def __init__(self, name: str, file_path: Path):
        self.name = name
        self.file_path = file_path
        self._mutex = None
        self._fd = None
        self.acquired = False

    def acquire(self) -> bool:
        ensure_app_dirs()
        if sys.platform == "win32":
            return self._acquire_mutex()
        return self._acquire_file()

    def _acquire_mutex(self) -> bool:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.CreateMutexW(None, False, self.name)
        last_error = kernel32.GetLastError()
        if not handle:
            log.error("CreateMutex failed for %s", self.name)
            return self._acquire_file()
        if last_error == ERROR_ALREADY_EXISTS:
            kernel32.CloseHandle(handle)
            return False
        self._mutex = handle
        self.acquired = True
        _handles.append(self)
        return True

    def _acquire_file(self) -> bool:
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(str(self.file_path), os.O_CREAT | os.O_RDWR)
        try:
            if sys.platform == "win32":
                import msvcrt

                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(fd)
            return False
        os.ftruncate(fd, 0)
        os.write(fd, str(os.getpid()).encode("ascii"))
        self._fd = fd
        self.acquired = True
        _handles.append(self)
        return True

    def release(self) -> None:
        if self._mutex is not None and sys.platform == "win32":
            import ctypes

            ctypes.windll.kernel32.ReleaseMutex(self._mutex)
            ctypes.windll.kernel32.CloseHandle(self._mutex)
            self._mutex = None
        if self._fd is not None:
            try:
                if sys.platform == "win32":
                    import msvcrt

                    os.lseek(self._fd, 0, os.SEEK_SET)
                    msvcrt.locking(self._fd, msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(self._fd, fcntl.LOCK_UN)
            except OSError:
                pass
            os.close(self._fd)
            self._fd = None
        self.acquired = False


def acquire_app_lock() -> InstanceLock | None:
    lock = InstanceLock("Local\\SlideCaptureApp", lock_path())
    return lock if lock.acquire() else None


def acquire_watchdog_lock() -> InstanceLock | None:
    lock = InstanceLock("Local\\SlideCaptureWatchdog", watchdog_lock_path())
    return lock if lock.acquire() else None


def _release_all() -> None:
    for lock in list(_handles):
        try:
            lock.release()
        except Exception:
            pass


atexit.register(_release_all)
