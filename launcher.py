"""PyInstaller entry point; source users can run python -m player."""
from player.__main__ import main

if __name__ == '__main__':
    raise SystemExit(main())
