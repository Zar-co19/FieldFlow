APP_STYLE = r"""
QWidget { background: #061426; color: #DCEAF7; font-family: 'Segoe UI'; font-size: 12px; }
QMainWindow { background: #061426; }
QFrame#Sidebar { background: #07182B; border-right: 1px solid #173754; }
QFrame#Topbar { background: #07182B; border-bottom: 1px solid #173754; }
QFrame#Panel { background: #081D33; border: 1px solid #12476A; border-radius: 7px; }
QFrame#Tile { background: qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #0A2945,stop:1 #07182B); border: 1px solid #0879A8; border-radius: 7px; }
QLabel#Brand { font-size: 19px; font-weight: 800; color: #F4FAFF; }
QLabel#Accent { color: #00C8FF; }
QLabel#HeroTitle { font-size: 36px; font-weight: 800; color: #F6FAFF; }
QLabel#SectionTitle { font-size: 13px; font-weight: 700; color: #EAF6FF; }
QLabel#Muted { color: #8CA9C4; }
QLabel#Metric { font-size: 27px; font-weight: 700; color: #F4FAFF; }
QPushButton { background: #0B2A45; color: #D9EDFF; border: 1px solid #174D70; border-radius: 5px; padding: 7px 10px; }
QPushButton:hover { border-color: #00C8FF; background: #103756; }
QPushButton#Primary { background: #00AEEB; color: #001626; font-weight: 700; border: 0; }
QPushButton#Nav { text-align: left; padding: 10px 11px; border: 0; background: transparent; color: #AFC5DA; }
QPushButton#Nav:checked { color: #FFFFFF; background: #103B60; border-left: 3px solid #00C8FF; }
QLineEdit, QComboBox, QSpinBox { background: #061629; border: 1px solid #17415F; border-radius: 5px; padding: 6px; color: #EAF6FF; }
QTableWidget { background: #07182B; alternate-background-color: #0A2037; gridline-color: #14334D; border: 1px solid #14334D; selection-background-color: #10486B; }
QHeaderView::section { background: #0A223A; color: #8FB0CA; padding: 7px; border: 0; }
QTextEdit { background: #04101F; border: 1px solid #14334D; color: #A7D8F7; border-radius: 5px; }
QTabWidget::pane { border: 1px solid #14334D; }
QTabBar::tab { background: #0A2037; padding: 8px 14px; border: 1px solid #14334D; }
QTabBar::tab:selected { color: #00C8FF; border-bottom: 2px solid #00C8FF; }
"""
