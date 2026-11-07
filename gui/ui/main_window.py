from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QStatusBar, QMenuBar,
    QMenu, QAction, QMessageBox, QSplitter,
    QLineEdit, QSpinBox, QGroupBox, QFormLayout,
    QApplication,
    QListWidget, QListWidgetItem, QComboBox, QFileDialog,
    QApplication, QTabWidget
)
from PyQt5.QtCore import Qt, QTimer
from ui.widgets.structure_list_widget import StructureListWidget
from ui.widgets.biome_list_widget import BiomeListWidget
from ui.widgets.progress_widget import ProgressWidget
from ui.utils.config_manager import ConfigManager, get_base_path
from ui.utils.language_manager import lang_manager
from ui.utils.version_config import (WINUI_VERSION_OPTIONS, LOW32_VERSION_OPTIONS,
                                     LOW32_VERSION_DEFAULT, get_cubiomes_version,
                                     get_version_warning, structure_supported,
                                     get_switch_aliases)
from ui.workers.low32_worker import Low32Worker
from ui.workers.high32_worker import High32Worker
import json
import os
import multiprocessing as mp


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.config_manager = ConfigManager()
        self.low32_worker = None
        self.high32_worker = None
        self.using_lcg = False
        self._pause_poll = None  # QTimer: waits until the core reports paused
        self._low32_pause_poll = None  # Same transition watcher for the low32 tab
        self.low32_results = []
        self.high32_results = []
        
        lang_manager.set_language(self.config_manager.get("language", "en_US"))
        
        self.init_ui()
        self.setup_menu()
        self.load_session_data()
        
    def retranslate_ui(self):
        self.setWindowTitle(lang_manager.get("app_name"))
        self.tab_widget.setTabText(0, lang_manager.get("low32_tab"))
        self.tab_widget.setTabText(1, lang_manager.get("high32_tab"))
        
        self.file_menu.setTitle(lang_manager.get("file_menu"))
        self.exit_action.setText(lang_manager.get("exit"))
        self.settings_menu.setTitle(lang_manager.get("settings_menu"))
        self.language_menu.setTitle(lang_manager.get("language_menu"))
        self.help_menu.setTitle(lang_manager.get("help_menu"))
        self.about_action.setText(lang_manager.get("about"))
        
        self.low32_settings_group.setTitle(lang_manager.get("advanced_settings"))
        self.low32_results_group.setTitle(lang_manager.get("results_list"))
        self.high32_settings_group.setTitle(lang_manager.get("advanced_settings"))
        self.high32_results_group.setTitle(lang_manager.get("results_list"))
        
        self.low32_test_mode_btn.setText(lang_manager.get("test_mode"))
        self.low32_full_mode_btn.setText(lang_manager.get("full_mode"))
        self.copy_low32_btn.setText(lang_manager.get("copy_selected"))
        self.export_low32_btn.setText(lang_manager.get("export_results"))
        self.start_low32_btn.setText(lang_manager.get("start_cracking"))
        self.pause_low32_btn.setText(lang_manager.get("pause"))
        self.restart_low32_btn.setText(lang_manager.get("restart"))
        
        self.high32_test_mode_btn.setText(lang_manager.get("test_mode"))
        self.high32_full_mode_btn.setText(lang_manager.get("full_mode"))
        self.copy_high32_btn.setText(lang_manager.get("copy_selected"))
        self.export_high32_btn.setText(lang_manager.get("export_results"))
        self.start_high32_btn.setText(lang_manager.get("start_cracking"))
        self.pause_high32_btn.setText(lang_manager.get("pause"))
        self.restart_high32_btn.setText(lang_manager.get("restart"))
        
        self.low32_status_label.setText(lang_manager.get("ready"))
        self.high32_status_label.setText(lang_manager.get("ready"))
        
        self.structure_list.retranslate_ui()
        self.biome_list.retranslate_ui()
        self.lcg_structure_list.retranslate_ui()
        self.low32_progress.retranslate_ui()
        self.high32_progress.retranslate_ui()
        
        self.update_mc_version_combo()
        
    def init_ui(self):
        self.setWindowTitle(lang_manager.get("app_name"))
        self.setGeometry(100, 100, 1400, 900)
        
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QVBoxLayout(central_widget)
        
        self.tab_widget = QTabWidget()
        self.tab_widget.setTabPosition(QTabWidget.North)
        
        self.low32_widget = self.create_low32_panel()
        self.high32_widget = self.create_high32_panel()
        
        self.tab_widget.addTab(self.low32_widget, lang_manager.get("low32_tab"))
        self.tab_widget.addTab(self.high32_widget, lang_manager.get("high32_tab"))
        
        main_layout.addWidget(self.tab_widget)
        
    def create_low32_panel(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # Version tier selector: filters the structure list and picks the
        # registry variants (1.16-1.17 structures use legacy parameters and
        # yield complete 32-bit seeds directly)
        version_layout = QFormLayout()
        self.low32_version_combo = QComboBox()
        for opt in LOW32_VERSION_OPTIONS:
            text = opt["text_zh"] if lang_manager.language == "zh_CN" else opt["text_en"]
            self.low32_version_combo.addItem(text, opt["data"])
        idx = self.low32_version_combo.findData(LOW32_VERSION_DEFAULT)
        if idx >= 0:
            self.low32_version_combo.setCurrentIndex(idx)
        self.low32_version_combo.currentIndexChanged.connect(self.on_low32_version_changed)
        version_layout.addRow(lang_manager.get("mc_version"), self.low32_version_combo)
        layout.addLayout(version_layout)

        self.structure_list = StructureListWidget(rng_type_filter="mt19937")
        layout.addWidget(self.structure_list)
        
        self.low32_progress = ProgressWidget()
        layout.addWidget(self.low32_progress)
        
        self.low32_settings_group = QGroupBox(lang_manager.get("advanced_settings"))
        settings_layout = QHBoxLayout(self.low32_settings_group)
        
        range_layout = QFormLayout()
        self.low32_start_input = QLineEdit("0")
        self.low32_start_input.setPlaceholderText("0 ~ 4294967295")
        self.low32_start_input.setToolTip(lang_manager.get("start_seed_tooltip"))
        
        self.low32_end_input = QLineEdit("4294967295")
        self.low32_end_input.setPlaceholderText("0 ~ 4294967295")
        self.low32_end_input.setToolTip(lang_manager.get("end_seed_tooltip"))
        
        range_layout.addRow(lang_manager.get("start_value"), self.low32_start_input)
        range_layout.addRow(lang_manager.get("end_value"), self.low32_end_input)
        
        settings_layout.addLayout(range_layout)
        
        mode_layout = QVBoxLayout()
        self.low32_test_mode_btn = QPushButton(lang_manager.get("test_mode"))
        self.low32_test_mode_btn.clicked.connect(self.enable_low32_test_mode)
        mode_layout.addWidget(self.low32_test_mode_btn)
        
        self.low32_full_mode_btn = QPushButton(lang_manager.get("full_mode"))
        self.low32_full_mode_btn.clicked.connect(self.enable_low32_full_mode)
        mode_layout.addWidget(self.low32_full_mode_btn)
        
        settings_layout.addLayout(mode_layout)
        
        config_layout = QFormLayout()

        # Determine optimal process count (max 16 to avoid resource exhaustion)
        max_processes = min(mp.cpu_count(), 16)

        self.low32_process_count_input = QSpinBox()
        self.low32_process_count_input.setRange(1, max_processes)
        self.low32_process_count_input.setValue(max_processes)
        config_layout.addRow(lang_manager.get("process_count"), self.low32_process_count_input)
        
        settings_layout.addLayout(config_layout)
        
        layout.addWidget(self.low32_settings_group)
        
        self.low32_results_group = QGroupBox(lang_manager.get("results_list"))
        results_layout = QVBoxLayout(self.low32_results_group)
        self.low32_results_list = QListWidget()
        self.low32_results_list.itemDoubleClicked.connect(self.copy_low32_seed)
        results_layout.addWidget(self.low32_results_list)
        
        result_btn_layout = QHBoxLayout()
        self.copy_low32_btn = QPushButton(lang_manager.get("copy_selected"))
        self.copy_low32_btn.clicked.connect(self.copy_selected_low32_seed)
        self.export_low32_btn = QPushButton(lang_manager.get("export_results"))
        self.export_low32_btn.clicked.connect(self.export_low32_results)
        result_btn_layout.addWidget(self.copy_low32_btn)
        result_btn_layout.addWidget(self.export_low32_btn)
        results_layout.addLayout(result_btn_layout)
        
        layout.addWidget(self.low32_results_group)
        
        button_layout = QHBoxLayout()
        self.start_low32_btn = QPushButton(lang_manager.get("start_cracking"))
        self.start_low32_btn.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold;")
        self.pause_low32_btn = QPushButton(lang_manager.get("pause"))
        self.pause_low32_btn.setEnabled(False)
        self.restart_low32_btn = QPushButton(lang_manager.get("restart"))
        self.restart_low32_btn.setStyleSheet("background-color: #FF9800; color: white; font-weight: bold;")
        
        button_layout.addWidget(self.start_low32_btn)
        button_layout.addWidget(self.pause_low32_btn)
        button_layout.addWidget(self.restart_low32_btn)
        layout.addLayout(button_layout)
        
        self.low32_status_label = QLabel(lang_manager.get("ready"))
        self.low32_status_label.setStyleSheet("QLabel { background-color: #f0f0f0; padding: 5px; border: 1px solid #ccc; }")
        layout.addWidget(self.low32_status_label)
        
        self.start_low32_btn.clicked.connect(self.start_low32_cracking)
        self.pause_low32_btn.clicked.connect(self.pause_low32_cracking)
        self.restart_low32_btn.clicked.connect(self.restart_low32_cracking)
        
        return widget
    
    def create_high32_panel(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        
        input_layout = QFormLayout()
        
        self.low32_value_input = QLineEdit()
        self.low32_value_input.setPlaceholderText(lang_manager.get("low32_value_placeholder"))
        input_layout.addRow(lang_manager.get("low32_value"), self.low32_value_input)
        
        self.mc_version_combo = QComboBox()
        self.update_mc_version_combo()
        # Set default version to the highest version (first option)
        self.mc_version_combo.setCurrentIndex(0)
        self.mc_version_combo.currentIndexChanged.connect(self.on_mc_version_changed)
        input_layout.addRow(lang_manager.get("mc_version"), self.mc_version_combo)
        
        layout.addLayout(input_layout)
        
        self.biome_list = BiomeListWidget()
        layout.addWidget(self.biome_list)
        
        # Java LCG structure list (optional, for faster high32 cracking)
        self.lcg_structure_list = StructureListWidget(rng_type_filter="java_lcg")
        layout.addWidget(self.lcg_structure_list)
        
        self.high32_progress = ProgressWidget()
        layout.addWidget(self.high32_progress)
        
        self.high32_settings_group = QGroupBox(lang_manager.get("advanced_settings"))
        settings_layout = QHBoxLayout(self.high32_settings_group)
        
        range_layout = QFormLayout()
        self.high32_start_input = QLineEdit("0")
        self.high32_start_input.setPlaceholderText("0 ~ 4294967295")
        self.high32_start_input.setToolTip(lang_manager.get("start_seed_tooltip"))
        
        self.high32_end_input = QLineEdit("4294967295")
        self.high32_end_input.setPlaceholderText("0 ~ 4294967295")
        self.high32_end_input.setToolTip(lang_manager.get("end_seed_tooltip"))
        
        range_layout.addRow(lang_manager.get("start_value"), self.high32_start_input)
        range_layout.addRow(lang_manager.get("end_value"), self.high32_end_input)
        
        settings_layout.addLayout(range_layout)
        
        mode_layout = QVBoxLayout()
        self.high32_test_mode_btn = QPushButton(lang_manager.get("test_mode"))
        self.high32_test_mode_btn.clicked.connect(self.enable_high32_test_mode)
        mode_layout.addWidget(self.high32_test_mode_btn)
        
        self.high32_full_mode_btn = QPushButton(lang_manager.get("full_mode"))
        self.high32_full_mode_btn.clicked.connect(self.enable_high32_full_mode)
        mode_layout.addWidget(self.high32_full_mode_btn)
        
        settings_layout.addLayout(mode_layout)
        
        config_layout = QFormLayout()

        # Determine optimal process count (max 16 to avoid resource exhaustion)
        max_processes = min(mp.cpu_count(), 16)

        self.high32_process_count_input = QSpinBox()
        self.high32_process_count_input.setRange(1, max_processes)
        self.high32_process_count_input.setValue(max_processes)
        config_layout.addRow(lang_manager.get("process_count"), self.high32_process_count_input)
        
        settings_layout.addLayout(config_layout)
        
        layout.addWidget(self.high32_settings_group)
        
        self.high32_results_group = QGroupBox(lang_manager.get("results_list"))
        results_layout = QVBoxLayout(self.high32_results_group)
        self.high32_results_list = QListWidget()
        self.high32_results_list.itemDoubleClicked.connect(self.copy_high32_seed)
        results_layout.addWidget(self.high32_results_list)
        
        result_btn_layout = QHBoxLayout()
        self.copy_high32_btn = QPushButton(lang_manager.get("copy_selected"))
        self.copy_high32_btn.clicked.connect(self.copy_selected_high32_seed)
        self.export_high32_btn = QPushButton(lang_manager.get("export_results"))
        self.export_high32_btn.clicked.connect(self.export_high32_results)
        result_btn_layout.addWidget(self.copy_high32_btn)
        result_btn_layout.addWidget(self.export_high32_btn)
        results_layout.addLayout(result_btn_layout)
        
        layout.addWidget(self.high32_results_group)
        
        button_layout = QHBoxLayout()
        self.start_high32_btn = QPushButton(lang_manager.get("start_cracking"))
        self.start_high32_btn.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold;")
        self.pause_high32_btn = QPushButton(lang_manager.get("pause"))
        self.pause_high32_btn.setEnabled(False)
        self.restart_high32_btn = QPushButton(lang_manager.get("restart"))
        self.restart_high32_btn.setStyleSheet("background-color: #FF9800; color: white; font-weight: bold;")
        
        button_layout.addWidget(self.start_high32_btn)
        button_layout.addWidget(self.pause_high32_btn)
        button_layout.addWidget(self.restart_high32_btn)
        layout.addLayout(button_layout)
        
        self.high32_status_label = QLabel(lang_manager.get("ready"))
        self.high32_status_label.setStyleSheet("QLabel { background-color: #f0f0f0; padding: 5px; border: 1px solid #ccc; }")
        layout.addWidget(self.high32_status_label)
        
        self.start_high32_btn.clicked.connect(self.start_high32_cracking)
        self.pause_high32_btn.clicked.connect(self.pause_high32_cracking)
        self.restart_high32_btn.clicked.connect(self.restart_high32_cracking)
        
        return widget
    
    def setup_menu(self):
        menubar = self.menuBar()
        
        self.file_menu = menubar.addMenu(lang_manager.get("file_menu"))
        
        self.exit_action = QAction(lang_manager.get("exit"), self)
        self.exit_action.setShortcut("Ctrl+Q")
        self.exit_action.triggered.connect(self.close)
        self.file_menu.addAction(self.exit_action)
        
        self.settings_menu = menubar.addMenu(lang_manager.get("settings_menu"))
        
        self.language_menu = self.settings_menu.addMenu(lang_manager.get("language_menu"))
        
        self.zh_action = QAction("中文", self)
        self.zh_action.triggered.connect(lambda: self.change_language("zh_CN"))
        self.language_menu.addAction(self.zh_action)
        
        self.en_action = QAction("English", self)
        self.en_action.triggered.connect(lambda: self.change_language("en_US"))
        self.language_menu.addAction(self.en_action)
        
        self.update_language_menu()
        
        self.help_menu = menubar.addMenu(lang_manager.get("help_menu"))
        
        self.about_action = QAction(lang_manager.get("about"), self)
        self.about_action.triggered.connect(self.show_about)
        self.help_menu.addAction(self.about_action)
    
    def on_low32_version_changed(self):
        new_key = self.low32_version_combo.currentData()
        old_key = self.structure_list.version_key or LOW32_VERSION_DEFAULT
        if new_key == old_key:
            return

        # Auto-map structure names between modern and legacy variants
        # (village <-> village_116, nether_complexes <-> fortress_114, etc.);
        # display names are identical
        alias = get_switch_aliases(new_key)
        mapped = [dict(s) for s in self.structure_list.structures]
        for s in mapped:
            if s["type"] in alias:
                s["type"] = alias[s["type"]]

        # Structures with no variant in the new tier block the switch
        # (same warning + rollback flow as the high32 biome check)
        unsupported = []
        for s in mapped:
            cfg = self.structure_list.raw_structure_data.get(s["type"], {})
            if not structure_supported(cfg, new_key):
                label = cfg.get("name_zh") if lang_manager.language == "zh_CN" else cfg.get("name_en")
                label = label or s["type"]
                if label not in unsupported:
                    unsupported.append(label)

        if unsupported:
            QMessageBox.critical(
                self,
                lang_manager.get("version_compatibility_warning"),
                lang_manager.get("structures_not_available").format(
                    new_key, "\n".join(unsupported)) + "\n\n" +
                ("请先删除不兼容的结构，或选择更高的版本。" if lang_manager.language == "zh_CN"
                 else "Please remove incompatible structures first, or select a higher version."),
                QMessageBox.Ok)
            # Restore to previous version
            self.low32_version_combo.blockSignals(True)
            prev_index = self.low32_version_combo.findData(old_key)
            if prev_index >= 0:
                self.low32_version_combo.setCurrentIndex(prev_index)
            self.low32_version_combo.blockSignals(False)
            return

        # Switch passes: refresh dialog options for the new tier FIRST
        # (update_table resolves display names via structure_data), then
        # apply the mapped names and redraw
        self.structure_list.set_version(new_key)
        self.structure_list.structures = mapped
        self.structure_list.update_table()

    def start_low32_cracking(self):
        if self.high32_worker and self.high32_worker.isRunning():
            QMessageBox.warning(self, lang_manager.get("warning"), lang_manager.get("high32_running_stop_first"))
            return

        if self.low32_worker and self.low32_worker.isRunning():
            QMessageBox.warning(self, lang_manager.get("warning"), lang_manager.get("low32_running"))
            return
        
        structures = self.structure_list.get_structures()
        if not structures:
            QMessageBox.warning(self, lang_manager.get("warning"), lang_manager.get("add_structure_first"))
            return
        
        try:
            start = int(self.low32_start_input.text())
            end = int(self.low32_end_input.text())
            
            if start < 0 or start > 4294967295:
                QMessageBox.warning(self, lang_manager.get("warning"), lang_manager.get("start_value_range"))
                return
            
            if end < 0 or end > 4294967295:
                QMessageBox.warning(self, lang_manager.get("warning"), lang_manager.get("end_value_range"))
                return
            
            if start > end:
                QMessageBox.warning(self, lang_manager.get("warning"), lang_manager.get("start_less_than_end"))
                return
                
        except ValueError:
            QMessageBox.warning(self, lang_manager.get("warning"), lang_manager.get("invalid_number"))
            return
        
        original_start = start
        progress_file = os.path.join(get_base_path(), "progress_low32.json")
        if os.path.exists(progress_file):
            print(f"[UI] Found progress file: {progress_file}")
            reply = self._ask_progress_dialog()
            if reply == QMessageBox.Yes:
                try:
                    with open(progress_file, 'r', encoding='utf-8') as f:
                        progress_data = json.load(f)
                    
                    print(f"[UI] Progress data loaded: {progress_data}")
                    
                    saved_start = progress_data.get("current_position", start)
                    original_start = progress_data.get("original_start_value", start)

                    print(f"[UI] Saved start: {saved_start:,}")
                    print(f"[UI] Original start: {original_start:,}")
                    print(f"[UI] Current start: {start:,}")

                    if saved_start > start:
                        start = saved_start
                        print(f"[UI] Resuming from position: {start:,}")
                        print(f"[UI] Original start value: {original_start:,}")

                    # Calculate progress relative to original start value
                    total_range = end - original_start + 1
                    progress = (start - original_start) / total_range * 100 if total_range > 0 else 100
                    # Clamp progress to valid range [0, 100]
                    progress = max(0, min(100, progress))
                    print(f"[UI] Calculated progress: {progress:.2f}%")
                    self.low32_progress.update_progress(progress, 0, 0)
                    self.low32_status_label.setText(lang_manager.get("resume_from_progress_percent").format(progress))
                except Exception as e:
                    print(f"[UI ERROR] Failed to load progress: {e}")
            elif reply == QMessageBox.No:
                print(f"[UI] User chose to start from beginning, removing progress file")
                if os.path.exists(progress_file):
                    os.remove(progress_file)
            else:
                # Cancel / window close: abort the start entirely
                print(f"[UI] User cancelled, not starting")
                return
        
        self.structure_list.set_enabled(False)
        self.set_low32_settings_enabled(False)
        self.start_low32_btn.setEnabled(False)
        self.pause_low32_btn.setEnabled(True)
        self.restart_low32_btn.setEnabled(True)
        
        self.start_high32_btn.setEnabled(False)
        self.pause_high32_btn.setEnabled(False)
        self.restart_high32_btn.setEnabled(True)
        
        # Get user-specified process count
        process_count = self.low32_process_count_input.value()

        self.low32_worker = Low32Worker(structures, start, end, process_count=process_count,
                                        mc_version=self.low32_version_combo.currentData())
        self.low32_worker.original_start_value = original_start
        self.low32_worker.progress_updated.connect(self.update_low32_progress)
        self.low32_worker.found_seed.connect(self.add_low32_result)
        self.low32_worker.finished.connect(self.low32_finished)
        self.low32_worker.error_occurred.connect(self.show_error)
        self.low32_worker.compute_device_info.connect(self.update_low32_compute_device)
        self.low32_worker.structure_info_updated.connect(self.update_low32_structure_info)
        self.low32_worker.estimate_hint_updated.connect(self.update_low32_estimate_hint)

        self.low32_worker.start()
        self.low32_status_label.setText(lang_manager.get("start_low32_cracking"))
    
    def pause_low32_cracking(self):
        if self.low32_worker:
            text = self.pause_low32_btn.text()
            if text == lang_manager.get("pause"):
                self.low32_worker.pause()
                # The core only pauses at its next checkpoint (the current
                # batch must finish first; a 1B-seed GPU batch can take a
                # while), so show an in-between state until the core reports
                # it is paused.
                self.pause_low32_btn.setText(lang_manager.get("pausing"))
                if self._low32_pause_poll is None:
                    self._low32_pause_poll = QTimer(self)
                    self._low32_pause_poll.timeout.connect(self._poll_low32_pause)
                self._low32_pause_poll.start(150)
            else:
                self._stop_low32_pause_poll()
                self.low32_worker.resume()
                self.pause_low32_btn.setText(lang_manager.get("pause"))
                self.start_high32_btn.setEnabled(False)
                self.restart_high32_btn.setEnabled(False)
                self.low32_status_label.setText(lang_manager.get("cracking_resumed"))

    def _poll_low32_pause(self):
        # Safety net: any state reset that changes the button text ends polling
        if self.pause_low32_btn.text() != lang_manager.get("pausing"):
            self._stop_low32_pause_poll()
            return
        worker = self.low32_worker
        if worker is None or worker.stop_event.is_set():
            self._stop_low32_pause_poll()
            return
        if worker.control.is_paused():
            # Pause took effect in the core: show "continue" and unlock high32
            self._stop_low32_pause_poll()
            self.pause_low32_btn.setText(lang_manager.get("continue"))
            self.start_high32_btn.setEnabled(True)
            self.restart_high32_btn.setEnabled(True)
            self.low32_status_label.setText(lang_manager.get("cracking_paused"))

    def _stop_low32_pause_poll(self):
        if self._low32_pause_poll is not None:
            self._low32_pause_poll.stop()

    def _ask_progress_dialog(self):
        """Ask how to handle an existing progress file.

        Returns QMessageBox.Yes (resume) / No (start over) / Cancel. The
        dialog's window-close button and Esc map to Cancel, so closing the
        dialog aborts the start instead of cracking from the beginning.
        """
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Question)
        box.setWindowTitle(lang_manager.get("continue_cracking"))
        box.setText(lang_manager.get("progress_detected"))
        box.addButton(QMessageBox.Yes)
        box.addButton(QMessageBox.No)
        cancel = box.addButton(QMessageBox.Cancel)
        box.setDefaultButton(cancel)
        box.setEscapeButton(cancel)  # X / Esc = cancel, not "start over"
        box.exec_()
        return box.result()
    
    def restart_low32_cracking(self):
        reply = QMessageBox.question(
            self, lang_manager.get("confirm"),
            lang_manager.get("confirm_restart"),
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            print(f"[UI] Restarting low32 cracking...")
            self._stop_low32_pause_poll()
            
            if self.low32_worker:
                print(f"[UI] Stopping worker...")
                self.low32_worker.stop()
                # Detach stale signals: the QThread may linger until the core
                # notices the stop request (current CPU batch can take a while),
                # and its events must not repopulate the freshly reset UI.
                try:
                    self.low32_worker.disconnect()
                except TypeError:
                    pass
                self.low32_worker.wait(1000)
                self.low32_worker = None
                print(f"[UI] Worker stopped and cleared")
            
            progress_low32_file = os.path.join(get_base_path(), "progress_low32.json")
            if os.path.exists(progress_low32_file):
                print(f"[UI] Removing progress file")
                os.remove(progress_low32_file)
            
            self.start_low32_btn.setEnabled(True)
            self.pause_low32_btn.setEnabled(False)
            self.pause_low32_btn.setText(lang_manager.get("pause"))
            self.restart_low32_btn.setEnabled(False)
            
            self.start_high32_btn.setEnabled(True)
            self.pause_high32_btn.setEnabled(False)
            self.restart_high32_btn.setEnabled(False)
            
            self.structure_list.set_enabled(True)
            self.set_low32_settings_enabled(True)
            self.low32_progress.reset()
            self.low32_results_list.clear()
            self.low32_results.clear()
            self.low32_status_label.setText(lang_manager.get("reset"))
            print(f"[UI] Restart complete")
    
    def start_high32_cracking(self):
        if self.low32_worker and self.low32_worker.isRunning():
            QMessageBox.warning(self, lang_manager.get("warning"), lang_manager.get("low32_running"))
            return

        if self.high32_worker and self.high32_worker.isRunning():
            QMessageBox.warning(self, lang_manager.get("warning"), lang_manager.get("high32_running"))
            return
        
        low32_text = self.low32_value_input.text().strip()
        if not low32_text:
            QMessageBox.warning(self, lang_manager.get("warning"), lang_manager.get("input_low32_value_first"))
            return
        
        try:
            low32_value = int(low32_text)
        except ValueError:
            QMessageBox.warning(self, lang_manager.get("warning"), lang_manager.get("low32_value_must_be_integer"))
            return
        
        biomes = self.biome_list.get_biomes()
        if not biomes:
            QMessageBox.warning(self, lang_manager.get("warning"), lang_manager.get("add_biome_first"))
            return
        
        try:
            start = int(self.high32_start_input.text())
            end = int(self.high32_end_input.text())
            
            if start < 0 or start > 4294967295:
                QMessageBox.warning(self, lang_manager.get("warning"), lang_manager.get("start_value_range"))
                return
            
            if end < 0 or end > 4294967295:
                QMessageBox.warning(self, lang_manager.get("warning"), lang_manager.get("end_value_range"))
                return
            
            if start > end:
                QMessageBox.warning(self, lang_manager.get("warning"), lang_manager.get("start_less_than_end"))
                return
                
        except ValueError:
            QMessageBox.warning(self, lang_manager.get("warning"), lang_manager.get("invalid_number"))
            return
        
        progress_file = os.path.join(get_base_path(), "progress_high32.json")
        original_start = start  # Default: use user input start value as original

        if os.path.exists(progress_file):
            print(f"[UI] Found high32 progress file: {progress_file}")
            reply = self._ask_progress_dialog()
            if reply == QMessageBox.Yes:
                try:
                    with open(progress_file, 'r', encoding='utf-8') as f:
                        progress_data = json.load(f)
                    
                    print(f"[UI] High32 progress data loaded: {progress_data}")
                    
                    saved_start = progress_data.get("current_position", 0)
                    original_start = progress_data.get("original_start_value", start)

                    print(f"[UI] Saved start: {saved_start:,}")
                    print(f"[UI] Original start: {original_start:,}")
                    print(f"[UI] Current start: {start:,}")

                    if saved_start > start:
                        start = saved_start
                        print(f"[UI] Resuming from position: {start:,}")

                    # Calculate progress relative to original start value
                    total_range = end - original_start + 1
                    progress = (start - original_start) / total_range * 100 if total_range > 0 else 100
                    # Clamp progress to valid range [0, 100]
                    progress = max(0, min(100, progress))
                    print(f"[UI] Calculated progress: {progress:.2f}%")
                    self.high32_progress.update_progress(progress, 0, 0)
                    self.high32_status_label.setText(lang_manager.get("resume_from_progress_percent").format(progress))
                except Exception as e:
                    print(f"[UI ERROR] Failed to load high32 progress: {e}")
            elif reply == QMessageBox.No:
                print(f"[UI] User chose to start from beginning, removing high32 progress file")
                if os.path.exists(progress_file):
                    os.remove(progress_file)
                # Fresh start: clear leftover results and the progress bar
                self.high32_results_list.clear()
                self.high32_results.clear()
                self.high32_progress.reset()
            else:
                # Cancel / window close: abort the start entirely
                print(f"[UI] User cancelled, not starting")
                return
        
        self.biome_list.set_enabled(False)
        self.lcg_structure_list.set_enabled(False)
        self.set_high32_settings_enabled(False)
        self.set_high32_inputs_enabled(False)

        # Get optional Java LCG structures (for phase 2 acceleration)
        lcg_structures = self.lcg_structure_list.get_structures()

        self.start_high32_btn.setEnabled(False)
        # Java LCG mode cannot be paused (the LCG verify loops only honor
        # stop), so disable the pause button upfront with a tooltip.
        self.using_lcg = bool(lcg_structures)
        self.pause_high32_btn.setEnabled(not self.using_lcg)
        self.pause_high32_btn.setToolTip(
            lang_manager.get("lcg_pause_unavailable") if self.using_lcg else "")
        self.restart_high32_btn.setEnabled(True)

        self.start_low32_btn.setEnabled(False)
        self.pause_low32_btn.setEnabled(False)
        self.restart_low32_btn.setEnabled(True)

        # Get user-specified process count
        process_count = self.high32_process_count_input.value()

        self.high32_worker = High32Worker(low32_value, biomes, start, end, original_start=original_start, mc_version=self.mc_version_combo.currentData(), process_count=process_count, lcg_structures=lcg_structures)
        self.high32_worker.progress_updated.connect(self.update_high32_progress)
        self.high32_worker.found_seed.connect(self.add_high32_result)
        self.high32_worker.finished.connect(self.high32_finished)
        self.high32_worker.error_occurred.connect(self.show_error)
        self.high32_worker.biome_info_updated.connect(self.update_high32_biome_info)  # Connect new signal

        self.high32_worker.start()

    def update_high32_biome_info(self, biome_info):
        """Update high32 status label with biome sorting info"""
        # Keep both the status and biome info visible
        current_text = lang_manager.get("start_high32_cracking")
        self.high32_status_label.setText(current_text + "\n" + biome_info)
    
    def pause_high32_cracking(self):
        if self.high32_worker:
            if getattr(self, "using_lcg", False):
                # LCG verify loops ignore pause; the button is disabled but
                # guard here too (e.g. stale state after phase switch).
                return
            text = self.pause_high32_btn.text()
            if text == lang_manager.get("pause"):
                self.high32_worker.pause()
                # The core only pauses at its next checkpoint (the current
                # batch/sample/estimate chunk must finish first), so show an
                # in-between state until the core reports it is paused.
                self.pause_high32_btn.setText(lang_manager.get("pausing"))
                if self._pause_poll is None:
                    self._pause_poll = QTimer(self)
                    self._pause_poll.timeout.connect(self._poll_high32_pause)
                self._pause_poll.start(150)
            else:
                self._stop_pause_poll()
                self.high32_worker.resume()
                self.pause_high32_btn.setText(lang_manager.get("pause"))
                self.set_high32_inputs_enabled(False)
                self.start_low32_btn.setEnabled(False)
                self.restart_low32_btn.setEnabled(False)
                self.high32_status_label.setText(lang_manager.get("cracking_resumed"))

    def _poll_high32_pause(self):
        # Safety net: any state reset that changes the button text ends polling
        if self.pause_high32_btn.text() != lang_manager.get("pausing"):
            self._stop_pause_poll()
            return
        worker = self.high32_worker
        if worker is None or worker.stop_event.is_set():
            self._stop_pause_poll()
            return
        if worker.control.is_paused():
            # Pause took effect in the core: show "continue" and unlock inputs
            self._stop_pause_poll()
            self.pause_high32_btn.setText(lang_manager.get("continue"))
            self.set_high32_inputs_enabled(True)
            self.start_low32_btn.setEnabled(True)
            self.restart_low32_btn.setEnabled(True)
            self.high32_status_label.setText(lang_manager.get("cracking_paused"))

    def _stop_pause_poll(self):
        if self._pause_poll is not None:
            self._pause_poll.stop()

    def restart_high32_cracking(self):
        reply = QMessageBox.question(
            self, lang_manager.get("confirm"),
            lang_manager.get("confirm_restart"),
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            if self.high32_worker:
                self.high32_worker.stop()
                # Detach stale signals: the QThread may linger until the core
                # notices the stop request (e.g. mid-candidate LCG verify),
                # and its events must not repopulate the freshly reset UI.
                try:
                    self.high32_worker.disconnect()
                except TypeError:
                    pass
                self.high32_worker = None
            self._stop_pause_poll()
            
            progress_high32_file = os.path.join(get_base_path(), "progress_high32.json")
            if os.path.exists(progress_high32_file):
                os.remove(progress_high32_file)
            
            self.start_high32_btn.setEnabled(True)
            self.pause_high32_btn.setEnabled(False)
            self.pause_high32_btn.setText(lang_manager.get("pause"))
            self.restart_high32_btn.setEnabled(True)
            
            self.start_low32_btn.setEnabled(True)
            self.pause_low32_btn.setEnabled(False)
            self.restart_low32_btn.setEnabled(True)
            
            self.biome_list.set_enabled(True)
            self.lcg_structure_list.set_enabled(True)
            self.set_high32_settings_enabled(True)
            self.set_high32_inputs_enabled(True)
            self.high32_results_list.clear()
            self.high32_results.clear()
            self.high32_status_label.setText(lang_manager.get("reset"))
            self.pause_high32_btn.setEnabled(False)
            self.pause_high32_btn.setText(lang_manager.get("pause"))
            self.high32_progress.reset()
            self.high32_results_list.clear()
            self.high32_results.clear()
            self.high32_status_label.setText(lang_manager.get("reset"))
    
    def update_low32_progress(self, progress, speed, eta):
        self.low32_progress.update_progress(progress, speed, eta)
    
    def update_high32_progress(self, progress, speed, eta):
        self.high32_progress.update_progress(progress, speed, eta)
    
    def add_low32_result(self, seed):
        self.low32_results.append(seed)
        self.low32_results_list.addItem(f"{lang_manager.get('seed')}: {seed}")
    
    def add_high32_result(self, seed):
        self.high32_results.append(seed)
        SIGNED64_MAX = 9223372036854775807
        UINT64_MAX = 18446744073709551615
        display_seed = seed if seed <= SIGNED64_MAX else seed - UINT64_MAX - 1
        self.high32_results_list.addItem(f"{lang_manager.get('full_seed')}: {display_seed}")

    def update_low32_compute_device(self, device_info):
        """Update status label with compute device info (GPU/CPU)"""
        current_text = self.low32_status_label.text()
        self.low32_status_label.setText(f"{current_text} | {device_info}")

    def update_low32_structure_info(self, structure_info):
        """Update status label with structure sorting info (simplified)"""
        import json
        try:
            order_info = json.loads(structure_info)

            # Build display text with proper format
            order_lines = []
            for i, item in enumerate(order_info, 1):
                # Format: "(x, z) -> 结构名 (spread_type)"
                line = f"({item['x']}, {item['z']}) -> {item['name']} ({item['spread_type']})"
                order_lines.append(line)

            # Join with newlines
            order_text = "\n" + lang_manager.get("sample_order") + ":\n" + "\n".join(order_lines)

            # Update status label
            # Current text is like "开始低32位破解."
            # We need to insert the order info before the CPU info
            current_text = self.low32_status_label.text()

            # Check if CPU info is already appended
            if " | " in current_text:
                # Split and recombine: "开始低32位破解. | CPU (4 cores)"
                base_text, cpu_info = current_text.split(" | ", 1)
                new_text = base_text + order_text + " | " + cpu_info
            else:
                # No CPU info yet, just append order info
                new_text = current_text + order_text

            self.low32_status_label.setText(new_text)
        except Exception as e:
            print(f"[ERROR] Failed to parse structure info: {e}")

    def update_low32_estimate_hint(self, hint):
        """Append the candidate-count estimate hint to the low32 status label"""
        current_text = self.low32_status_label.text()
        self.low32_status_label.setText(current_text + "\n" + hint)

    def low32_finished(self, results):
        self._stop_low32_pause_poll()
        self.start_low32_btn.setEnabled(True)
        self.pause_low32_btn.setEnabled(False)
        self.pause_low32_btn.setText(lang_manager.get("pause"))
        self.restart_low32_btn.setEnabled(True)
        
        self.start_high32_btn.setEnabled(True)
        self.pause_high32_btn.setEnabled(False)
        self.restart_high32_btn.setEnabled(True)
        
        self.structure_list.set_enabled(True)
        self.set_low32_settings_enabled(True)
        
        self.low32_status_label.setText(lang_manager.get("low32_finished_msg").format(len(results)))
        
        try:
            from PyQt5.QtMultimedia import QSound
            sound_path = os.path.join(os.path.dirname(__file__), "..", "sounds", "complete.wav")
            if os.path.exists(sound_path):
                QSound.play(sound_path)
            else:
                QApplication.beep()
        except:
            QApplication.beep()
    
    def high32_finished(self, results):
        self._stop_pause_poll()
        self.start_high32_btn.setEnabled(True)
        self.pause_high32_btn.setEnabled(False)
        self.pause_high32_btn.setText(lang_manager.get("pause"))
        self.pause_high32_btn.setToolTip("")
        self.restart_high32_btn.setEnabled(True)
        
        self.start_low32_btn.setEnabled(True)
        self.pause_low32_btn.setEnabled(False)
        self.restart_low32_btn.setEnabled(True)
        
        self.biome_list.set_enabled(True)
        self.set_high32_settings_enabled(True)
        self.set_high32_inputs_enabled(True)
        
        self.high32_status_label.setText(lang_manager.get("high32_finished_msg").format(len(results)))
        
        try:
            from PyQt5.QtMultimedia import QSound
            sound_path = os.path.join(os.path.dirname(__file__), "..", "sounds", "complete.wav")
            if os.path.exists(sound_path):
                QSound.play(sound_path)
            else:
                QApplication.beep()
        except:
            QApplication.beep()
    
    def show_error(self, error_msg):
        QMessageBox.critical(self, lang_manager.get("error"), lang_manager.get("cracking_error_msg").format(error_msg))
        self.statusBar().showMessage(lang_manager.get("cracking_error"))
    
    def enable_low32_test_mode(self):
        self.low32_start_input.setText("0")
        self.low32_end_input.setText("100000000")
        QMessageBox.information(self, lang_manager.get("info"), lang_manager.get("test_mode_enabled"))
    
    def enable_low32_full_mode(self):
        self.low32_start_input.setText("0")
        self.low32_end_input.setText("4294967295")
        QMessageBox.information(self, lang_manager.get("info"), lang_manager.get("full_mode_enabled"))
    
    def enable_high32_test_mode(self):
        self.high32_start_input.setText("0")
        self.high32_end_input.setText("100000000")
        QMessageBox.information(self, lang_manager.get("info"), lang_manager.get("test_mode_enabled"))
    
    def enable_high32_full_mode(self):
        self.high32_start_input.setText("0")
        self.high32_end_input.setText("4294967295")
        QMessageBox.information(self, lang_manager.get("info"), lang_manager.get("full_mode_enabled"))
    
    def set_low32_settings_enabled(self, enabled):
        self.low32_start_input.setEnabled(enabled)
        self.low32_end_input.setEnabled(enabled)
        self.low32_test_mode_btn.setEnabled(enabled)
        self.low32_full_mode_btn.setEnabled(enabled)
        self.low32_process_count_input.setEnabled(enabled)
    
    def set_high32_settings_enabled(self, enabled):
        self.high32_start_input.setEnabled(enabled)
        self.high32_end_input.setEnabled(enabled)
        self.high32_test_mode_btn.setEnabled(enabled)
        self.high32_full_mode_btn.setEnabled(enabled)
        self.high32_process_count_input.setEnabled(enabled)
    
    def set_high32_inputs_enabled(self, enabled):
        self.low32_value_input.setEnabled(enabled)
        self.mc_version_combo.setEnabled(enabled)
    
    def change_language(self, lang):
        self.config_manager.set("language", lang)
        self.update_language_menu()
        QMessageBox.information(
            self, lang_manager.get("info"),
            lang_manager.get("restart_required", "语言设置已更改，重启程序后生效！")
        )
    
    def update_language_menu(self):
        current_lang = self.config_manager.get("language", "en_US")
        
        self.zh_action.setText("• 中文" if current_lang == "zh_CN" else "中文")
        self.en_action.setText("• English" if current_lang == "en_US" else "English")
    
    def update_mc_version_combo(self):
        self.mc_version_combo.blockSignals(True)
        
        current_data = self.mc_version_combo.currentData()
        self.mc_version_combo.clear()
        
        # 使用新的版本配置（只显示基岩版）
        for option in WINUI_VERSION_OPTIONS:
            # Select display text based on current language
            text = option["text_zh"] if lang_manager.language == "zh_CN" else option["text_en"]
            self.mc_version_combo.addItem(text, option["data"])
        
        # Default to latest version (1.21.60-26.23)
        if not current_data:
            current_data = "1.21.50"
        
        if current_data:
            index = self.mc_version_combo.findData(current_data)
            if index >= 0:
                self.mc_version_combo.setCurrentIndex(index)
            else:
                # If not found, default to first option
                self.mc_version_combo.setCurrentIndex(0)
        
        self.mc_version_combo.blockSignals(False)
    
    def on_mc_version_changed(self):
        version_key = self.mc_version_combo.currentData()
        
        # Check biome version compatibility first (before updating version)
        biomes = self.biome_list.get_biomes()
        
        if biomes:
            from ui.utils.biome_version_filter import check_biome_version_compatibility
            warnings = check_biome_version_compatibility(biomes, version_key, self.biome_list.biome_data)
            
            if warnings:
                # User switched to lower version, but has higher version biomes
                warning_msgs = []
                for w in warnings:
                    warning_msgs.append(w['message'])
                
                # Show error dialog
                QMessageBox.critical(
                    self, 
                    lang_manager.get("version_compatibility_warning"),
                    lang_manager.get("biomes_not_available").format(version_key, "\n".join(warning_msgs)) + 
                    "\n\n" + ("请先删除不兼容的群系，或选择更高的版本。" if lang_manager.language == "zh_CN" else "Please remove incompatible biomes first, or select a higher version."),
                    QMessageBox.Ok
                )
                
                # Restore to previous version
                self.mc_version_combo.blockSignals(True)
                prev_index = self.mc_version_combo.findData(self.biome_list.mc_version)
                if prev_index >= 0:
                    self.mc_version_combo.setCurrentIndex(prev_index)
                self.mc_version_combo.blockSignals(False)
                return
        
        # Only update version after compatibility check passes
        # Get actual cubiomes version code (for cracking)
        mc_version_code = get_cubiomes_version(version_key)
        
        # Pass Bedrock version string (for version compatibility check)
        self.biome_list.set_mc_version(version_key)
        
        # Check version warnings (sulfur caves, etc.)
        version_warning = get_version_warning(version_key)
        if version_warning:
            QMessageBox.warning(
                self,
                "版本警告" if lang_manager.language == "zh_CN" else "Version Warning",
                version_warning + ("\n\n详细信息请查看README文档。" if lang_manager.language == "zh_CN" else "\n\nSee README for details."),
                QMessageBox.Ok
            )
    
    def show_about(self):
        QMessageBox.about(
            self, lang_manager.get("about_title"),
            f"MCBE Seed Cracker v1.5.0\n\n{lang_manager.get('about_text')}"
        )
    
    def copy_low32_seed(self, item):
        text = item.text()
        seed = text.split(": ")[1]
        clipboard = QApplication.clipboard()
        clipboard.setText(seed)
        self.statusBar().showMessage(f"{lang_manager.get('seed_copied')}: {seed}")
    
    def copy_high32_seed(self, item):
        text = item.text()
        seed = text.split(": ")[1]
        clipboard = QApplication.clipboard()
        clipboard.setText(seed)
        self.statusBar().showMessage(f"{lang_manager.get('seed_copied')}: {seed}")
    
    def copy_selected_low32_seed(self):
        current_item = self.low32_results_list.currentItem()
        if current_item:
            self.copy_low32_seed(current_item)
        else:
            QMessageBox.warning(self, lang_manager.get("warning"), lang_manager.get("select_seed_first"))
    
    def copy_selected_high32_seed(self):
        current_item = self.high32_results_list.currentItem()
        if current_item:
            self.copy_high32_seed(current_item)
        else:
            QMessageBox.warning(self, lang_manager.get("warning"), lang_manager.get("select_seed_first"))
    
    def export_low32_results(self):
        if not self.low32_results:
            QMessageBox.warning(self, lang_manager.get("warning"), lang_manager.get("no_results_to_export"))
            return
        
        file_path, _ = QFileDialog.getSaveFileName(
            self, lang_manager.get("export_low32_title"), "low32_results.txt", lang_manager.get("text_files")
        )
        
        if file_path:
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(f"{lang_manager.get('export_low32_header')}\n")
                    f.write("=" * 50 + "\n\n")
                    f.write(f"{lang_manager.get('mc_version_label')}: {self.mc_version_combo.currentText()}\n")
                    f.write(f"{lang_manager.get('found_seeds').format(len(self.low32_results), lang_manager.get('candidate_seed'))}\n\n")
                    f.write(f"{lang_manager.get('candidate_seeds_list')}:\n")
                    for i, seed in enumerate(self.low32_results, 1):
                        f.write(f"{i}. {seed}\n")
                
                QMessageBox.information(self, lang_manager.get("success"), lang_manager.get("results_exported_msg").format(file_path))
                self.statusBar().showMessage(lang_manager.get("results_exported").format(""))
            except Exception as e:
                QMessageBox.critical(self, lang_manager.get("error"), lang_manager.get("export_failed_msg").format(str(e)))
    
    def export_high32_results(self):
        if not self.high32_results:
            QMessageBox.warning(self, lang_manager.get("warning"), lang_manager.get("no_results_to_export"))
            return
        
        file_path, _ = QFileDialog.getSaveFileName(
            self, lang_manager.get("export_high32_title"), "high32_results.txt", lang_manager.get("text_files")
        )
        
        if file_path:
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(f"{lang_manager.get('export_high32_header')}\n")
                    f.write("=" * 50 + "\n\n")
                    f.write(f"{lang_manager.get('mc_version_label')}: {self.mc_version_combo.currentText()}\n")
                    f.write(f"{lang_manager.get('low32_value_label')}: {self.low32_value_input.text()}\n")
                    f.write(f"{lang_manager.get('found_seeds').format(len(self.high32_results), lang_manager.get('full_seed'))}\n\n")
                    f.write(f"{lang_manager.get('full_seeds_list')}:\n")
                    SIGNED64_MAX = 9223372036854775807
                    UINT64_MAX = 18446744073709551615
                    for i, seed in enumerate(self.high32_results, 1):
                        display_seed = seed if seed <= SIGNED64_MAX else seed - UINT64_MAX - 1
                        f.write(f"{i}. {display_seed}\n")
                
                QMessageBox.information(self, lang_manager.get("success"), lang_manager.get("results_exported_msg").format(file_path))
                self.statusBar().showMessage(lang_manager.get("results_exported").format(""))
            except Exception as e:
                QMessageBox.critical(self, lang_manager.get("error"), lang_manager.get("export_failed_msg").format(str(e)))
    
    def closeEvent(self, event):
        if self.low32_worker and self.low32_worker.isRunning():
            reply = QMessageBox.question(
                self, lang_manager.get("confirm"),
                lang_manager.get("confirm_exit_low32"),
                QMessageBox.Yes | QMessageBox.No
            )
            if reply == QMessageBox.No:
                event.ignore()
                return
            self.low32_worker.stop()
        
        if self.high32_worker and self.high32_worker.isRunning():
            reply = QMessageBox.question(
                self, lang_manager.get("confirm"),
                lang_manager.get("confirm_exit_high32"),
                QMessageBox.Yes | QMessageBox.No
            )
            if reply == QMessageBox.No:
                event.ignore()
                return
            self.high32_worker.stop()
        
        self.save_session_data()
    
    def save_session_data(self):
        session_data = {
            "structures": self.structure_list.get_structures(),
            "biomes": self.biome_list.get_biomes(),
            "lcg_structures": self.lcg_structure_list.get_structures(),
            "low32_results": self.low32_results,
            "high32_results": self.high32_results,
            "low32_value": self.low32_value_input.text(),
            "low32_start_value": self.low32_start_input.text(),
            "low32_end_value": self.low32_end_input.text(),
            "high32_start_value": self.high32_start_input.text(),
            "high32_end_value": self.high32_end_input.text(),
            "mc_version": self.mc_version_combo.currentData(),  # Save version data instead of display text
            "low32_mc_version": self.low32_version_combo.currentData(),
            "low32_process_count": self.low32_process_count_input.value(),
            "high32_process_count": self.high32_process_count_input.value()
        }
        
        try:
            session_file = os.path.join(get_base_path(), "session_data.json")
            with open(session_file, 'w', encoding='utf-8') as f:
                json.dump(session_data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"[ERROR] Failed to save session data: {e}")
    
    def load_session_data(self):
        session_file = os.path.join(get_base_path(), "session_data.json")
        if os.path.exists(session_file):
            try:
                with open(session_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                # Apply the low32 version tier BEFORE restoring structures so
                # legacy entries are not silently dropped by set_version
                if "low32_mc_version" in data:
                    idx = self.low32_version_combo.findData(data["low32_mc_version"])
                    if idx >= 0:
                        self.low32_version_combo.blockSignals(True)
                        self.low32_version_combo.setCurrentIndex(idx)
                        self.low32_version_combo.blockSignals(False)
                        self.structure_list.set_version(data["low32_mc_version"])

                if "structures" in data:
                    self.structure_list.structures = data["structures"]
                    self.structure_list.update_table()
                
                if "biomes" in data:
                    self.biome_list.biomes = data["biomes"]
                    self.biome_list.update_table()
                
                if "lcg_structures" in data:
                    self.lcg_structure_list.structures = data["lcg_structures"]
                    self.lcg_structure_list.update_table()
                
                if "low32_results" in data:
                    self.low32_results = data["low32_results"]
                    self.low32_results_list.clear()
                    for seed in self.low32_results:
                        self.low32_results_list.addItem(f"{lang_manager.get('seed')}: {seed}")
                
                if "high32_results" in data:
                    self.high32_results = data["high32_results"]
                    self.high32_results_list.clear()
                    for seed in self.high32_results:
                        self.high32_results_list.addItem(f"{lang_manager.get('full_seed')}: {seed}")
                
                if "low32_value" in data:
                    self.low32_value_input.setText(data["low32_value"])
                
                if "low32_start_value" in data:
                    self.low32_start_input.setText(data["low32_start_value"])
                
                if "low32_end_value" in data:
                    self.low32_end_input.setText(data["low32_end_value"])
                
                if "high32_start_value" in data:
                    self.high32_start_input.setText(data["high32_start_value"])
                
                if "high32_end_value" in data:
                    self.high32_end_input.setText(data["high32_end_value"])
                
                if "mc_version" in data:
                    self.mc_version_combo.blockSignals(True)
                    index = self.mc_version_combo.findData(data["mc_version"])  # Use findData to search version data
                    if index >= 0:
                        self.mc_version_combo.setCurrentIndex(index)
                        self.biome_list.set_mc_version(data["mc_version"])  # Update biome list version
                    self.mc_version_combo.blockSignals(False)
                
                if "low32_process_count" in data:
                    self.low32_process_count_input.setValue(data["low32_process_count"])
                
                if "high32_process_count" in data:
                    self.high32_process_count_input.setValue(data["high32_process_count"])
                
                progress_low32_file = os.path.join(get_base_path(), "progress_low32.json")
                if os.path.exists(progress_low32_file):
                    self.restore_low32_progress_ui()
                
                progress_high32_file = os.path.join(get_base_path(), "progress_high32.json")
                if os.path.exists(progress_high32_file):
                    self.restore_high32_progress_ui()
                
            except Exception as e:
                print(f"[ERROR] Failed to load session data: {e}")
    
    def restore_low32_progress_ui(self):
        try:
            print(f"[UI] Restoring low32 progress UI...")
            progress_file = os.path.join(get_base_path(), "progress_low32.json")
            with open(progress_file, 'r', encoding='utf-8') as f:
                progress_data = json.load(f)
            
            print(f"[UI] Progress data: {progress_data}")
            
            start = progress_data.get("start_value", 0)
            end = progress_data.get("end_value", 4294967295)
            current = progress_data.get("current_position", start)
            original_start = progress_data.get("original_start_value", start)
            
            print(f"[UI] Start: {start:,}")
            print(f"[UI] End: {end:,}")
            print(f"[UI] Current: {current:,}")
            print(f"[UI] Original start: {original_start:,}")
            
            if current >= end:
                print(f"[UI] Progress already completed, skipping restore")
                return
            
            progress = (current - original_start) / (end - original_start + 1) * 100 if end > original_start else 0
            # Clamp progress to valid range [0, 100]
            progress = max(0, min(100, progress))
            print(f"[UI] Calculated progress: {progress:.2f}%")
            self.low32_progress.update_progress(progress, 0, 0)
            
            self.low32_status_label.setText(lang_manager.get("progress_restored"))
            print(f"[UI] Low32 progress UI restored successfully")
            
        except Exception as e:
            print(f"[ERROR] Failed to restore low32 progress UI: {e}")
    
    def restore_high32_progress_ui(self):
        try:
            progress_file = os.path.join(get_base_path(), "progress_high32.json")
            with open(progress_file, 'r', encoding='utf-8') as f:
                progress_data = json.load(f)
            
            start = progress_data.get("start_value", 0)
            end = progress_data.get("end_value", 4294967295)
            current = progress_data.get("current_position", start)
            original_start = progress_data.get("original_start_value", start)  # Use original_start_value for progress calculation
            
            if current >= end:
                return
            
            progress = (current - original_start) / (end - original_start + 1) * 100 if end > original_start else 0
            # Clamp progress to valid range [0, 100]
            progress = max(0, min(100, progress))
            self.high32_progress.update_progress(progress, 0, 0)
            
            self.high32_status_label.setText(lang_manager.get("progress_restored"))
            
        except Exception as e:
            print(f"[ERROR] Failed to restore high32 progress UI: {e}")
