from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QHBoxLayout

def text_label(text, name=None):
    x=QLabel(text)
    if name: x.setObjectName(name)
    return x

def make_panel(title, subtitle=None):
    frame=QFrame(); frame.setObjectName("Panel")
    layout=QVBoxLayout(frame); layout.setContentsMargins(12,10,12,10); layout.setSpacing(8)
    row=QHBoxLayout(); row.addWidget(text_label(title,"SectionTitle")); row.addStretch()
    if subtitle: row.addWidget(text_label(subtitle,"Muted"))
    layout.addLayout(row)
    return frame, layout
