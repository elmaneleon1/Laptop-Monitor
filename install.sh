#!/bin/sh
set -eu
cd "$(dirname "$0")"
data_dir=${XDG_DATA_HOME:-"$HOME/.local/share"}
app_dir="$data_dir/laptop-monitor"
install -Dm755 app.py "$app_dir/app.py"
icon=utilities-system-monitor
if [ -f logo.png ]; then
    install -Dm644 logo.png "$data_dir/icons/hicolor/1024x1024/apps/org.laptopmonitor.LaptopMonitor.png"
    icon=org.laptopmonitor.LaptopMonitor
fi
mkdir -p "$data_dir/applications"
cat > "$data_dir/applications/org.laptopmonitor.LaptopMonitor.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Laptop Monitor
Comment=Monitor de CPU, RAM y GPU NVIDIA
Exec="$app_dir/app.py"
Icon=$icon
Terminal=false
Categories=System;Monitor;
StartupWMClass=org.laptopmonitor.LaptopMonitor
DESKTOP
