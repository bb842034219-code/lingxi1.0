from __future__ import annotations

import csv
import webbrowser
from pathlib import Path
from urllib.parse import quote_plus

from PIL import Image, ImageQt
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QAction, QFont, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QPlainTextEdit, QListWidget, QListWidgetItem, QSplitter, QTabWidget,
    QTableWidget, QTableWidgetItem, QFileDialog, QMessageBox, QToolButton,
    QMenu, QDialog, QFormLayout, QLineEdit, QComboBox, QDialogButtonBox,
    QGroupBox, QStatusBar, QFrame, QSizePolicy, QApplication
)

from .capture import grab_virtual_desktop, SelectionOverlay
from .config import load_config, save_config, app_data_dir, APP_VERSION
from .exporters import export_text, export_table_csv
from .hotkey import GlobalHotkey
from .ocr_engine import extract_table
from .preprocess import apply_preset, auto_deskew
from .storage import HistoryStore
from .workers import OfflineOCRWorker, OnlineOCRWorker, FormulaWorker, TranslationWorker


APP_QSS = """
QMainWindow, QWidget { background: #F4F7FB; color: #1C2B3A; font-family: "Segoe UI", "Microsoft YaHei UI", sans-serif; font-size: 13px; }
QFrame#Sidebar { background: #FFFFFF; border-right: 1px solid #E6EBF2; }
QLabel#Brand { font-size: 20px; font-weight: 700; color: #14283D; }
QLabel#PageTitle { font-size: 22px; font-weight: 700; color: #15293D; }
QLabel#SubTitle { color: #718096; }
QPushButton { background: #FFFFFF; border: 1px solid #DDE5EF; border-radius: 8px; padding: 8px 13px; color: #24374A; }
QPushButton:hover { background: #F1F7FA; border-color: #9FCFC4; }
QPushButton:pressed { background: #E3F2EE; }
QPushButton#Primary { background: #177F6B; color: white; border: 1px solid #177F6B; font-weight: 600; }
QPushButton#Primary:hover { background: #126D5B; }
QPushButton#Quiet { border: none; background: transparent; text-align: left; padding: 10px 12px; }
QPushButton#Quiet:hover { background: #EEF6F4; }
QListWidget, QPlainTextEdit, QTableWidget { background: #FFFFFF; border: 1px solid #E1E8F0; border-radius: 10px; padding: 6px; selection-background-color: #DDF1EC; }
QListWidget::item { padding: 9px; border-radius: 6px; }
QListWidget::item:selected { background: #E7F4F0; color: #176B5B; }
QTabWidget::pane { background: #FFFFFF; border: 1px solid #E1E8F0; border-radius: 10px; top: -1px; }
QTabBar::tab { background: transparent; padding: 9px 15px; color: #708092; }
QTabBar::tab:selected { color: #177F6B; border-bottom: 2px solid #177F6B; font-weight: 600; }
QGroupBox { background: #FFFFFF; border: 1px solid #E1E8F0; border-radius: 10px; margin-top: 10px; padding: 10px; }
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 4px; color: #617286; }
QLineEdit, QComboBox { background: white; border: 1px solid #DCE4ED; border-radius: 7px; padding: 8px; }
QStatusBar { background: #FFFFFF; border-top: 1px solid #E6EBF2; color: #738296; }
QHeaderView::section { background: #F5F8FA; border: none; border-bottom: 1px solid #DFE7EF; padding: 8px; color: #526579; }
"""


class SettingsDialog(QDialog):
    def __init__(self, config: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("灵犀 OCR 设置")
        self.setMinimumWidth(540)
        self.config = config
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.hotkey = QLineEdit(config.get("hotkey", "Ctrl+Shift+A"))
        self.lang_label = QLabel("简体中文 + 英文（本地默认模型）")
        self.lang_label.setStyleSheet("color:#526579; padding:6px 0;")
        form.addRow("全局截图热键", self.hotkey)
        form.addRow("离线识别模型", self.lang_label)
        layout.addLayout(form)

        online_box = QGroupBox("在线 OCR / 公式识别（OpenAI 兼容视觉接口）")
        online_form = QFormLayout(online_box)
        online = config.get("online_ocr", {})
        self.ocr_endpoint = QLineEdit(online.get("endpoint", ""))
        self.ocr_endpoint.setPlaceholderText("https://api.openai.com/v1")
        self.ocr_model = QLineEdit(online.get("model", ""))
        self.ocr_model.setPlaceholderText("填写支持图片输入的模型名称")
        self.ocr_key = QLineEdit(online.get("api_key", ""))
        self.ocr_key.setEchoMode(QLineEdit.EchoMode.Password)
        online_form.addRow("接口地址", self.ocr_endpoint)
        online_form.addRow("模型名称", self.ocr_model)
        online_form.addRow("API Key", self.ocr_key)
        layout.addWidget(online_box)

        translate_box = QGroupBox("翻译服务（LibreTranslate 兼容接口）")
        translate_form = QFormLayout(translate_box)
        trans = config.get("translation", {})
        self.trans_endpoint = QLineEdit(trans.get("endpoint", ""))
        self.trans_key = QLineEdit(trans.get("api_key", ""))
        self.trans_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.trans_source = QLineEdit(trans.get("source", "auto"))
        self.trans_target = QLineEdit(trans.get("target", "zh"))
        translate_form.addRow("服务地址", self.trans_endpoint)
        translate_form.addRow("API Key（可选）", self.trans_key)
        translate_form.addRow("源语言代码", self.trans_source)
        translate_form.addRow("目标语言代码", self.trans_target)
        layout.addWidget(translate_box)

        note = QLabel("隐私提示：离线 OCR 在本机运行。仅点击“在线识别 / 翻译 / 在线公式”时，相关内容才会发送到你配置的服务。API Key 保存在本机用户配置目录。")
        note.setWordWrap(True)
        note.setStyleSheet("color:#718096; padding:4px;")
        layout.addWidget(note)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def updated_config(self) -> dict:
        cfg = dict(self.config)
        cfg["hotkey"] = self.hotkey.text().strip() or "Ctrl+Shift+A"
        cfg["online_ocr"] = {
            "enabled": bool(self.ocr_endpoint.text().strip() and self.ocr_model.text().strip()),
            "endpoint": self.ocr_endpoint.text().strip(),
            "api_key": self.ocr_key.text().strip(),
            "model": self.ocr_model.text().strip(),
        }
        cfg["translation"] = {
            "enabled": bool(self.trans_endpoint.text().strip()),
            "endpoint": self.trans_endpoint.text().strip(),
            "api_key": self.trans_key.text().strip(),
            "source": self.trans_source.text().strip() or "auto",
            "target": self.trans_target.text().strip() or "zh",
        }
        return cfg


class MainWindow(QMainWindow):
    def __init__(self, app: QApplication):
        super().__init__()
        self.app = app
        self.config = load_config()
        self.history = HistoryStore()
        self.current_image: Image.Image | None = None
        self.source_image: Image.Image | None = None
        self.current_lines = []
        self.current_table: list[list[str]] = []
        self.current_engine = "离线 OCR"
        self.overlay: SelectionOverlay | None = None
        self.worker = None
        self.hotkey = GlobalHotkey(app, self.config.get("hotkey", "Ctrl+Shift+A"))
        self.hotkey.activated.connect(self.start_capture)
        self.hotkey_ok, self.hotkey_message = self.hotkey.register()
        self._build_ui()
        self._load_history()
        self.statusBar().showMessage(self.hotkey_message)

    def _build_ui(self):
        self.setWindowTitle("灵犀 OCR · 截图识别工作台")
        self.setMinimumSize(1120, 720)
        self.resize(1380, 860)
        self.setStyleSheet(APP_QSS)

        root = QWidget()
        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(220)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(16, 22, 14, 14)
        side.setSpacing(10)
        brand = QLabel("灵犀 OCR")
        brand.setObjectName("Brand")
        side.addWidget(brand)
        subtitle = QLabel("SCREEN · TEXT · WORKFLOW")
        subtitle.setStyleSheet("font-size:9px; color:#8A9AAC; letter-spacing:1px;")
        side.addWidget(subtitle)
        side.addSpacing(18)

        self.capture_btn = QPushButton("▣   区域截图")
        self.capture_btn.setObjectName("Primary")
        self.capture_btn.clicked.connect(self.start_capture)
        side.addWidget(self.capture_btn)
        self.open_btn = QPushButton("＋   打开图片")
        self.open_btn.setObjectName("Quiet")
        self.open_btn.clicked.connect(self.open_image)
        side.addWidget(self.open_btn)
        self.paste_btn = QPushButton("▧   粘贴剪贴板图片")
        self.paste_btn.setObjectName("Quiet")
        self.paste_btn.clicked.connect(self.paste_image)
        side.addWidget(self.paste_btn)
        side.addSpacing(12)
        side.addWidget(QLabel("识别历史"))
        self.history_list = QListWidget()
        self.history_list.itemDoubleClicked.connect(self.open_history_item)
        side.addWidget(self.history_list, 1)
        self.settings_btn = QPushButton("⚙   设置与在线服务")
        self.settings_btn.setObjectName("Quiet")
        self.settings_btn.clicked.connect(self.open_settings)
        side.addWidget(self.settings_btn)
        version = QLabel(f"Lingxi OCR  v{APP_VERSION}")
        version.setStyleSheet("color:#9AA8B7; font-size:10px;")
        side.addWidget(version)
        root_layout.addWidget(sidebar)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(24, 20, 24, 16)
        content_layout.setSpacing(14)

        header = QHBoxLayout()
        titles = QVBoxLayout()
        page_title = QLabel("截图识别工作台")
        page_title.setObjectName("PageTitle")
        sub = QLabel("框选屏幕或导入图片，离线识别优先，结果可编辑、复制和导出。")
        sub.setObjectName("SubTitle")
        titles.addWidget(page_title)
        titles.addWidget(sub)
        header.addLayout(titles)
        header.addStretch(1)
        self.hotkey_badge = QLabel(self.hotkey_message)
        self.hotkey_badge.setStyleSheet("background:#E8F4F1; color:#17715F; border-radius:7px; padding:7px 10px;")
        header.addWidget(self.hotkey_badge)
        content_layout.addLayout(header)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)
        self.offline_btn = QPushButton("▶  离线识别")
        self.offline_btn.setObjectName("Primary")
        self.offline_btn.clicked.connect(self.start_offline_ocr)
        toolbar.addWidget(self.offline_btn)
        online_btn = QPushButton("在线识别")
        online_btn.clicked.connect(self.start_online_ocr)
        toolbar.addWidget(online_btn)
        prep_button = QToolButton()
        prep_button.setText("图片预处理  ▾")
        prep_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        prep_menu = QMenu(prep_button)
        for name in ["原图", "灰度", "黑白增强", "降噪", "锐化", "提高对比度", "顺时针旋转90°", "逆时针旋转90°"]:
            action = QAction(name, self)
            action.triggered.connect(lambda checked=False, value=name: self.preprocess(value))
            prep_menu.addAction(action)
        prep_menu.addSeparator()
        deskew_action = QAction("自动校正倾斜", self)
        deskew_action.triggered.connect(self.deskew_image)
        prep_menu.addAction(deskew_action)
        prep_button.setMenu(prep_menu)
        toolbar.addWidget(prep_button)
        self.copy_btn = QPushButton("复制结果")
        self.copy_btn.clicked.connect(self.copy_result)
        toolbar.addWidget(self.copy_btn)
        self.translate_btn = QPushButton("翻译")
        self.translate_btn.clicked.connect(self.translate_result)
        toolbar.addWidget(self.translate_btn)
        self.export_btn = QPushButton("导出 ▾")
        self.export_btn.clicked.connect(self.export_menu)
        toolbar.addWidget(self.export_btn)
        self.search_btn = QPushButton("搜索选中文本")
        self.search_btn.clicked.connect(self.search_selected)
        toolbar.addWidget(self.search_btn)
        toolbar.addStretch(1)
        content_layout.addLayout(toolbar)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 8, 0)
        left_layout.addWidget(QLabel("图片预览"))
        self.image_view = QLabel("截图或打开一张图片\n\n支持 PNG / JPG / BMP / WEBP")
        self.image_view.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_view.setMinimumSize(360, 340)
        self.image_view.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        self.image_view.setStyleSheet("background:#EAF0F5; border:1px dashed #C7D3DF; border-radius:12px; color:#8A9AAC;")
        left_layout.addWidget(self.image_view, 1)
        self.image_meta = QLabel("尚未载入图片")
        self.image_meta.setStyleSheet("color:#8190A1; padding:4px;")
        left_layout.addWidget(self.image_meta)

        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(8, 0, 0, 0)
        self.tabs = QTabWidget()
        result_page = QWidget()
        result_layout = QVBoxLayout(result_page)
        result_layout.setContentsMargins(12, 12, 12, 12)
        result_head = QHBoxLayout()
        result_head.addWidget(QLabel("识别文本"))
        result_head.addStretch(1)
        self.engine_label = QLabel("等待识别")
        self.engine_label.setStyleSheet("color:#8796A6;")
        result_head.addWidget(self.engine_label)
        result_layout.addLayout(result_head)
        self.result_edit = QPlainTextEdit()
        self.result_edit.setPlaceholderText("识别结果会显示在这里。你可以直接修改文字，再复制或导出。")
        self.result_edit.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        result_layout.addWidget(self.result_edit, 1)
        self.tabs.addTab(result_page, "识别结果")

        table_page = QWidget()
        table_layout = QVBoxLayout(table_page)
        table_layout.setContentsMargins(12, 12, 12, 12)
        table_info = QLabel("根据 OCR 文字框位置估算行列结构。复杂合并单元格建议使用专用表格模型或在线视觉接口。")
        table_info.setWordWrap(True)
        table_info.setStyleSheet("color:#8493A3;")
        table_layout.addWidget(table_info)
        self.table_widget = QTableWidget(0, 0)
        self.table_widget.setAlternatingRowColors(True)
        table_layout.addWidget(self.table_widget, 1)
        table_tools = QHBoxLayout()
        table_tools.addStretch(1)
        table_export = QPushButton("导出 CSV")
        table_export.clicked.connect(self.export_table)
        table_tools.addWidget(table_export)
        table_layout.addLayout(table_tools)
        self.tabs.addTab(table_page, "表格提取")

        formula_page = QWidget()
        formula_layout = QVBoxLayout(formula_page)
        formula_layout.setContentsMargins(12, 12, 12, 12)
        formula_note = QLabel("公式识别建议配置支持视觉输入的在线模型；离线文本转换仅做常见符号近似映射，不等同于专业数学 OCR。")
        formula_note.setWordWrap(True)
        formula_note.setStyleSheet("color:#8493A3;")
        formula_layout.addWidget(formula_note)
        self.formula_edit = QPlainTextEdit()
        self.formula_edit.setPlaceholderText("LaTeX 公式结果会显示在这里…")
        formula_layout.addWidget(self.formula_edit, 1)
        formula_tools = QHBoxLayout()
        formula_online = QPushButton("在线识别公式")
        formula_online.clicked.connect(self.start_formula_ocr)
        formula_tools.addWidget(formula_online)
        formula_convert = QPushButton("将识别文本转为 LaTeX（近似）")
        formula_convert.clicked.connect(self.convert_text_to_latex)
        formula_tools.addWidget(formula_convert)
        formula_copy = QPushButton("复制 LaTeX")
        formula_copy.clicked.connect(lambda: self.copy_text(self.formula_edit.toPlainText()))
        formula_tools.addWidget(formula_copy)
        formula_tools.addStretch(1)
        formula_layout.addLayout(formula_tools)
        self.tabs.addTab(formula_page, "公式工具")

        right_layout.addWidget(self.tabs, 1)
        splitter.addWidget(left_panel)
        splitter.addWidget(right_panel)
        splitter.setSizes([440, 760])
        content_layout.addWidget(splitter, 1)

        root_layout.addWidget(content, 1)
        self.setCentralWidget(root)
        self.setStatusBar(QStatusBar())

        QShortcut(QKeySequence("Ctrl+O"), self, activated=self.open_image)
        QShortcut(QKeySequence("Ctrl+V"), self, activated=self.paste_image)
        QShortcut(QKeySequence("Ctrl+Shift+C"), self, activated=self.copy_result)
        QShortcut(QKeySequence("F5"), self, activated=self.start_offline_ocr)

    def _set_image(self, image: Image.Image, label: str = "当前图片", reset_source: bool = True):
        self.current_image = image.convert("RGB")
        if reset_source or self.source_image is None:
            self.source_image = self.current_image.copy()
        self.current_lines = []
        self.current_table = []
        pixmap = QPixmap.fromImage(ImageQt.toqimage(self.current_image))
        self.image_view.setPixmap(pixmap.scaled(self.image_view.size(), Qt.AspectRatioMode.KeepAspectRatio,
                                                Qt.TransformationMode.SmoothTransformation))
        self.image_meta.setText(f"{label}  ·  {self.current_image.width} × {self.current_image.height} px")
        self.statusBar().showMessage("图片已载入。按 F5 或点击“离线识别”。", 5000)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.current_image is not None:
            pixmap = QPixmap.fromImage(ImageQt.toqimage(self.current_image))
            self.image_view.setPixmap(pixmap.scaled(self.image_view.size(), Qt.AspectRatioMode.KeepAspectRatio,
                                                    Qt.TransformationMode.SmoothTransformation))

    def start_capture(self):
        try:
            image, geometry = grab_virtual_desktop()
            self.overlay = SelectionOverlay(image, geometry)
            self.overlay.captured.connect(lambda img: self._on_capture(img))
            self.overlay.cancelled.connect(lambda: self.statusBar().showMessage("已取消截图", 2500))
        except Exception as exc:
            QMessageBox.warning(self, "截图失败", str(exc))

    def _on_capture(self, image: Image.Image):
        self._set_image(image, "屏幕截图")
        self.start_offline_ocr()

    def open_image(self):
        path, _ = QFileDialog.getOpenFileName(self, "打开图片", str(Path.home()),
                                              "图片文件 (*.png *.jpg *.jpeg *.bmp *.webp *.tif *.tiff)")
        if not path:
            return
        try:
            self._set_image(Image.open(path), Path(path).name)
        except Exception as exc:
            QMessageBox.warning(self, "打开失败", str(exc))

    def paste_image(self):
        clipboard = QApplication.clipboard()
        pixmap = clipboard.pixmap()
        if pixmap.isNull():
            QMessageBox.information(self, "剪贴板", "剪贴板中没有图片。请先复制一张图片。")
            return
        image = ImageQt.fromqimage(pixmap.toImage()).convert("RGB")
        self._set_image(image, "剪贴板图片")

    def preprocess(self, preset: str):
        if self.current_image is None:
            QMessageBox.information(self, "提示", "请先截图或打开图片。")
            return
        try:
            base = self.source_image or self.current_image
            self._set_image(apply_preset(base, preset), f"预处理：{preset}", reset_source=False)
        except Exception as exc:
            QMessageBox.warning(self, "预处理失败", str(exc))

    def deskew_image(self):
        if self.current_image is None:
            QMessageBox.information(self, "提示", "请先截图或打开图片。")
            return
        base = self.source_image or self.current_image
        self._set_image(auto_deskew(base), "自动校正倾斜", reset_source=False)

    def _busy(self, busy: bool, message: str):
        self.offline_btn.setEnabled(not busy)
        self.capture_btn.setEnabled(not busy)
        self.open_btn.setEnabled(not busy)
        self.statusBar().showMessage(message)

    def start_offline_ocr(self):
        if self.current_image is None:
            QMessageBox.information(self, "提示", "请先截图或打开图片。")
            return
        if self.worker is not None and self.worker.isRunning():
            return
        self._busy(True, "正在执行本机离线识别…首次加载模型可能稍慢。")
        self.worker = OfflineOCRWorker(self.current_image)
        self.worker.completed.connect(self._offline_done)
        self.worker.failed.connect(self._worker_failed)
        self.worker.finished.connect(lambda: self._busy(False, "识别任务完成。"))
        self.worker.start()

    def _offline_done(self, lines, text: str):
        self.current_lines = lines
        self.current_engine = "离线 OCR"
        self.result_edit.setPlainText(text)
        self.engine_label.setText(f"离线 OCR · {len(lines)} 个文本块")
        self._refresh_table()
        self._save_history(text, "离线 OCR")

    def start_online_ocr(self):
        if self.current_image is None:
            QMessageBox.information(self, "提示", "请先截图或打开图片。")
            return
        if self.worker is not None and self.worker.isRunning():
            return
        self._busy(True, "正在调用你配置的在线视觉 OCR 服务…")
        self.worker = OnlineOCRWorker(self.current_image, self.config)
        self.worker.completed.connect(self._online_done)
        self.worker.failed.connect(self._worker_failed)
        self.worker.finished.connect(lambda: self._busy(False, "在线识别任务完成。"))
        self.worker.start()

    def _online_done(self, text: str):
        self.current_lines = []
        self.current_engine = "在线视觉 OCR"
        self.result_edit.setPlainText(text)
        self.engine_label.setText("在线视觉 OCR")
        self._refresh_table(fallback_text=text)
        self._save_history(text, "在线视觉 OCR")

    def _worker_failed(self, message: str):
        self._busy(False, "识别任务失败。")
        QMessageBox.warning(self, "任务失败", message)

    def _save_history(self, text: str, engine: str):
        if self.current_image is None or not text.strip():
            return
        try:
            self.history.add(self.current_image, text, engine)
            self._load_history()
        except Exception as exc:
            self.statusBar().showMessage(f"历史记录保存失败：{exc}", 5000)

    def _load_history(self):
        self.history_list.clear()
        for key, created, image_path, text, engine in self.history.recent(80):
            preview = text.replace("\n", " ").strip()[:34] or "（无文字）"
            item = QListWidgetItem(f"{preview}\n{created} · {engine}")
            item.setData(Qt.ItemDataRole.UserRole, key)
            self.history_list.addItem(item)

    def open_history_item(self, item: QListWidgetItem):
        record = self.history.get(item.data(Qt.ItemDataRole.UserRole))
        if not record:
            return
        _, created, image_path, text, engine = record
        try:
            self._set_image(Image.open(image_path), f"历史记录 · {created}")
            self.result_edit.setPlainText(text)
            self.engine_label.setText(engine)
            self.tabs.setCurrentIndex(0)
        except Exception as exc:
            QMessageBox.warning(self, "历史记录打开失败", str(exc))

    def _refresh_table(self, fallback_text: str | None = None):
        if self.current_lines:
            rows = extract_table(self.current_lines)
        else:
            text = fallback_text if fallback_text is not None else self.result_edit.toPlainText()
            rows = [line.split("\t") if "\t" in line else line.split("  ") for line in text.splitlines() if line.strip()]
        self.current_table = rows
        columns = max((len(row) for row in rows), default=0)
        self.table_widget.clear()
        self.table_widget.setRowCount(len(rows))
        self.table_widget.setColumnCount(columns)
        for r, row in enumerate(rows):
            for c, value in enumerate(row):
                self.table_widget.setItem(r, c, QTableWidgetItem(value.strip()))
        self.table_widget.resizeColumnsToContents()

    def copy_text(self, text: str):
        if not text:
            return
        QApplication.clipboard().setText(text)
        self.statusBar().showMessage("已复制到剪贴板", 2500)

    def copy_result(self):
        self.copy_text(self.result_edit.textCursor().selectedText() or self.result_edit.toPlainText())

    def translate_result(self):
        text = self.result_edit.textCursor().selectedText() or self.result_edit.toPlainText()
        if not text.strip():
            QMessageBox.information(self, "翻译", "请先识别文字，或选中需要翻译的内容。")
            return
        if self.worker is not None and self.worker.isRunning():
            return
        self._busy(True, "正在翻译…")
        self.worker = TranslationWorker(text, self.config)
        self.worker.completed.connect(self._translation_done)
        self.worker.failed.connect(self._worker_failed)
        self.worker.finished.connect(lambda: self._busy(False, "翻译完成。"))
        self.worker.start()

    def _translation_done(self, text: str):
        self.result_edit.appendPlainText("\n\n—— 翻译结果 ——\n" + text)
        self.statusBar().showMessage("翻译结果已追加到识别文本末尾。", 4000)

    def start_formula_ocr(self):
        if self.current_image is None:
            QMessageBox.information(self, "公式识别", "请先截图或打开公式图片。")
            return
        if self.worker is not None and self.worker.isRunning():
            return
        self._busy(True, "正在调用在线视觉模型识别公式…")
        self.worker = FormulaWorker(self.current_image, self.config)
        self.worker.completed.connect(self.formula_done)
        self.worker.failed.connect(self._worker_failed)
        self.worker.finished.connect(lambda: self._busy(False, "公式识别完成。"))
        self.worker.start()

    def formula_done(self, formula: str):
        self.formula_edit.setPlainText(formula)
        self.tabs.setCurrentIndex(2)

    def convert_text_to_latex(self):
        text = self.result_edit.toPlainText().strip()
        if not text:
            QMessageBox.information(self, "公式工具", "请先执行文字识别。")
            return
        replacements = {"×": r"\times ", "÷": r"\div ", "≤": r"\le ", "≥": r"\ge ",
                        "≠": r"\ne ", "≈": r"\approx ", "平方": r"^2", "立方": r"^3", "π": r"\pi ", "√": r"\sqrt{}"}
        converted = text
        for source, target in replacements.items():
            converted = converted.replace(source, target)
        self.formula_edit.setPlainText(converted)
        self.tabs.setCurrentIndex(2)

    def export_menu(self):
        menu = QMenu(self)
        text_action = menu.addAction("导出识别文本…")
        table_action = menu.addAction("导出表格 CSV…")
        selected = menu.exec(self.export_btn.mapToGlobal(self.export_btn.rect().bottomLeft()))
        if selected == text_action:
            self.export_text_file()
        elif selected == table_action:
            self.export_table()

    def export_text_file(self):
        text = self.result_edit.toPlainText()
        if not text:
            QMessageBox.information(self, "导出", "当前没有可导出的识别文本。")
            return
        path, _ = QFileDialog.getSaveFileName(self, "导出识别文本", str(Path.home() / "识别结果.txt"), "文本文件 (*.txt)")
        if path:
            try:
                export_text(path, text)
                self.statusBar().showMessage(f"已导出：{path}", 5000)
            except Exception as exc:
                QMessageBox.warning(self, "导出失败", str(exc))

    def export_table(self):
        if not self.current_table:
            self._refresh_table()
        if not self.current_table:
            QMessageBox.information(self, "导出表格", "当前没有可导出的表格内容。")
            return
        path, _ = QFileDialog.getSaveFileName(self, "导出表格", str(Path.home() / "识别表格.csv"), "CSV 文件 (*.csv)")
        if path:
            try:
                export_table_csv(path, self.current_table)
                self.statusBar().showMessage(f"已导出：{path}", 5000)
            except Exception as exc:
                QMessageBox.warning(self, "导出失败", str(exc))

    def search_selected(self):
        text = self.result_edit.textCursor().selectedText().strip() or self.result_edit.toPlainText().strip()
        if not text:
            QMessageBox.information(self, "搜索", "请先选中一段文字，或先完成识别。")
            return
        webbrowser.open("https://www.google.com/search?q=" + quote_plus(text[:500]))

    def open_settings(self):
        dialog = SettingsDialog(self.config, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.config = dialog.updated_config()
            save_config(self.config)
            self.hotkey.unregister()
            self.hotkey = GlobalHotkey(self.app, self.config.get("hotkey", "Ctrl+Shift+A"))
            self.hotkey.activated.connect(self.start_capture)
            self.hotkey_ok, self.hotkey_message = self.hotkey.register()
            self.hotkey_badge.setText(self.hotkey_message)
            self.statusBar().showMessage("设置已保存。" + self.hotkey_message, 5000)

    def closeEvent(self, event):
        self.hotkey.unregister()
        if self.worker is not None and self.worker.isRunning():
            self.worker.quit()
            self.worker.wait(1500)
        super().closeEvent(event)
