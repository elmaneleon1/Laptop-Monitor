#!/usr/bin/python3

import gi
import os
import subprocess
import re
import subprocess

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Gtk, Adw, GLib
import cairo

# RAM

def get_ram_info():
    meminfo = {}

    with open("/proc/meminfo", "r") as file:
        for line in file:
            key, value = line.split(":", 1)
            number = int(value.strip().split()[0])
            meminfo[key] = number

    total_kb = meminfo["MemTotal"]
    available_kb = meminfo["MemAvailable"]
    used_kb = total_kb - available_kb

    used_gb = used_kb / 1024 / 1024
    total_gb = total_kb / 1024 / 1024

    return used_gb, total_gb



# CPU

def read_cpu_times():
    with open("/proc/stat", "r") as file:
        line = file.readline()

    parts = line.split()[1:]
    values = [int(x) for x in parts]

    idle = values[3] + values[4]
    total = sum(values)

    return idle, total


def read_all_cpu_times():
    cpus = {}

    with open("/proc/stat", "r") as file:
        for line in file:
            if not line.startswith("cpu"):
                continue

            name = line.split()[0]

            if name == "cpu":
                continue

            parts = line.split()[1:]
            values = [int(x) for x in parts]

            idle = values[3] + values[4]
            total = sum(values)

            cpu_id = int(name.replace("cpu", ""))
            cpus[cpu_id] = (idle, total)

    return cpus


def get_cpu_temperature():
    try:
        output = subprocess.check_output(["sensors"], text=True)
    except Exception:
        return None

    for line in output.splitlines():
        line = line.strip()

        if line.startswith("Package id 0:"):
            temp_text = line.split("+")[1].split("°")[0]
            return float(temp_text)

    return None


def get_core_temperatures():
    temps = {}

    try:
        output = subprocess.check_output(["sensors"], text=True)
    except Exception:
        return temps

    pattern = re.compile(r"Core\s+(\d+):\s+\+([0-9.]+)°C")

    for line in output.splitlines():
        match = pattern.search(line)

        if match:
            core_id = int(match.group(1))
            temp = float(match.group(2))
            temps[core_id] = temp

    return temps



# utilities


def safe_float(value):
    try:
        return float(value)
    except (ValueError, TypeError):
        return None
def load_css():
    css = b"""
    progressbar.temp-green > trough > progress {
        background-color: #00a86b;
    }

    progressbar.temp-yellow > trough > progress {
        background-color: #f5c542;
    }

    progressbar.temp-red > trough > progress {
        background-color: #e01b24;
    }
    """

    provider = Gtk.CssProvider()
    provider.load_from_data(css)

    Gtk.StyleContext.add_provider_for_display(
        Gtk.Widget.get_display(Gtk.Window()),
        provider,
        Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
    )

# NVIDIA


def get_nvidia_info():
    command = [
        "nvidia-smi",
        "--query-gpu="
        "temperature.gpu,"
        "utilization.gpu,"
        "memory.used,"
        "memory.total,"
        "power.draw,"
        "power.limit",
        "--format=csv,noheader,nounits"
    ]

    output = subprocess.check_output(command, text=True).strip()

    parts = [value.strip() for value in output.split(",")]

    temp = safe_float(parts[0])
    usage = safe_float(parts[1])
    mem_used = safe_float(parts[2])
    mem_total = safe_float(parts[3])
    power_draw = safe_float(parts[4])
    power_limit = safe_float(parts[5])

    return temp, usage, mem_used, mem_total, power_draw, power_limit

def get_nvidia_performance_info():
    """
    Obtiene información de rendimiento de la GPU NVIDIA.

    Retorna:
        power_cap_active
        thermal_slowdown_active
        graphics_clock
        memory_clock
    """

    power_cap_active = None
    thermal_slowdown_active = None
    graphics_clock = None
    memory_clock = None


    # 1. POWER STATE CAP / THERMAL SLOWDOWN
    

    try:
        result = subprocess.run(
            [
                "nvidia-smi",
                "-q",
                "-d",
                "PERFORMANCE"
            ],
            capture_output=True,
            text=True,
            timeout=2
        )

        output = result.stdout

        for line in output.splitlines():

            stripped = line.strip()

            if stripped.startswith("SW Power Cap"):
                value = stripped.split(":", 1)[1].strip()
                power_cap_active = (value == "Active")

            elif stripped.startswith("SW Thermal Slowdown"):
                value = stripped.split(":", 1)[1].strip()
                thermal_slowdown_active = (value == "Active")

    except Exception:
        pass


    # 2.  CURRENT FREQUENCIES


    try:
        result = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu="
                "clocks.current.graphics,"
                "clocks.current.memory",
                "--format=csv,noheader,nounits"
            ],
            capture_output=True,
            text=True,
            timeout=2
        )

        line = result.stdout.strip()

        if line:
            parts = [
                p.strip()
                for p in line.split(",")
            ]

            if len(parts) >= 2:
                graphics_clock = safe_float(parts[0])
                memory_clock = safe_float(parts[1])

    except Exception:
        pass

    return (
        power_cap_active,
        thermal_slowdown_active,
        graphics_clock,
        memory_clock
    )
    
def get_nvidia_processes():
    try:
        output = subprocess.check_output(["nvidia-smi"], text=True)
    except Exception:
        return []

    processes = []
    inside_process_table = False

    for line in output.splitlines():
        if "| Processes:" in line:
            inside_process_table = True
            continue

        if not inside_process_table:
            continue

        if "===" in line or "GPU Memory" in line or "PID" in line or "ID" in line:
            continue

        if "+---" in line:
            continue

        if "MiB" not in line:
            continue

        clean = line.replace("|", " ").strip()
        parts = clean.split()

        if len(parts) < 7:
            continue

        pid = parts[3]
        process_type = parts[4]
        memory = parts[-1].replace("MiB", "")
        name = " ".join(parts[5:-1])

        processes.append({
            "pid": pid,
            "type": process_type,
            "name": name,
            "memory": memory
        })

    return processes

# GENERAL CARD


class InfoCard(Gtk.Box):

    def __init__(self, title, value, show_progress=False):
        super().__init__(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=8
        )

        self.set_margin_top(12)
        self.set_margin_bottom(12)
        self.set_margin_start(12)
        self.set_margin_end(12)

        self.title_label = Gtk.Label(label=title)
        self.title_label.set_xalign(0)

        self.value_label = Gtk.Label(label=value)
        self.value_label.set_xalign(0)

        self.progress = None
        self.progress_label = None

        self.append(self.title_label)
        self.append(self.value_label)

        if show_progress:
            progress_box = Gtk.Box(
                orientation=Gtk.Orientation.HORIZONTAL,
                spacing=10
            )

            self.progress = Gtk.ProgressBar()
            self.progress.set_fraction(0.0)
            self.progress.set_hexpand(True)

            self.progress_label = Gtk.Label(label="0.0 %")
            self.progress_label.set_width_chars(8)
            self.progress_label.set_xalign(1)

            progress_box.append(self.progress)
            progress_box.append(self.progress_label)

            self.append(progress_box)

    def set_value(self, value):
        self.value_label.set_text(value)

    def set_progress(self, percent):
        percent = max(0, min(100, percent))

        if self.progress is not None:
            self.progress.set_fraction(percent / 100.0)

        if self.progress_label is not None:
            self.progress_label.set_text(f"{percent:.1f} %")

class TempBar(Gtk.Box):

    def __init__(self, title):
        super().__init__(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=8
        )

        self.title = title
        self.temp = None

        self.set_size_request(220, -1)

        self.label = Gtk.Label(label=f"{title}: -- °C")
        self.label.set_xalign(0)

        self.area = Gtk.DrawingArea()
        self.area.set_content_width(220)
        self.area.set_content_height(22)
        self.area.set_draw_func(self.draw_bar)

        self.append(self.label)
        self.append(self.area)

    def set_temp(self, temp, max_temp=100.0):
        self.temp = temp
        self.max_temp = max_temp

        if temp is None:
            self.label.set_text(f"{self.title}: N/A")
        else:
            self.label.set_text(f"{self.title}: {temp:.1f} °C")

        self.area.queue_draw()

    def color_from_temp(self, temp):
        # 0-50: green -> yellow
        # 50-100: yellow -> red

        t = max(0.0, min(100.0, temp))

        if t <= 50:
            x = t / 50.0
            r = x
            g = 1.0
            b = 0.0
        else:
            x = (t - 50.0) / 50.0
            r = 1.0
            g = 1.0 - x
            b = 0.0

        return r, g, b

    def draw_bar(self, area, cr, width, height):
        # Fondo
        cr.set_source_rgb(0.25, 0.25, 0.25)
        cr.rectangle(0, 0, width, height)
        cr.fill()

        if self.temp is None:
            return

        fraction = self.temp / self.max_temp
        fraction = max(0.0, min(1.0, fraction))

        fill_width = width * fraction

        # Degradado: verde -> amarillo -> rojo
        gradient = cairo.LinearGradient(0, 0, width, 0)
        gradient.add_color_stop_rgb(0.0, 0.0, 1.0, 0.0)
        gradient.add_color_stop_rgb(0.5, 1.0, 1.0, 0.0)
        gradient.add_color_stop_rgb(1.0, 1.0, 0.0, 0.0)

        cr.set_source(gradient)
        cr.rectangle(0, 0, fill_width, height)
        cr.fill()

#CORE / YARN ROW


class CoreRow(Gtk.Box):

    def __init__(self, cpu_id):
        super().__init__(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=10
        )

        self.cpu_id = cpu_id

        self.set_margin_top(4)
        self.set_margin_bottom(4)
        self.set_margin_start(8)
        self.set_margin_end(8)

        self.name_label = Gtk.Label(label=f"CPU{cpu_id}")
        self.name_label.set_width_chars(8)
        self.name_label.set_xalign(0)

        self.progress = Gtk.ProgressBar()
        self.progress.set_hexpand(True)
        self.progress.set_fraction(0.0)

        self.usage_label = Gtk.Label(label="0.0 %")
        self.usage_label.set_width_chars(8)
        self.usage_label.set_xalign(1)

        self.temp_label = Gtk.Label(label="Temp: N/A")
        self.temp_label.set_width_chars(14)
        self.temp_label.set_xalign(1)

        self.append(self.name_label)
        self.append(self.progress)
        self.append(self.usage_label)
        self.append(self.temp_label)

    def update(self, usage, temp=None):
        usage = max(0, min(100, usage))

        self.progress.set_fraction(usage / 100.0)
        self.usage_label.set_text(f"{usage:.1f} %")

        if temp is None:
            self.temp_label.set_text("Temp: N/A")
        else:
            self.temp_label.set_text(f"Temp: {temp:.1f} °C")



# PRIMARY APPLICATION


class LaptopMonitor(Adw.Application):

    def __init__(self):
        super().__init__(
            application_id="org.laptopmonitor.LaptopMonitor"
        )

        self.last_cpu_idle = None
        self.last_cpu_total = None

        self.last_all_cpu_times = None

        self.cpu_history = []
        self.max_history = 60

        self.core_rows = {}
        self.core_detail_box = None
        self.gpu_extra_box = None
        self.gpu_extra_card = None
        self.gpu_process_text = None

    def do_activate(self):

        self.win = Adw.ApplicationWindow(
            application=self
        )
        load_css()

        self.win.set_title("Laptop Monitor")
        self.win.set_default_size(900, 650)
        self.win.set_resizable(True)

        main_box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=12
        )

        main_box.set_margin_top(20)
        main_box.set_margin_bottom(20)
        main_box.set_margin_start(20)
        main_box.set_margin_end(20)

        title = Gtk.Label(label="Laptop Monitor")
        title.set_xalign(0)


        # CPU


        self.cpu_card = InfoCard(
            "CPU",
            "Uso total: -- %\nTemperatura: -- °C\nNúcleos/hilos: --",
            show_progress=True
        )
        self.cpu_temp_bar = TempBar("CPU")
        self.cpu_row = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=20
        )

        self.cpu_card.set_hexpand(True)
        self.cpu_row.append(self.cpu_card)
        self.cpu_row.append(self.cpu_temp_bar)

        self.cpu_graph = Gtk.DrawingArea()
        self.cpu_graph.set_content_width(800)
        self.cpu_graph.set_content_height(180)
        self.cpu_graph.set_draw_func(self.draw_cpu_graph)

        self.core_button = Gtk.Button(label="Ver núcleos")
        self.core_button.connect("clicked", self.toggle_core_block)
        self.gpu_button = Gtk.Button(label="Ver NVIDIA")
        self.gpu_button.connect("clicked", self.toggle_gpu_block)

        # RAM


        self.ram_card = InfoCard(
            "RAM",
            "Usada: calculando...",
            show_progress=True
        )


        # NVIDIA


        self.gpu_card = InfoCard(
            "GPU NVIDIA",
            "Temperatura: -- °C\nUso: -- %\nVRAM: -- MB\nPotencia: -- W",
            show_progress=True
        )
        self.gpu_temp_bar = TempBar("GPU")

        self.gpu_row = Gtk.Box(
            orientation=Gtk.Orientation.HORIZONTAL,
            spacing=20
        )

        self.gpu_card.set_hexpand(True)
        self.gpu_row.append(self.gpu_card)
        self.gpu_row.append(self.gpu_temp_bar)
                

        # CPU DETAIL BLOCK


        self.core_detail_box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=4
        )
        self.core_detail_box.set_visible(False)

        core_title = Gtk.Label(
            label="Uso por hilo/núcleo y temperatura reportada por sensors"
        )
        core_title.set_xalign(0)
        core_title.set_selectable(True)

        self.core_detail_box.append(core_title)

        cpu_count = os.cpu_count() or 0

        for cpu_id in range(cpu_count):
            row = CoreRow(cpu_id)
            self.core_rows[cpu_id] = row
            self.core_detail_box.append(row)


        # NVIDIA DETAIL BLOCK


        self.gpu_extra_box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=10
        )
        self.gpu_extra_box.set_visible(False)

        self.gpu_extra_card = InfoCard(
            "Detalle NVIDIA",
            "Cargando...",
            show_progress=True
        )

        gpu_title = Gtk.Label(label="Procesos usando la GPU")
        gpu_title.set_xalign(0)
        gpu_title.set_selectable(True)

        self.gpu_process_text = Gtk.TextView()
        self.gpu_process_text.set_editable(False)
        self.gpu_process_text.set_cursor_visible(True)
        self.gpu_process_text.set_monospace(True)
        self.gpu_process_text.set_vexpand(True)

        scroll_gpu = Gtk.ScrolledWindow()
        scroll_gpu.set_min_content_height(220)
        scroll_gpu.set_vexpand(True)
        scroll_gpu.set_child(self.gpu_process_text)

        self.gpu_extra_box.append(self.gpu_extra_card)
        self.gpu_extra_box.append(gpu_title)
        self.gpu_extra_box.append(scroll_gpu)

        main_box.append(title)
        main_box.append(self.cpu_row)
        main_box.append(self.cpu_graph)
        main_box.append(self.core_button)
        main_box.append(self.core_detail_box)
        main_box.append(self.ram_card)
        main_box.append(self.gpu_row)
        main_box.append(self.gpu_button)
        main_box.append(self.gpu_extra_box)

        header = Adw.HeaderBar()
        header.set_title_widget(Gtk.Label(label="Laptop Monitor"))

        main_scroll = Gtk.ScrolledWindow()
        main_scroll.set_child(main_box)


        main_scroll.set_vexpand(True)
        main_scroll.set_hexpand(True)

        page = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=0
        )

        page.append(header)
        page.append(main_scroll)

        self.win.set_content(page)
        self.win.present()

        self.update_data()
        GLib.timeout_add_seconds(
            1,
            self.update_data
        )


    # GENERAL CPU GRAPHICS


    def draw_cpu_graph(self, area, cr, width, height):
        # Fondo
        cr.set_source_rgb(0.15, 0.15, 0.15)
        cr.rectangle(0, 0, width, height)
        cr.fill()

        left = 45
        right = 10
        top = 10
        bottom = 25

        graph_w = width - left - right
        graph_h = height - top - bottom

        # Líneas horizontales y porcentajes
        cr.set_source_rgb(0.35, 0.35, 0.35)
        cr.set_line_width(1)

        for percent in [0, 25, 50, 75, 100]:
            y = top + graph_h - (percent / 100.0) * graph_h

            cr.move_to(left, y)
            cr.line_to(left + graph_w, y)
            cr.stroke()

            cr.set_source_rgb(0.8, 0.8, 0.8)
            cr.move_to(5, y + 4)
            cr.show_text(f"{percent}%")
            cr.set_source_rgb(0.35, 0.35, 0.35)

        # Líneas verticales y tiempo
        for seconds in [60, 45, 30, 15, 0]:
            x = left + graph_w * (1 - seconds / 60.0)

            cr.move_to(x, top)
            cr.line_to(x, top + graph_h)
            cr.stroke()

            cr.set_source_rgb(0.8, 0.8, 0.8)
            cr.move_to(x - 12, height - 6)

            if seconds == 0:
                cr.show_text("ahora")
            else:
                cr.show_text(f"-{seconds}s")

            cr.set_source_rgb(0.35, 0.35, 0.35)

        if len(self.cpu_history) < 2:
            return

        # Línea de uso CPU
        cr.set_source_rgb(0.0, 0.7, 0.4)
        cr.set_line_width(2)

        step = graph_w / (self.max_history - 1)

        for i, value in enumerate(self.cpu_history):
            x = left + i * step
            y = top + graph_h - (value / 100.0) * graph_h

            if i == 0:
                cr.move_to(x, y)
            else:
                cr.line_to(x, y)

        cr.stroke()

    # CORE WINDOW

    def toggle_core_block(self, button):
        visible = self.core_detail_box.get_visible()
        self.core_detail_box.set_visible(not visible)

        if visible:
            self.core_button.set_label("Ver núcleos")
        else:
            self.core_button.set_label("Ocultar núcleos")
    def toggle_gpu_block(self, button):
        visible = self.gpu_extra_box.get_visible()
        self.gpu_extra_box.set_visible(not visible)

        if visible:
            self.gpu_button.set_label("Ver NVIDIA")
        else:
            self.gpu_button.set_label("Ocultar NVIDIA")


    # UPDATE


    def update_data(self):

        # ----------------------------------------------------
        # RAM
        # ----------------------------------------------------

        try:
            used_gb, total_gb = get_ram_info()

            self.ram_card.set_value(
                f"Usada: {used_gb:.1f} GB / {total_gb:.1f} GB"
            )

            ram_percent = 100.0 * used_gb / total_gb
            self.ram_card.set_progress(ram_percent)

        except Exception as error:
            self.ram_card.set_value(f"Error RAM: {error}")


        # CPU GENERAL


        try:
            idle, total = read_cpu_times()

            if self.last_cpu_idle is None:
                cpu_usage = 0.0
            else:
                idle_delta = idle - self.last_cpu_idle
                total_delta = total - self.last_cpu_total

                if total_delta > 0:
                    cpu_usage = 100.0 * (1.0 - idle_delta / total_delta)
                else:
                    cpu_usage = 0.0

            self.last_cpu_idle = idle
            self.last_cpu_total = total

            cpu_temp = get_cpu_temperature()
            self.cpu_temp_bar.set_temp(cpu_temp)

            if cpu_temp is not None:
                temp_text = f"{cpu_temp:.1f} °C"
            else:
                temp_text = "N/A"

            self.cpu_card.set_value(
                f"Uso total: {cpu_usage:.1f} %\n"
                f"Temperatura: {temp_text}\n"
                f"Núcleos/hilos: {os.cpu_count()}"
            )

            self.cpu_card.set_progress(cpu_usage)

            self.cpu_history.append(cpu_usage)

            if len(self.cpu_history) > self.max_history:
                self.cpu_history.pop(0)

            self.cpu_graph.queue_draw()

        except Exception as error:
            self.cpu_card.set_value(f"Error CPU: {error}")


        # CPU PER CORE / THREAD


        try:
            current_times = read_all_cpu_times()

            if self.last_all_cpu_times is not None:
                temps = get_core_temperatures()

                for cpu_id, row in self.core_rows.items():
                    if cpu_id not in current_times:
                        continue

                    idle, total = current_times[cpu_id]
                    old_idle, old_total = self.last_all_cpu_times[cpu_id]

                    idle_delta = idle - old_idle
                    total_delta = total - old_total

                    if total_delta > 0:
                        usage = 100.0 * (1.0 - idle_delta / total_delta)
                    else:
                        usage = 0.0

                    temp = temps.get(cpu_id)
                    row.update(usage, temp)

            self.last_all_cpu_times = current_times

        except Exception:
            pass

        
        # NVIDIA


        try:
            (
                temp,
                usage,
                mem_used,
                mem_total,
                power_draw,
                power_limit
            ) = get_nvidia_info()
            (
                power_cap_active,
                thermal_slowdown_active,
                graphics_clock,
                memory_clock
            ) = get_nvidia_performance_info()
            if power_cap_active is True:
                power_cap_text = "ACTIVO"
            elif power_cap_active is False:
                power_cap_text = "NO"
            else:
                power_cap_text = "N/A"


            if thermal_slowdown_active is True:
                thermal_text = "ACTIVO"
            elif thermal_slowdown_active is False:
                thermal_text = "NO"
            else:
                thermal_text = "N/A"


            if graphics_clock is not None:
                graphics_clock_text = f"{graphics_clock:.0f} MHz"
            else:
                graphics_clock_text = "N/A"


            if memory_clock is not None:
                memory_clock_text = f"{memory_clock:.0f} MHz"
            else:
                memory_clock_text = "N/A"
            self.gpu_temp_bar.set_temp(temp)

            if power_draw is not None and power_limit is not None:
                power_text = f"{power_draw:.1f} W / {power_limit:.1f} W"
            elif power_draw is not None:
                power_text = f"{power_draw:.1f} W / N/A"
            else:
                power_text = "N/A"

            temp_text = f"{temp:.0f} °C" if temp is not None else "N/A"
            usage_text = f"{usage:.0f} %" if usage is not None else "N/A"

            if mem_used is not None and mem_total is not None:
                vram_text = f"{mem_used:.0f} MB / {mem_total:.0f} MB"
            else:
                vram_text = "N/A"

            self.gpu_card.set_value(
                f"Temperatura: {temp} °C\n"
                f"Uso: {usage} %\n"
                f"VRAM: {mem_used:.0f} MB / {mem_total:.0f} MB\n"
                f"Potencia: {power_draw:.1f} W\n"
                f"Power Cap: {power_cap_text}\n"
                f"Thermal Throttle: {thermal_text}\n"
                f"Reloj GPU: {graphics_clock_text}\n"
                f"Reloj VRAM: {memory_clock_text}"
            )
            if self.gpu_extra_box.get_visible():
                self.gpu_extra_card.set_value(
                    f"Temperatura: {temp} °C\n"
                    f"Uso: {usage} %\n"
                    f"VRAM: {mem_used:.0f} MB / {mem_total:.0f} MB\n"
                    f"Potencia: {power_draw:.1f} W\n"
                    f"Power Cap: {power_cap_text}\n"
                    f"Thermal Throttle: {thermal_text}\n"
                    f"Reloj GPU: {graphics_clock_text}\n"
                    f"Reloj VRAM: {memory_clock_text}"
                )

                if usage is not None:
                    self.gpu_extra_card.set_progress(usage)

                processes = get_nvidia_processes()

                if not processes:
                    process_text = "No hay procesos usando la GPU."
                else:
                    lines = []

                    for proc in processes:
                        lines.append(
                            f"PID: {proc['pid']} | "
                            f"Tipo: {proc['type']} | "
                            f"Memoria: {proc['memory']} MiB\n"
                            f"{proc['name']}\n"
                        )

                    process_text = "\n".join(lines)

                buffer = self.gpu_process_text.get_buffer()

                if not buffer.get_has_selection():
                    buffer.set_text(process_text)
            if usage is not None:
                self.gpu_card.set_progress(usage)

        except Exception as error:
            self.gpu_card.set_value(f"Error NVIDIA: {error}")

        return True



# START APP


app = LaptopMonitor()
app.run()
