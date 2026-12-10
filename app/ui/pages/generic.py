from PySide6.QtWidgets import QWidget,QVBoxLayout,QLabel
from app.ui.components.common import make_panel
class GenericPage(QWidget):
    def __init__(self,title,description):
        super().__init__();l=QVBoxLayout(self);l.setContentsMargins(18,18,18,18);p,pl=make_panel(title);pl.addWidget(QLabel(description));pl.addStretch();l.addWidget(p);l.addStretch()
