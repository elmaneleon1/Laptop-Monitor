import GLib from "gi://GLib";
import St from "gi://St";
import {Extension} from "resource:///org/gnome/shell/extensions/extension.js";
import * as Main from "resource:///org/gnome/shell/ui/main.js";
import Clutter from "gi://Clutter";

export default class LaptopTempExtension extends Extension {

    enable() {
        // CONFIGURATION

        // Temperature warning thresholds
        this._cpuLimit = 85;
        this._gpuLimit = 80;

        // Minimum time between notifications in seconds
        this._warningCooldown = 60;

        // Last warning time for CPU and GPU
        this._lastCpuWarning = 0;
        this._lastGpuWarning = 0;

        // TOP BAR INDICATOR

        this._label = new St.Label({
            text: "CPU --°C | GPU --°C",
            y_align: 2
        });

        this._indicator = new St.Bin({
            child: this._label,
            style_class: "panel-button",
            reactive: true,
            can_focus: true,
            track_hover: true
        });

        this._indicator.connect("button-press-event", () => {
            GLib.spawn_command_line_async("gtk-launch org.laptopmonitor.LaptopMonitor");
            return Clutter.EVENT_STOP;
        });

        // Place the indicator on the left side of the top bar
        Main.panel._leftBox.add_child(this._indicator);

        // UPDATE TIMER

        this._timer = GLib.timeout_add_seconds(
            GLib.PRIORITY_DEFAULT,
            2,
            () => {
                this._update();
                return GLib.SOURCE_CONTINUE;
            }
        );

        // Initial update
        this._update();
    }

    disable() {
        // REMOVE TIMER

        if (this._timer) {
            GLib.source_remove(this._timer);
            this._timer = null;
        }

        // REMOVE INDICATOR

        if (this._indicator) {
            this._indicator.destroy();
            this._indicator = null;
        }

        this._label = null;

        this._lastCpuWarning = 0;
        this._lastGpuWarning = 0;
    }

    // EXECUTE SYSTEM COMMAND

    _runCommand(command) {
        try {
            let [ok, output] = GLib.spawn_command_line_sync(command);

            if (!ok) {
                return null;
            }

            return new TextDecoder().decode(output).trim();

        } catch (e) {
            console.error(
                `Laptop Temp: error executing command: ${e}`
            );

            return null;
        }
    }

    // CPU TEMPERATURE

    _getCpuTemp() {
        let output = this._runCommand("sensors");

        if (!output) {
            return null;
        }

        // Example: Package id 0:  +65.0°C

        let match = output.match(
            /Package id 0:\s+\+([0-9.]+)°C/
        );

        if (!match) {
            return null;
        }

        let value = parseFloat(match[1]);

        if (Number.isNaN(value)) {
            return null;
        }

        return Math.round(value);
    }

    // NVIDIA GPU TEMPERATURE

    _getGpuTemp() {
        let output = this._runCommand(
            "nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits"
        );

        if (!output) {
            return null;
        }

        let value = parseInt(output, 10);

        if (Number.isNaN(value)) {
            return null;
        }

        return value;
    }

    // CPU TEMPERATURE WARNING

    _checkCpuWarning(cpu, now) {
        if (cpu === null) {
            return;
        }

        if (cpu < this._cpuLimit) {
            return;
        }

        if (
            now - this._lastCpuWarning
            < this._warningCooldown
        ) {
            return;
        }

        Main.notify(
            "⚠ High CPU Temperature",
            `CPU temperature reached ${cpu}°C. Configured limit: ${this._cpuLimit}°C.`
        );

        this._lastCpuWarning = now;
    }

    // GPU TEMPERATURE WARNING

    _checkGpuWarning(gpu, now) {
        if (gpu === null) {
            return;
        }

        if (gpu < this._gpuLimit) {
            return;
        }

        if (
            now - this._lastGpuWarning
            < this._warningCooldown
        ) {
            return;
        }

        Main.notify(
            "⚠ High GPU Temperature",
            `GPU temperature reached ${gpu}°C. Configured limit: ${this._gpuLimit}°C.`
        );

        this._lastGpuWarning = now;
    }

    // UPDATE TEMPERATURES

    _update() {
        let cpu = this._getCpuTemp();
        let gpu = this._getGpuTemp();

        // UPDATE TOP BAR TEXT

        let cpuText =
            cpu === null
                ? "CPU --°C"
                : `CPU ${cpu}°C`;

        let gpuText =
            gpu === null
                ? "GPU --°C"
                : `GPU ${gpu}°C`;

        this._label.set_text(
            `${cpuText} | ${gpuText}`
        );

        // CURRENT MONOTONIC TIME IN SECONDS

        let now =
            GLib.get_monotonic_time() / 1000000;

        // CHECK TEMPERATURE WARNINGS

        this._checkCpuWarning(cpu, now);
        this._checkGpuWarning(gpu, now);
    }
}
