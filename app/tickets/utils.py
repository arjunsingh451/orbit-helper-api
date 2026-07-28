# External dependencies
from datetime import datetime
import os
import sys

# Internal dependencies
from app.shared.config import get_settings
from .exceptions import DLLNotFoundException

config = get_settings()


def prettify_header(header: str) -> str:
    if "[" in header and "]" in header:
        return header.split("[", 1)[1].split("]", 1)[0]
    return header.strip("[]")


def get_connection_builder():
    if not os.path.exists(config.SSAS_ADOMD_DLL_PATH):
        raise DLLNotFoundException(
            f"ADOMD.NET DLL not found at: {config.SSAS_ADOMD_DLL_PATH}"
        )

    dll_dir = os.path.dirname(config.SSAS_ADOMD_DLL_PATH)
    if dll_dir not in sys.path:
        sys.path.append(dll_dir)

    from pyadomd import Pyadomd

    return Pyadomd
