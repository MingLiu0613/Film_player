"""Build on the target OS; keeps all artifacts local. No cross compilation."""
import subprocess
import sys
import os
import datetime
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[1]
    stamp = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime('%Y%m%d-%H%M%S-%f')
    destination = Path('dist') / f'p1-{stamp}'
    environment = os.environ.copy()
    if sys.platform == 'win32':
        # Avoid collecting unrelated DLLs exposed by the agent host's PATH
        # (e.g. Poppler's ICU instead of the Windows ICU shim used by Qt).
        windows = Path(os.environ.get('SystemRoot', 'C:/Windows'))
        environment['PATH'] = os.pathsep.join(map(str, (
            Path(sys.executable).parent, Path(sys.base_prefix),
            windows / 'System32', windows)))
    subprocess.run([sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean',
                    '--windowed', '--onedir', '--name', 'BasketballFilm',
                    '--specpath', 'build', '--distpath', str(destination), '--workpath', str(Path('build/work') / stamp),
                    # Not part of the P0 runtime. The official binding meta-package
                    # installs these, but they are never shipped in this application.
                    '--exclude-module', 'PySide6.QtWebEngineCore',
                    '--exclude-module', 'PySide6.QtWebEngineWidgets',
                    '--exclude-module', 'PySide6.QtPdf',
                    'launcher.py'], cwd=root, env=environment, check=True)
    application = destination / ('BasketballFilm.app' if sys.platform == 'darwin' else 'BasketballFilm/BasketballFilm.exe')
    (root / 'dist/latest-build.txt').write_text(application.as_posix(), encoding='utf-8')
    print('Application:', application.as_posix())


if __name__ == '__main__':
    main()
