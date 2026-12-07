# Laptop Monitor

<img src="logo.png" alt="Laptop Monitor Logo" width="128">

A simple desktop monitor for Linux, written in Python using GTK 4
and libadwaita. It displays CPU usage, RAM usage, temperatures,
and NVIDIA GPU information.

## Features

- CPU activity graph and usage per core or thread.
- RAM usage.
- CPU and GPU temperatures.
- NVIDIA GPU usage, memory, power consumption, and running processes.
- Optional temperature indicator in the GNOME top bar.

## Screenshot
<img width="331" height="205" alt="image" src="https://github.com/user-attachments/assets/a7c88c47-dc4a-442f-b576-5c1edf621424" />


## Installation

Install the required packages on Ubuntu:

```sh
sudo apt install python3-gi python3-cairo python3-gi-cairo gir1.2-gtk-4.0 gir1.2-adw-1 lm-sensors
```

Run the application from the project folder:

```sh
./app.py
```

To add Laptop Monitor to the application menu, run:

```sh
./install.sh
```

NVIDIA GPU monitoring requires NVIDIA drivers and `nvidia-smi`.

## GNOME Shell Extension

The extension displays CPU and GPU temperatures in the GNOME
top bar. Clicking the indicator opens Laptop Monitor.

The extension declares support for GNOME Shell versions 46–49.

To install it, run the following commands from the project folder:

```sh
./install.sh

uuid=laptop-temp@laptop-monitor
dest="${XDG_DATA_HOME:-$HOME/.local/share}/gnome-shell/extensions/$uuid"
mkdir -p "$dest"
cp extension.js metadata.json "$dest/"
```

Log out, log back in, and enable the extension:

```sh
gnome-extensions enable laptop-temp@laptop-monitor
```

To disable it:

```sh
gnome-extensions disable laptop-temp@laptop-monitor
```

Temperatures are updated every two seconds. A notification is
displayed when the CPU reaches 85 °C or the GPU reaches 80 °C.

These temperature limits can be changed in `extension.js`.

## License

Copyright (c) 2026 Emmanuel León López.

Free for personal, educational, and permitted noncommercial use.

Other commercial uses require a separate commercial license.

See [LICENSE](LICENSE) for details.
