from __future__ import annotations

from dataclasses import asdict
import json
from pathlib import Path
import sys

from PySide6 import QtCore, QtGui, QtWidgets


def _bootstrap_common_imports() -> None:
    root = Path(__file__).resolve().parents[2]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))


_bootstrap_common_imports()
from rapidpy_common.gaussmeter import gaussmeter_driver_status  # noqa: E402
from rapidpy_common.ui import (  # noqa: E402
    apply_card_shadow,
    apply_liquid_glass_theme,
    apply_window_bounds_guard,
    set_app_icon,
)

from .probe import PortProbeResult, sweep_ports, test_ms2_port  # noqa: E402


class SweepWorker(QtCore.QObject):
    result_ready = QtCore.Signal(object)
    progress = QtCore.Signal(str)
    finished = QtCore.Signal()

    def __init__(self, *, enhanced_only: bool, ms2_port: PortProbeResult | None = None) -> None:
        super().__init__()
        self._enhanced_only = enhanced_only
        self._ms2_port = ms2_port
        self._stop_requested = False

    @QtCore.Slot()
    def run(self) -> None:
        try:
            if self._ms2_port is not None:
                self.result_ready.emit(test_ms2_port(self._ms2_port))
            else:
                results = sweep_ports(
                    enhanced_only=self._enhanced_only,
                    progress=self._on_progress,
                    stop_requested=lambda: self._stop_requested,
                )
                for result in results:
                    self.result_ready.emit(result)
        finally:
            self.finished.emit()

    def stop(self) -> None:
        self._stop_requested = True

    def _on_progress(self, index: int, total: int, port: str) -> None:
        self.progress.emit(f"Scanning {port} ({index}/{total})")


class MainWindow(QtWidgets.QMainWindow):
    COLUMN_HEADERS = [
        "Port",
        "Description",
        "Adapter",
        "Detected Device",
        "Confidence",
        "Protocol",
        "Notes",
    ]

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("RapidPy COM Port Mapper")
        self.resize(1320, 760)
        self._worker_thread: QtCore.QThread | None = None
        self._worker: SweepWorker | None = None
        self._results_by_port: dict[str, PortProbeResult] = {}
        self._build_ui()
        self._apply_module_style_overrides()
        self._wire_events()
        self._update_probe_capabilities()
        QtCore.QTimer.singleShot(150, self.start_sweep)

    def _build_ui(self) -> None:
        root = QtWidgets.QWidget(self)
        self.setCentralWidget(root)

        layout = QtWidgets.QHBoxLayout(root)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(14)

        left_card = QtWidgets.QFrame()
        left_card.setObjectName("card")
        left_card.setMinimumWidth(360)
        left = QtWidgets.QVBoxLayout(left_card)
        left.setContentsMargins(18, 18, 18, 18)
        left.setSpacing(12)

        title = QtWidgets.QLabel("COM Port Mapper")
        title.setObjectName("title")
        subtitle = QtWidgets.QLabel("Sweep RAPID serial devices and identify likely roles before launching subsystem apps.")
        subtitle.setObjectName("subtitle")
        subtitle.setWordWrap(True)
        left.addWidget(title)
        left.addWidget(subtitle)

        self.enhanced_only = QtWidgets.QCheckBox("Probe only enhanced / PCI serial adapters (skips USB gaussmeter search)")
        self.enhanced_only.setChecked(False)
        left.addWidget(self.enhanced_only)

        self.capability_label = QtWidgets.QLabel()
        self.capability_label.setObjectName("valuePill")
        self.capability_label.setWordWrap(True)
        left.addWidget(self.capability_label)

        button_row = QtWidgets.QHBoxLayout()
        self.sweep_btn = QtWidgets.QPushButton("Sweep Ports")
        self.sweep_btn.setObjectName("accent")
        self.stop_btn = QtWidgets.QPushButton("Stop")
        self.stop_btn.setEnabled(False)
        self.copy_btn = QtWidgets.QPushButton("Copy Selected")
        button_row.addWidget(self.sweep_btn)
        button_row.addWidget(self.stop_btn)
        button_row.addWidget(self.copy_btn)
        left.addLayout(button_row)
        self.ms2_btn = QtWidgets.QPushButton("Test MS2 on selected port")
        self.ms2_btn.setEnabled(False)
        left.addWidget(self.ms2_btn)

        self.status_label = QtWidgets.QLabel("Ready")
        self.status_label.setObjectName("valuePill")
        left.addWidget(self.status_label)

        # ADwin board status
        adwin_title = QtWidgets.QLabel("ADwin Board")
        adwin_title.setObjectName("subtitle")
        left.addWidget(adwin_title)

        self.adwin_status_label = QtWidgets.QLabel("Not checked")
        self.adwin_status_label.setObjectName("valuePill")
        self.adwin_status_label.setWordWrap(True)
        left.addWidget(self.adwin_status_label)

        btn_check_adwin = QtWidgets.QPushButton("Check ADwin Board")
        btn_check_adwin.clicked.connect(self._check_adwin)
        left.addWidget(btn_check_adwin)

        note = QtWidgets.QLabel(
            "High-confidence auto-identification covers motor controllers, SQUID, and gaussmeter ports when the "
            "legacy gm0.dll driver is available. To confirm a Bartington MS2, select its port and run the MS2 test "
            "with the meter’s Measure/Zero toggle centered."
        )
        note.setWordWrap(True)
        left.addWidget(note)

        console_title = QtWidgets.QLabel("Console")
        console_title.setObjectName("subtitle")
        left.addWidget(console_title)

        self.console = QtWidgets.QPlainTextEdit()
        self.console.setObjectName("console")
        self.console.setReadOnly(True)
        left.addWidget(self.console, stretch=1)

        right_card = QtWidgets.QFrame()
        right_card.setObjectName("card")
        right = QtWidgets.QVBoxLayout(right_card)
        right.setContentsMargins(14, 14, 14, 14)
        right.setSpacing(10)

        self.table = QtWidgets.QTableWidget(0, len(self.COLUMN_HEADERS))
        self.table.setHorizontalHeaderLabels(self.COLUMN_HEADERS)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QtWidgets.QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QtWidgets.QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(4, QtWidgets.QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(5, QtWidgets.QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(6, QtWidgets.QHeaderView.ResizeToContents)
        right.addWidget(self.table, stretch=1)

        details_title = QtWidgets.QLabel("Selected Port Details")
        details_title.setObjectName("subtitle")
        right.addWidget(details_title)

        self.details = QtWidgets.QPlainTextEdit()
        self.details.setObjectName("detailsConsole")
        self.details.setReadOnly(True)
        self.details.setMaximumHeight(170)
        right.addWidget(self.details)

        layout.addWidget(left_card)
        layout.addWidget(right_card, stretch=1)

        apply_card_shadow(left_card)
        apply_card_shadow(right_card)

    def _apply_module_style_overrides(self) -> None:
        self.setStyleSheet(
            self.styleSheet()
            + """
            QPlainTextEdit#console,
            QPlainTextEdit#detailsConsole {
                background: rgba(255, 255, 255, 0.94);
                color: #2f2827;
                border-radius: 16px;
                border: 1px solid rgba(122, 2, 25, 0.16);
                padding: 8px;
                selection-background-color: rgba(122, 2, 25, 0.18);
                selection-color: #2f2827;
            }
            """
        )

    def _check_adwin(self) -> None:
        """Probe ADwin DLL presence, BTL path, and board liveness."""
        lines: list[str] = []
        try:
            from rapidpy_common.adwin_af import (
                AdwinAFController, AdwinBoardConfig, AdwinError,
                _find_adwin_btl_folder,
            )
        except ImportError as exc:
            self.adwin_status_label.setText(f"Import error: {exc}")
            return

        # 1. DLL check
        import struct
        dll_name = "adwin32.dll" if struct.calcsize("P") == 4 else "adwin64.dll"
        try:
            import ctypes
            ctypes.WinDLL(f"C:\\Windows\\{dll_name}")
            lines.append(f"✓ DLL: {dll_name}")
        except OSError:
            try:
                ctypes.WinDLL(dll_name)
                lines.append(f"✓ DLL: {dll_name} (PATH)")
            except OSError as e:
                lines.append(f"✗ DLL: {dll_name} not found — install ADwin driver")
                self.adwin_status_label.setText("\n".join(lines))
                return

        # 2. BTL path
        btl_folder = _find_adwin_btl_folder()
        if btl_folder:
            lines.append(f"✓ BTL: {btl_folder}")
        else:
            lines.append("✗ BTL: auto-detect failed — set path manually in ADwin app")

        # 3. Board liveness (Test_Version)
        try:
            ctrl = AdwinAFController(AdwinBoardConfig())
            ver = ctrl.test_version()
            if ver == 0:
                lines.append("● Board: connected but not booted (Test_Version = 0)")
            else:
                lines.append(f"✓ Board: live (Test_Version = {ver})")
        except AdwinError as exc:
            lines.append(f"✗ Board: {exc}")
        except Exception as exc:
            lines.append(f"✗ Board: unexpected error — {exc}")

        self.adwin_status_label.setText("\n".join(lines))

    def _wire_events(self) -> None:
        self.sweep_btn.clicked.connect(self.start_sweep)
        self.stop_btn.clicked.connect(self.stop_sweep)
        self.copy_btn.clicked.connect(self.copy_selected)
        self.ms2_btn.clicked.connect(self.start_ms2_test)
        self.table.itemSelectionChanged.connect(self._update_details)
        self.enhanced_only.toggled.connect(self._update_probe_capabilities)

    def start_sweep(self) -> None:
        if self._worker_thread is not None:
            return
        self._results_by_port.clear()
        self.table.setRowCount(0)
        self.details.clear()
        self.console.clear()
        self._update_probe_capabilities()
        self._set_status("Scanning COM ports...")
        self._start_worker()

    def start_ms2_test(self) -> None:
        rows = self.table.selectionModel().selectedRows()
        if self._worker_thread is not None or not rows:
            return
        port = self.table.item(rows[0].row(), 0).text()
        self._set_status(f"Testing {port} for MS2 (up to 51 seconds)…")
        self._start_worker(self._results_by_port[port])

    def _start_worker(self, ms2_port: PortProbeResult | None = None) -> None:
        self.sweep_btn.setEnabled(False)
        self.ms2_btn.setEnabled(False)
        self.stop_btn.setEnabled(ms2_port is None)

        self._worker_thread = QtCore.QThread(self)
        self._worker = SweepWorker(enhanced_only=self.enhanced_only.isChecked(), ms2_port=ms2_port)
        self._worker.moveToThread(self._worker_thread)
        self._worker_thread.started.connect(self._worker.run)
        self._worker.result_ready.connect(self._show_ms2_result if ms2_port is not None else self._append_result)
        self._worker.progress.connect(self._log_progress)
        if ms2_port is None:
            self._worker.finished.connect(self._finish_sweep)
        self._worker.finished.connect(self._worker_thread.quit)
        self._worker_thread.finished.connect(self._worker_thread.deleteLater)
        self._worker_thread.finished.connect(self._clear_worker_refs)
        self._worker_thread.start()

    def stop_sweep(self) -> None:
        if self._worker is None:
            return
        self._worker.stop()
        self._set_status("Stopping sweep...")
        self.console.appendPlainText("Stop requested. Finishing the current probe step.")

    def copy_selected(self) -> None:
        selected = self.table.selectionModel().selectedRows()
        if not selected:
            QtWidgets.QMessageBox.information(self, "No Selection", "Select a row first.")
            return
        row = selected[0].row()
        port = self.table.item(row, 0).text()
        result = self._results_by_port.get(port)
        if result is None:
            return
        payload_dict = asdict(result)
        payload_dict.pop("legacy_hints", None)
        payload = json.dumps(payload_dict, indent=2)
        QtWidgets.QApplication.clipboard().setText(payload)
        self.console.appendPlainText(f"Copied details for {port} to the clipboard.")

    def _append_result(self, result: PortProbeResult) -> None:
        self._results_by_port[result.port] = result
        matching_items = self.table.findItems(result.port, QtCore.Qt.MatchFlag.MatchExactly)
        existing = next((item for item in matching_items if item.column() == 0), None)
        if existing is None:
            row = self.table.rowCount()
            self.table.insertRow(row)
        else:
            row = existing.row()
        values = [
            result.port,
            result.description or "-",
            result.adapter_family,
            result.detected_device,
            result.confidence,
            result.protocol or "-",
            result.notes or "-",
        ]
        for column, value in enumerate(values):
            item = QtWidgets.QTableWidgetItem(value)
            if column in (0, 3, 4, 5):
                item.setTextAlignment(QtCore.Qt.AlignCenter)
            self.table.setItem(row, column, item)
        if result.confidence == "High":
            for column in range(len(values)):
                self.table.item(row, column).setBackground(QtGui.QColor(255, 247, 211))
        elif result.confidence == "Blocked":
            for column in range(len(values)):
                self.table.item(row, column).setBackground(QtGui.QColor(255, 231, 231))

        summary = f"{result.port}: {result.detected_device}"
        if result.protocol:
            summary += f" [{result.protocol}]"
        self.console.appendPlainText(summary)

    def _show_ms2_result(self, result: PortProbeResult) -> None:
        previous = self._results_by_port[result.port]
        if result.confidence == "High" or previous.confidence != "High":
            self._append_result(result)
            self._update_details()
        else:
            self.console.appendPlainText(f"{result.port}: {result.notes} {result.raw_response}".strip())
        self._set_status(f"{result.port}: {result.detected_device}")

    def _log_progress(self, message: str) -> None:
        self._set_status(message)

    def _finish_sweep(self) -> None:
        self.sweep_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        high_confidence = sum(1 for result in self._results_by_port.values() if result.confidence == "High")
        self._set_status(f"Sweep complete. {high_confidence} high-confidence match(es).")
        self.console.appendPlainText(self.status_label.text())

    def _clear_worker_refs(self) -> None:
        self._worker = None
        self._worker_thread = None
        self.sweep_btn.setEnabled(True)
        self._update_details()

    def _set_status(self, message: str) -> None:
        self.status_label.setText(message)

    def _update_details(self) -> None:
        selected = self.table.selectionModel().selectedRows()
        self.ms2_btn.setEnabled(self._worker_thread is None and bool(selected))
        if not selected:
            self.details.clear()
            return
        row = selected[0].row()
        port = self.table.item(row, 0).text()
        result = self._results_by_port.get(port)
        if result is None:
            self.details.clear()
            return
        payload = [
            f"Port: {result.port}",
            f"Description: {result.description or '-'}",
            f"Manufacturer: {result.manufacturer or '-'}",
            f"Adapter: {result.adapter_family}",
            f"HWID: {result.hwid or '-'}",
            f"Location: {result.location or '-'}",
            f"Detected device: {result.detected_device}",
            f"Confidence: {result.confidence}",
            f"Protocol: {result.protocol or '-'}",
            f"Notes: {result.notes or '-'}",
            f"Raw response: {result.raw_response or '-'}",
        ]
        self.details.setPlainText("\n".join(payload))

    def _update_probe_capabilities(self) -> None:
        available, detail = gaussmeter_driver_status()
        if available:
            message = f"Gaussmeter probing enabled via {detail}."
        else:
            message = f"Gaussmeter probing unavailable: {detail}."
        if self.enhanced_only.isChecked():
            message += " PCI-only filter is on, so USB gaussmeter ports will be skipped."
        self.capability_label.setText(message)


def main() -> int:
    app = QtWidgets.QApplication(sys.argv)
    apply_window_bounds_guard(app)
    apply_liquid_glass_theme(app)
    assets_dir = Path(__file__).resolve().parent.parent / "assets"
    set_app_icon(app, "com_port_mapper_icon.png", assets_dir)
    window = MainWindow()
    set_app_icon(window, "com_port_mapper_icon.png", assets_dir)
    window.show()
    return app.exec()
