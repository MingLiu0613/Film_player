from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QFormLayout, QLineEdit, QLabel, QDialogButtonBox
from .library import LibraryError
from .theme import form_spacing, ComboBox


class GameDialog(QDialog):
    def __init__(self, store, current=None, parent=None, required=False):
        super().__init__(parent)
        self.store, self.game_id, self.revision = store, current, None
        self.setWindowTitle('关联比赛')
        self.setMinimumWidth(400)
        layout = QFormLayout(self)
        form_spacing(layout)
        self.choice = ComboBox()
        self.choice.setSizeAdjustPolicy(ComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.choice.setMinimumContentsLength(12)
        if not required:
            self.choice.addItem('稍后填写', None)
        self.choice.addItem('新建比赛', 'new')
        self.records = {r.game_id: r for r in store.games()}
        for record in self.records.values():
            self.choice.addItem(record.data['name'], record.game_id)
        layout.addRow('比赛', self.choice)
        self.fields = {}
        for key, label in (('name', '比赛名称'), ('date', '比赛日期（选填）'),
                           ('competition', '赛事（选填）'), ('home', '主队（选填）'), ('away', '客队（选填）')):
            field = QLineEdit()
            field.setAccessibleName(label)
            self.fields[key] = field
            layout.addRow(label, field)
        self.feedback = QLabel('')
        self.feedback.setProperty('secondary', True)
        self.feedback.setWordWrap(True)
        self.feedback.setTextFormat(Qt.PlainText)
        layout.addRow(self.feedback)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText('确定')
        buttons.button(QDialogButtonBox.Cancel).setText('取消')
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)
        self.choice.currentIndexChanged.connect(self.changed)
        if current in self.records:
            self.choice.setCurrentIndex(self.choice.findData(current))
        self.changed()

    def changed(self):
        selected = self.choice.currentData()
        record = self.records.get(selected)
        self.revision = record.revision if record else None
        for key, field in self.fields.items():
            field.setEnabled(selected is not None)
            field.setText(record.data.get(key, '') if record else '')

    def save(self):
        selected = self.choice.currentData()
        values = {key: field.text() for key, field in self.fields.items()}
        try:
            if selected == 'new':
                self.game_id = self.store.create(**values)
            elif selected:
                self.store.edit_metadata(selected, self.revision, **values)
                self.game_id = selected
            else:
                self.game_id = None
        except LibraryError as error:
            self.feedback.setText(str(error))
            return
        self.accept()
