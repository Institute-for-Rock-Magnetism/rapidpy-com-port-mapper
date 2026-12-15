"""Offline port editor for the imported, separate-port 2G XY tray profile."""
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

from PySide6 import QtWidgets

from rapidpy_common.hardware_safety import HardwareSafetyStore, default_safety_path
from rapidpy_common.startup_closeout import describe_pending
from .probe import list_serial_ports


AXES = {'changer_x': 'X', 'changer_y': 'Y', 'updown': 'Lift', 'turning': 'Turn'}


def tray_settings(original, assignments):
    """Change only transport settings. The station map must already exist."""
    config = json.loads(original)
    station = config.get('motor_station', {})
    if config.get('general', {}).get('nocomm') is not True:
        raise ValueError('Save RAPID in No-Comm mode first.')
    if (station.get('use_xy_table') is not True or not station.get('xy_positions')
            or not station.get('controller') or set(station.get('addresses', {})) != set(AXES)
            or set(station.get('ports', {})) - set(AXES)):
        raise ValueError('Import the approved XY motor map in RAPID Settings first.')
    ports = {}
    used = {}

    def register(role, value):
        port = value.strip().upper().removeprefix('\\\\.\\')
        if not re.fullmatch(r'COM[1-9][0-9]*', port):
            raise ValueError(f'Enter a COM number for {role}, for example COM3.')
        if port in used:
            raise ValueError(f'Duplicate {port} for {used[port]} and {role}. Resolve the conflict before saving.')
        used[port] = role
        return port

    for section in ('vacuum', 'susceptibility'):
        device = config.get(section, {})
        if device.get('port') and device.get('enabled', True):
            register(section, device['port'])
    squid = register('SQUID', assignments['squid'])
    for axis, name in AXES.items():
        ports[axis] = register(name, assignments[axis])
    config['squid'].update(port=squid, baud=1200)
    config['changer']['port'] = ports['changer_x']
    station.update(ports=ports, baud=57600, addresses=dict.fromkeys(AXES, 16))
    return config


def save_ports(path, original, assignments):
    updated = tray_settings(original, assignments)
    store = HardwareSafetyStore(default_safety_path())
    with store.operation_lease():
        pending = describe_pending('com_port_mapper', store)
        if pending.kind != 'none':
            raise ValueError(pending.message)
        with NamedTemporaryFile('w', dir=path.parent, delete=False, encoding='utf-8') as stream:
            temporary = Path(stream.name)
        try:
            temporary.write_text(json.dumps(updated, indent=2, allow_nan=False) + '\n', encoding='utf-8')
            if path.read_bytes() != original:
                raise ValueError('Settings changed. Close and reopen the port editor.')
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


class TrayPortsDialog(QtWidgets.QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('COM Port Mapper · Offline 2G tray ports')
        path = Path(os.environ.get('RAPID_CONFIG') or Path.home() / '.rapid' / 'config.json')
        original = path.read_bytes()
        config = json.loads(original)
        station = config.get('motor_station', {})
        layout = QtWidgets.QFormLayout(self)
        layout.addRow(QtWidgets.QLabel(f'{path}\nClose RAPID first. No protocol probes. Check physical labels before saving.'))
        available = list_serial_ports()
        layout.addRow(QtWidgets.QLabel('\n'.join(f'{p.device}  {p.description}' for p in available)
                                       or 'No Windows ports listed. Check Device Manager.'))
        layout.addRow(QtWidgets.QLabel('Save sets SQUID to 1200 N,8,1 and all motors to @16, 57600 N,8,2.'))
        fields = {}
        for key, name in {'squid': 'SQUID', **AXES}.items():
            if key == 'squid':
                port = config['squid']['port']
                current = str(config['squid']['baud'])
            else:
                port = station.get('ports', {}).get(key, '')
                current = f"@{station.get('addresses', {}).get(key, '?')}, {station.get('baud', '?')}"
            fields[key] = QtWidgets.QLineEdit(port)
            layout.addRow(f'{name} (saved {current})', fields[key])
        status = QtWidgets.QLabel()
        layout.addRow(status)
        self.update_row = QtWidgets.QHBoxLayout()
        self.update_row.addStretch()
        save = QtWidgets.QPushButton('Save tray ports')
        save.setAutoDefault(False)
        layout.addRow(save)
        layout.addRow(self.update_row)

        def values():
            return {key: field.text() for key, field in fields.items()}

        def check():
            try:
                tray_settings(original, values())
            except ValueError as exc:
                status.setText(str(exc))
                save.setEnabled(False)
            else:
                status.setText('No duplicate tray ports. Device identity still requires independent verification.')
                save.setEnabled(True)

        def commit():
            try:
                save_ports(path, original, values())
            except Exception as exc:
                QtWidgets.QMessageBox.warning(self, 'Tray settings not saved', str(exc))
                return
            self.accept()

        for field in fields.values():
            field.textChanged.connect(check)
        save.clicked.connect(commit)
        check()
