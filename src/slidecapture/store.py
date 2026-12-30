"""Detect the Microsoft Store (MSIX) build. The Store handles its updates and startup setting."""
from __future__ import annotations

import sys
from functools import lru_cache

ERROR_SUCCESS = 0
ERROR_INSUFFICIENT_BUFFER = 122


@lru_cache(maxsize=1)
def package_family_name() -> str | None:
    """Return this process's package family name, or None when it is not packaged."""
    if sys.platform != "win32":
        return None
    try:
        import ctypes

        get_name = ctypes.windll.kernel32.GetCurrentPackageFamilyName
        length = ctypes.c_uint32(0)
        if get_name(ctypes.byref(length), None) != ERROR_INSUFFICIENT_BUFFER:
            return None
        buf = ctypes.create_unicode_buffer(length.value)
        if get_name(ctypes.byref(length), buf) != ERROR_SUCCESS:
            return None
        return buf.value or None
    except (AttributeError, OSError):
        return None


def is_store_build() -> bool:
    return package_family_name() is not None
