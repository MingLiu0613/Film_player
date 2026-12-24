"""Configure Qt before the process creates its first multimedia object."""
import os
from pathlib import Path
import sys

import PySide6


def configure_media_backend():
    os.environ['QT_MEDIA_BACKEND'] = 'ffmpeg'
    if sys.platform == 'win32':
        # Qt loads the plugin lazily from plugins/multimedia. Its av*.dll
        # dependencies live beside PySide6, both in the wheel and in the exe.
        # Keep the directory registered without changing the user's PATH.
        return os.add_dll_directory(str(Path(PySide6.__file__).resolve().parent))
