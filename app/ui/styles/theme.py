from __future__ import annotations

THEME = {
    'bg': '#F4F6FA',
    'surface': '#FFFFFF',
    'surface_alt': '#F8FAFC',
    'navy': '#172033',
    'primary': '#315EAA',
    'primary_hover': '#274E8F',
    'gold': '#D6A23A',
    'gold_soft': '#FDF3D7',
    'text': '#202A3A',
    'muted': '#718096',
    'border': '#E4E9F0',
    'success': '#2F855A',
    'warning': '#B7791F',
    'danger': '#C53030',
    'danger_soft': '#FFF5F5',
}

QSS = f'''
* {{
    font-family: 'Segoe UI';
    font-size: 13px;
    color: {THEME['text']};
    outline: none;
}}
QMainWindow, QWidget#AppRoot, QWidget#PageRoot {{
    background: {THEME['bg']};
}}
QFrame#Sidebar {{
    background: {THEME['navy']};
    border: none;
}}
QLabel#BrandTitle {{
    color: white;
    font-size: 22px;
    font-weight: 800;
}}
QLabel#BrandSub {{
    color: #CBD5E1;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 1px;
}}
QPushButton#NavButton {{
    background: transparent;
    color: #D7DEE8;
    border: none;
    border-radius: 10px;
    padding: 12px 14px;
    text-align: left;
    font-weight: 600;
}}
QPushButton#NavButton:hover {{
    background: #24324A;
    color: white;
}}
QPushButton#NavButton[active="true"] {{
    background: #2B3D5A;
    color: white;
    border-left: 4px solid {THEME['gold']};
    padding-left: 10px;
}}
QFrame#Card, QFrame#Panel, QFrame#LoginCard {{
    background: {THEME['surface']};
    border: 1px solid {THEME['border']};
    border-radius: 14px;
}}
QLabel#PageTitle {{
    font-size: 28px;
    font-weight: 800;
    color: {THEME['navy']};
}}
QLabel#PageSub {{
    color: {THEME['muted']};
    font-size: 13px;
}}
QLabel#SectionTitle {{
    font-size: 15px;
    font-weight: 700;
    color: {THEME['navy']};
}}
QLabel#MetricValue {{
    font-size: 28px;
    font-weight: 800;
    color: {THEME['primary']};
}}
QLabel#MetricName {{
    color: {THEME['muted']};
    font-weight: 600;
}}
QLabel#Hint {{
    color: {THEME['muted']};
    font-size: 12px;
}}
QPushButton {{
    background: white;
    color: {THEME['text']};
    border: 1px solid {THEME['border']};
    border-radius: 10px;
    padding: 10px 16px;
    font-weight: 600;
}}
QPushButton:hover {{
    background: #F8FAFC;
    border-color: #C9D6E8;
}}
QPushButton:pressed {{ background: #EDF2F7; }}
QPushButton:disabled {{
    background: #EDF2F7;
    color: #A0AEC0;
    border: 1px solid #E2E8F0;
}}
QPushButton[variant="primary"] {{
    background: {THEME['primary']};
    color: white;
    border: none;
    font-weight: 700;
}}
QPushButton[variant="primary"]:hover {{ background: {THEME['primary_hover']}; }}
QPushButton[variant="danger"] {{
    background: #FFF5F5;
    color: {THEME['danger']};
    border: 1px solid #FED7D7;
    font-weight: 700;
}}
QPushButton[variant="danger"]:hover {{ background: #FEE2E2; }}
QPushButton[variant="gold"] {{
    background: {THEME['gold']};
    color: #1A202C;
    border: none;
    font-weight: 700;
}}
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit, QDateTimeEdit, QTextEdit, QPlainTextEdit {{
    background: white;
    border: 1px solid #D7DFEA;
    border-radius: 9px;
    padding: 9px 10px;
    selection-background-color: #DCEBFF;
}}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QDateEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {{
    border: 1px solid {THEME['primary']};
    background: #FCFEFF;
}}
QLineEdit[invalid="true"] {{ border: 1px solid {THEME['danger']}; background: #FFF9F9; }}
QTableWidget, QTableView {{
    background: white;
    border: 1px solid {THEME['border']};
    border-radius: 10px;
    gridline-color: #EEF2F7;
    selection-background-color: #EAF2FF;
    selection-color: {THEME['text']};
    alternate-background-color: #FBFCFE;
}}
QHeaderView::section {{
    background: #F8FAFC;
    color: {THEME['muted']};
    border: none;
    border-bottom: 1px solid {THEME['border']};
    padding: 10px 8px;
    font-weight: 700;
}}
QTabWidget::pane {{ border: none; }}
QTabBar::tab {{
    background: transparent;
    padding: 10px 14px;
    margin-right: 4px;
    color: {THEME['muted']};
    font-weight: 600;
}}
QTabBar::tab:selected {{
    color: {THEME['primary']};
    border-bottom: 3px solid {THEME['gold']};
}}
QScrollArea {{ border: none; background: transparent; }}
QStatusBar {{
    background: white;
    border-top: 1px solid {THEME['border']};
    color: {THEME['muted']};
}}
QMenu {{
    background: white;
    border: 1px solid {THEME['border']};
    padding: 6px;
}}
QMenu::item {{ padding: 8px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: #EEF4FF; }}
QDialog, QMessageBox {{ background: {THEME['bg']}; }}
QLabel#LoginTitle {{ font-size: 30px; font-weight: 800; color: {THEME['navy']}; }}
QLabel#LoginSub {{ color: {THEME['muted']}; font-size: 13px; }}
QFrame#StatusPill {{
    background: #EEF6FF;
    border: 1px solid #D6E7FF;
    border-radius: 10px;
    padding: 4px 8px;
}}
'''
