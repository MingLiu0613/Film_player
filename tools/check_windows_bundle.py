"""Load the packaged native dependencies in a fresh Python process, no UI."""
import ctypes
import json
import os
import sys
from pathlib import Path


def main():
    if sys.platform != 'win32':
        raise SystemExit('This DLL probe is Windows-only; use README on macOS.')
    latest = Path('dist/latest-build.txt')
    executable = Path(latest.read_text(encoding='utf-8').strip()) if latest.exists() else Path('dist/BasketballFilm/BasketballFilm.exe')
    if not executable.resolve().is_relative_to(Path('dist').resolve()):
        raise SystemExit('Build path must remain inside dist')
    base = executable.resolve().parent / '_internal'
    directories = [os.add_dll_directory(str(base / part)) for part in ('', 'PySide6', 'shiboken6')]
    handles = []
    result = {}
    for name in ('QtWidgets', 'QtMultimedia', 'QtSvg'):
        handles.append(ctypes.WinDLL(str(base / 'PySide6' / f'{name}.pyd')))
        result[name] = 'loaded'
    # QtMultimedia can load successfully even when the FFmpeg plugin cannot.
    plugin = base / 'PySide6' / 'plugins' / 'multimedia' / 'ffmpegmediaplugin.dll'
    handles.append(ctypes.WinDLL(str(plugin)))
    result['ffmpegmediaplugin'] = 'loaded'
    handles.append(ctypes.WinDLL(str(base / '_sqlite3.pyd')))
    result['SQLite'] = 'loaded'
    icu = ctypes.WinDLL('icuuc.dll')
    location = ctypes.create_unicode_buffer(32768)
    get_filename = ctypes.windll.kernel32.GetModuleFileNameW
    get_filename.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint]
    get_filename.restype = ctypes.c_uint
    assert get_filename(icu._handle, location, len(location))
    assert Path(location.value).parent == Path(os.environ['SystemRoot']) / 'System32'
    result['icu'] = 'windows-system'
    target = Path('.local/reports/bundle-dll.json')
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, indent=2), encoding='utf-8')
    target.with_suffix('.md').write_text(
        '# Windows 打包依赖验证\n\n三个 Qt 原生扩展、FFmpeg 播放插件和 SQLite 均加载成功，ICU 来自 Windows 系统。\n'
        '这证明原生依赖加载，不替代手工播放验收。\n', encoding='utf-8')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
