# RapidPy COM Port Mapper

> Part of [RAPID](https://github.com/Institute-for-Rock-Magnetism/RAPID), the IRM 2G SQUID magnetometer software. This repository is pinned in RAPID at `RapidPy/com_port_mapper`; build, install and test it from a RAPID checkout ([module repositories](https://github.com/Institute-for-Rock-Magnetism/RAPID/blob/main/docs/MODULE_REPOS.md)). It has its own version and releases. License: GPL-3.0.

Lightweight operator utility for finding RAPID serial devices on Windows before launching a subsystem app.

## What It Does

- Enumerates visible COM ports with Windows adapter metadata
- Highlights ports that look like enhanced or PCI serial adapters
- Safely probes known RAPID protocols:
  - SQUID magnetometer at `1200,N,8,1`
  - Quicksilver motor controllers at `57600,N,8,2`
  - 908A gaussmeter through the legacy `gm0.dll` driver when that DLL is installed
- Tests a selected COM port for a Bartington MS2 on request
- Lets you arrange the panels: drag a title to move one, drag a gap to resize, and
  double-click a title to fill the window. The arrangement is saved when the app
  closes. **Reset Layout** restores the default.
- Finds the MCC USB-234 on each sweep and lists what each output controls, with its
  screw-terminal pin. It only reads the USB device list: no output is opened or switched.
  Needs MCC InstaCal
- Shows legacy VB6 default role hints:
  - `COM3` Vacuum
  - `COM4` Up/Down motor
  - `COM5` Turning motor
  - `COM6` X/Changer motor
  - `COM7` Y motor
  - `COM8` Susceptibility
  - `COM9` AF
  - `COM10` SQUID

Ports without a positive protocol match are still listed with their Windows-friendly names and hardware IDs so the operator can narrow down the remaining candidates.

## Run

```bash
cd RapidPy/com_port_mapper
python -m pip install -r requirements.txt
python main.py
```

## Offline 2G tray ports (bench source)

The normal launch starts an active sweep. For offline editing run
`python RapidPy/com_port_mapper/main.py --tray-ports` from the repository root.
Save the imported XY motor map in RAPID No-Comm mode and close RAPID first.
This dialog lists Windows ports without probes and edits the existing RAPID profile
(`RAPID_CONFIG` or `%USERPROFILE%\.rapid\config.json`). Check physical labels independently.
**Save tray ports** sets the SQUID port at 1200 N,8,1, the X/Y/lift/turn ports
at 57600 N,8,2 with address 16 each, and the changer port to X. It rejects duplicate
assignments including enabled vacuum and susceptibility ports. Use RAPID Settings
or INI import for the motor map, lift targets and calibration. Standalone profiles
are separate. This editor is for the separate-port 2G tray only.

## Probe Scope

The scanner currently makes high-confidence identifications for:

- SQUID magnetometer serial lines
- Quicksilver motor controller serial lines
- 908A gaussmeter ports, but only when `gm0.dll` is present on the machine or exposed through `RAPID_GM0_DLL`

For a Bartington MS2, center the meter's Measure/Zero toggle, select its COM
port in the table, and click **Test MS2 on selected port**. The test requests
a reading in each of the meter's three serial modes until it receives a valid
response. The row shows the matching framing and the raw response. On the
Berkeley station, P4 maps to COM6. Vacuum and AF ports are listed with their
Windows adapter details and legacy role hints.
