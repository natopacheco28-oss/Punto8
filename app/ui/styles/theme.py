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
    background: #EEF2F7;
}}
QFrame#Sidebar {{
    background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #16243A, stop:1 #0F1A2D);
    border: none;
    border-right: 1px solid #22314A;
}}
QLabel#BrandTitle {{
    color: #FFFFFF;
    font-size: 24px;
    font-weight: 800;
    letter-spacing: 1px;
}}
QLabel#BrandSub {{
    color: #AFC0D8;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 2px;
}}
QPushButton#NavButton {{
    background: transparent;
    color: #DCE6F5;
    border: none;
    border-radius: 12px;
    padding: 13px 14px;
    text-align: left;
    font-weight: 700;
    font-size: 14px;
}}
QPushButton#NavButton:hover {{
    background: #22324A;
    color: #FFFFFF;
}}
QPushButton#NavButton[active="true"] {{
    background: #2A4062;
    color: #FFFFFF;
    border-left: 4px solid {THEME['gold']};
    padding-left: 10px;
}}
QFrame#Card, QFrame#Panel, QFrame#LoginCard {{
    background: {THEME['surface']};
    border: 1px solid #DCE5F0;
    border-radius: 16px;
}}
QLabel#PageTitle {{
    font-size: 30px;
    font-weight: 800;
    color: #152238;
}}
QLabel#PageSub {{
    color: #5F7087;
    font-size: 13px;
    font-weight: 500;
}}
QLabel#SectionTitle {{
    font-size: 16px;
    font-weight: 800;
    color: #1A2A40;
}}
QLabel#MetricValue {{
    font-size: 30px;
    font-weight: 800;
    color: #2F5EA8;
}}
QLabel#MetricName {{
    color: #5F7087;
    font-weight: 700;
    font-size: 12px;
}}
QLabel#Hint {{
    color: #64748B;
    font-size: 12px;
}}
QPushButton {{
    background: #FFFFFF;
    color: {THEME['text']};
    border: 1px solid #CBD7E6;
    border-radius: 10px;
    padding: 10px 16px;
    font-weight: 700;
    min-height: 20px;
}}
QPushButton:hover {{
    background: #F4F8FD;
    border-color: #9EB7D8;
}}
QPushButton:pressed {{ background: #EAF1FA; }}
QPushButton:disabled {{
    background: #EDF2F7;
    color: #A0AEC0;
    border: 1px solid #E2E8F0;
}}
QPushButton[variant="primary"] {{
    background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #3A6BC0, stop:1 #2E5CA8);
    color: white;
    border: 1px solid #2B569A;
    font-weight: 800;
}}
QPushButton[variant="primary"]:hover {{
    background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #4476CC, stop:1 #3566B5);
}}
QPushButton[variant="danger"] {{
    background: #FFF5F5;
    color: #C53030;
    border: 1px solid #F2CACA;
    font-weight: 700;
}}
QPushButton[variant="danger"]:hover {{ background: #FEE2E2; }}
QPushButton[variant="gold"] {{
    background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #E0B14D, stop:1 #D09A2F);
    color: #1A202C;
    border: 1px solid #C89222;
    font-weight: 800;
}}
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit, QDateTimeEdit, QTextEdit, QPlainTextEdit {{
    background: #FFFFFF;
    border: 1px solid #C9D7E8;
    border-radius: 10px;
    padding: 9px 12px;
    selection-background-color: #DCEBFF;
    min-height: 20px;
}}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QDateEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {{
    border: 2px solid #4A7BD1;
    background: #FCFEFF;
}}
QComboBox::drop-down {{ border: none; width: 28px; }}
QTableWidget, QTableView {{
    background: #FFFFFF;
    border: 1px solid #D7E2EF;
    border-radius: 12px;
    gridline-color: #EAF0F6;
    selection-background-color: #E7F1FF;
    selection-color: {THEME['text']};
    alternate-background-color: #F8FBFF;
}}
QHeaderView::section {{
    background: #F3F7FB;
    color: #52657D;
    border: none;
    border-bottom: 1px solid #D8E3EF;
    padding: 10px 8px;
    font-weight: 800;
}}
QTableWidget::item {{ padding: 6px; }}
QTabWidget::pane {{
    border: 1px solid #DCE5F0;
    border-radius: 14px;
    background: white;
    top: -1px;
}}
QTabBar::tab {{
    background: #EAF0F7;
    padding: 10px 18px;
    margin-right: 6px;
    color: #5E7088;
    font-weight: 700;
    border-top-left-radius: 10px;
    border-top-right-radius: 10px;
    border: 1px solid #D7E2EE;
    border-bottom: none;
}}
QTabBar::tab:selected {{
    color: #1F4F99;
    background: #FFFFFF;
    border-bottom: 2px solid #FFFFFF;
}}
QTabBar::tab:hover:!selected {{
    background: #F4F8FC;
    color: #2E5CA8;
}}
QScrollArea {{ border: none; background: transparent; }}
QStatusBar {{
    background: #FFFFFF;
    border-top: 1px solid #DCE5F0;
    color: #5F7087;
    font-weight: 600;
}}
QMenu {{
    background: white;
    border: 1px solid {THEME['border']};
    padding: 6px;
    border-radius: 8px;
}}
QMenu::item {{ padding: 8px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: #EEF4FF; }}
QDialog, QMessageBox {{ background: #EEF2F7; }}
QLabel#LoginTitle {{ font-size: 30px; font-weight: 800; color: {THEME['navy']}; }}
QLabel#LoginSub {{ color: {THEME['muted']}; font-size: 13px; }}
'''
