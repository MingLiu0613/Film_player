import os
import sys

os.environ['QT_MEDIA_BACKEND'] = 'ffmpeg'
from PySide6.QtWidgets import QApplication
from .ui import Window


def main():
    app = QApplication(sys.argv)
    app.setApplicationName('BasketballFilm')
    app.setOrganizationName('BasketballFilm')
    window = Window()
    window.show()
    return app.exec()


if __name__ == '__main__':
    sys.exit(main())
