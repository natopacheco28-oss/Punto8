from __future__ import annotations

# Paleta estilo Restaurant Pro: azul marino profundo + naranja/ámbar vibrante,
# tarjetas blancas luminosas, botones grandes y alto contraste.
THEME = {
    'bg': '#ECF1F8',
    'surface': '#FFFFFF',
    'surface_alt': '#F8FAFC',
    'navy': '#0F1E33',
    'navy2': '#162A47',
    'primary': '#2563EB',
    'primary_dark': '#1D4ED8',
    'primary_hover': '#1E40AF',
    'orange': '#F97316',
    'orange_dark': '#EA580C',
    'amber': '#F59E0B',
    'gold': '#F59E0B',
    'gold_soft': '#FFF7ED',
    'text': '#0F172A',
    'muted': '#64748B',
    'border': '#DCE5F0',
    'success': '#059669',
    'success_dark': '#047857',
    'danger': '#DC2626',
    'danger_soft': '#FEF2F2',
    'teal': '#0D9488',
    'purple': '#7C3AED',
}

# Colores para gráficas (caja / resumen)
CHART_COLORS = {
    'fondo': '#475569',
    'ventas': '#059669',
    'entradas': '#2563EB',
    'retiros': '#DC2626',
    'esperado': '#F97316',
    'grid': '#E2E8F0',
    'label': '#475569',
}

QSS = f'''
* {{
    font-family: 'Segoe UI', 'Inter', sans-serif;
    font-size: 13px;
    color: {THEME['text']};
    outline: none;
}}
QMainWindow, QWidget#AppRoot, QWidget#PageRoot {{
    background: {THEME['bg']};
}}
/* ---------- Barra lateral ---------- */
QFrame#Sidebar {{
    background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #0F1E33, stop:1 #1B3357);
    border: none;
    border-right: 1px solid #24365A;
}}
QLabel#BrandTitle {{
    color: #FFFFFF;
    font-size: 25px;
    font-weight: 900;
    letter-spacing: 2px;
    background: transparent;
}}
QLabel#BrandSub {{
    color: #FDBA74;
    font-size: 10px;
    font-weight: 800;
    letter-spacing: 2.5px;
    background: transparent;
}}
QPushButton#NavButton {{
    background: transparent;
    color: #CBD5E1;
    border: none;
    border-radius: 12px;
    padding: 11px 14px;
    text-align: left;
    font-weight: 700;
    font-size: 14px;
    min-height: 24px;
}}
QPushButton#NavButton:hover {{
    background: #22365C;
    color: #FFFFFF;
}}
QPushButton#NavButton[active="true"], QPushButton#NavButton[active="true"]:hover {{
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #F97316, stop:1 #EA580C);
    color: #FFFFFF;
    font-weight: 800;
    padding-left: 16px;
}}
QLabel#UserChip {{
    background: #1B3052;
    color: #F1F5F9;
    border: 1px solid #2E4A7A;
    border-radius: 12px;
    padding: 10px 12px;
    font-weight: 700;
    font-size: 12px;
}}
/* ---------- Tarjetas y títulos ---------- */
QFrame#Card, QFrame#Panel, QFrame#LoginCard, QFrame#ProductTile {{
    background: {THEME['surface']};
    border: 1px solid #D8E2EE;
    border-radius: 16px;
}}
QFrame#ProductTile:hover {{
    border: 2px solid #FB923C;
    background: #FFFDF9;
}}
QLabel#PageTitle {{
    font-size: 25px;
    font-weight: 900;
    color: #0F1E33;
    background: transparent;
    border: none;
}}
QLabel#PageSub {{
    color: #64748B;
    font-size: 13px;
    font-weight: 600;
    background: transparent;
    border: none;
}}
QLabel#SectionTitle {{
    font-size: 16px;
    font-weight: 900;
    color: #0F1E33;
    background: transparent;
    border: none;
}}
QLabel#MetricValue {{
    font-size: 26px;
    font-weight: 900;
    color: #1D4ED8;
    background: transparent;
    border: none;
}}
QLabel#MetricName {{
    color: #64748B;
    font-weight: 800;
    font-size: 11px;
    letter-spacing: 0.8px;
    background: transparent;
    border: none;
}}
QLabel#Hint {{
    color: #64748B;
    font-size: 12px;
    background: transparent;
    border: none;
}}
QLabel#Badge {{
    background: #FFF7ED;
    color: #9A3412;
    border: 1px solid #FED7AA;
    border-radius: 10px;
    padding: 6px 12px;
    font-weight: 800;
    font-size: 12px;
}}
QFrame#TotalBanner {{
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #F97316, stop:1 #EA580C);
    border: none;
    border-radius: 14px;
}}
QLabel#TotalBannerText {{
    color: #FFFFFF;
    font-size: 24px;
    font-weight: 900;
    background: transparent;
    border: none;
}}
QLabel#TotalBannerSub {{
    color: #FFEDD5;
    font-size: 10px;
    font-weight: 800;
    letter-spacing: 1.8px;
    background: transparent;
    border: none;
}}
/* ---------- Chips de categoría POS ---------- */
QPushButton#CatChip {{
    background: #FFFFFF;
    color: #334155;
    border: 1.5px solid #CBD5E1;
    border-radius: 16px;
    padding: 7px 15px;
    font-weight: 800;
    font-size: 12px;
    min-height: 18px;
}}
QPushButton#CatChip:hover {{
    background: #FFF7ED;
    border-color: #F97316;
    color: #C2410C;
}}
QPushButton#CatChip[active="true"], QPushButton#CatChip[active="true"]:hover {{
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #F97316, stop:1 #EA580C);
    color: #FFFFFF;
    border: 1.5px solid #EA580C;
}}
/* ---------- Botones (grandes, vibrantes, bien proporcionados) ---------- */
QPushButton {{
    background: #FFFFFF;
    color: {THEME['text']};
    border: 1.5px solid #CBD5E1;
    border-radius: 11px;
    padding: 8px 16px;
    font-weight: 800;
    font-size: 13px;
    min-height: 24px;
}}
QPushButton:hover {{
    background: #F8FAFC;
    border-color: #94A3B8;
}}
QPushButton:pressed {{ background: #E2E8F0; }}
QPushButton:disabled {{
    background: #F1F5F9;
    color: #94A3B8;
    border: 1.5px solid #E2E8F0;
}}
QPushButton[size="sm"] {{
    font-size: 12px;
    padding: 6px 12px;
    min-height: 18px;
    border-radius: 9px;
}}
QPushButton[size="lg"] {{
    font-size: 15px;
    padding: 11px 22px;
    min-height: 28px;
    border-radius: 12px;
}}
QPushButton[variant="primary"] {{
    background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #3B82F6, stop:1 #2563EB);
    color: #FFFFFF;
    border: 1.5px solid #1D4ED8;
    font-weight: 800;
}}
QPushButton[variant="primary"]:hover {{
    background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #2563EB, stop:1 #1D4ED8);
    border-color: #1E40AF;
}}
QPushButton[variant="orange"] {{
    background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #FB923C, stop:1 #F97316);
    color: #FFFFFF;
    border: 1.5px solid #EA580C;
    font-weight: 900;
}}
QPushButton[variant="orange"]:hover {{
    background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #F97316, stop:1 #EA580C);
}}
QPushButton[variant="success"] {{
    background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #10B981, stop:1 #059669);
    color: #FFFFFF;
    border: 1.5px solid #047857;
    font-weight: 900;
}}
QPushButton[variant="success"]:hover {{
    background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #059669, stop:1 #047857);
}}
QPushButton[variant="gold"] {{
    background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #FBBF24, stop:1 #F59E0B);
    color: #451A03;
    border: 1.5px solid #D97706;
    font-weight: 900;
}}
QPushButton[variant="gold"]:hover {{
    background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #F59E0B, stop:1 #D97706);
    color: #FFFFFF;
}}
QPushButton[variant="danger"] {{
    background: #FEF2F2;
    color: #B91C1C;
    border: 1.5px solid #FECACA;
    font-weight: 800;
}}
QPushButton[variant="danger"]:hover {{ background: #FEE2E2; border-color: #FCA5A5; }}
QPushButton[variant="dark"] {{
    background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #1E293B, stop:1 #0F172A);
    color: #FFFFFF;
    border: 1.5px solid #0F172A;
    font-weight: 800;
}}
QPushButton[variant="dark"]:hover {{ background: #334155; }}
QPushButton[variant="secondary"] {{
    background: #F1F5F9;
    color: #334155;
    border: 1.5px solid #CBD5E1;
    font-weight: 800;
}}
QPushButton[variant="secondary"]:hover {{ background: #E2E8F0; }}
/* ---------- Campos ---------- */
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit, QDateTimeEdit, QTextEdit, QPlainTextEdit {{
    background: #FFFFFF;
    border: 1.5px solid #CBD5E1;
    border-radius: 10px;
    padding: 7px 12px;
    selection-background-color: #DBEAFE;
    min-height: 24px;
    font-size: 13px;
}}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QDateEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {{
    border: 2px solid #F97316;
    background: #FFFDF7;
}}
QComboBox {{
    padding: 7px 12px;
}}
QComboBox QAbstractItemView {{
    background: #FFFFFF;
    border: 1.5px solid #CBD5E1;
    border-radius: 8px;
    selection-background-color: #FFEDD5;
    selection-color: #431407;
    padding: 4px;
}}
QListWidget {{
    background: #FFFFFF;
    border: 1.5px solid #CBD5E1;
    border-radius: 10px;
    padding: 4px;
}}
QListWidget::item {{
    padding: 8px 10px;
    border-radius: 6px;
}}
QListWidget::item:selected {{
    background: #FFEDD5;
    color: #9A3412;
    font-weight: 800;
}}
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{
    width: 22px;
    border: none;
    background: transparent;
}}
QCheckBox {{ spacing: 8px; font-weight: 700; color: #1E293B; }}
QCheckBox::indicator {{ width: 20px; height: 20px; border-radius: 6px; border: 1.5px solid #94A3B8; background: white; }}
QCheckBox::indicator:checked {{ background: #F97316; border: 1.5px solid #EA580C; }}
/* ---------- Tablas ---------- */
QTableWidget, QTableView {{
    background: #FFFFFF;
    border: 1px solid #D7E2EF;
    border-radius: 12px;
    gridline-color: #EDF2F7;
    selection-background-color: #FFEDD5;
    selection-color: #431407;
    alternate-background-color: #F8FAFC;
}}
QHeaderView::section {{
    background: #0F1E33;
    color: #FFFFFF;
    border: none;
    padding: 10px 8px;
    font-weight: 800;
    font-size: 11px;
    letter-spacing: 0.8px;
}}
QTableWidget::item {{ padding: 6px 8px; }}
QTableWidget::item:selected {{ background: #FFEDD5; color: #431407; }}
/* ---------- Pestañas ---------- */
QTabWidget::pane {{
    border: 1px solid #D8E2EE;
    border-radius: 14px;
    background: #FFFFFF;
    top: -1px;
}}
QTabBar::tab {{
    background: #E2E8F0;
    padding: 11px 22px;
    margin-right: 6px;
    color: #475569;
    font-weight: 800;
    font-size: 13px;
    border-top-left-radius: 12px;
    border-top-right-radius: 12px;
    border: 1px solid #CBD5E1;
    border-bottom: none;
    min-height: 20px;
}}
QTabBar::tab:selected, QTabBar::tab:selected:hover {{
    color: #FFFFFF;
    background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #F97316, stop:1 #EA580C);
    border: 1px solid #EA580C;
}}
QTabBar::tab:hover:!selected {{
    background: #F1F5F9;
    color: #0F1E33;
}}
/* ---------- Scrollbars ---------- */
QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{
    background: #F1F5F9;
    width: 11px;
    border-radius: 5px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: #CBD5E1;
    border-radius: 5px;
    min-height: 30px;
}}
QScrollBar::handle:vertical:hover {{ background: #F97316; }}
QScrollBar:horizontal {{
    background: #F1F5F9;
    height: 11px;
    border-radius: 5px;
    margin: 2px;
}}
QScrollBar::handle:horizontal {{
    background: #CBD5E1;
    border-radius: 5px;
    min-width: 30px;
}}
QScrollBar::handle:horizontal:hover {{ background: #F97316; }}
QStatusBar {{
    background: #FFFFFF;
    border-top: 1px solid #DCE5F0;
    color: #64748B;
    font-weight: 700;
}}
QMenu {{
    background: white;
    border: 1px solid {THEME['border']};
    padding: 6px;
    border-radius: 10px;
}}
QMenu::item {{ padding: 9px 20px; border-radius: 8px; }}
QMenu::item:selected {{ background: #FFEDD5; }}
QDialog, QMessageBox {{ background: #ECF1F8; }}
QLabel#LoginTitle {{ font-size: 28px; font-weight: 900; color: {THEME['navy']}; }}
QLabel#LoginSub {{ color: {THEME['muted']}; font-size: 13px; font-weight: 600; }}
'''
