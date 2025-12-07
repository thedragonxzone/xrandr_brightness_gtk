#!/usr/bin/env python3
import subprocess
import sys
import os
import json
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, GLib

APP_TITLE = "Brightness & Color Control"
CONFIG_FILENAME = "display_settings.json"

def get_script_dir():
    return os.path.dirname(os.path.abspath(__file__))

def get_config_path():
    return os.path.join(get_script_dir(), CONFIG_FILENAME)

def load_config():
    path = get_config_path()
    if os.path.exists(path):
        try:
            with open(path, 'r') as f:
                return json.load(f)
        except Exception as e:
            print(f"Błąd odczytu konfiguracji: {e}")
            return {}
    return {}

def save_config_for_output(output_name, settings_dict):
    """Odczytuje całość, aktualizuje jeden monitor i zapisuje całość."""
    current_config = load_config()
    current_config[output_name] = settings_dict
    
    path = get_config_path()
    try:
        with open(path, 'w') as f:
            json.dump(current_config, f, indent=4)
            print(f"Zapisano ustawienia dla {output_name}")
    except Exception as e:
        print(f"Błąd zapisu konfiguracji: {e}")

def get_outputs():
    try:
        proc = subprocess.run(["xrandr", "-q"], capture_output=True, text=True, check=True)
    except (FileNotFoundError, subprocess.CalledProcessError):
        return []
    outputs = []
    for line in proc.stdout.splitlines():
        if " connected" in line and not line.strip().startswith(" "):
            name = line.split()[0]
            outputs.append(name)
    return outputs

def apply_settings(output, brightness_percent, r, g, b):
    # Mapowanie jasności 0..150 -> 0.0..1.5
    b_val = max(0.0, min(1.5, brightness_percent / 100.0))
    gamma_str = f"{r:.2f}:{g:.2f}:{b:.2f}"
    
    cmd = [
        "xrandr", 
        "--output", output, 
        "--brightness", f"{b_val:.3f}",
        "--gamma", gamma_str
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

class BrightnessRow(Gtk.Box):
    def __init__(self, output_name, initial_settings=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        
        # Domyślne wartości
        defaults = {"brightness": 100, "r": 1.0, "g": 1.0, "b": 1.0}
        if initial_settings:
            defaults.update(initial_settings)

        self.output_name = output_name
        self.current_percent = defaults["brightness"]
        self.current_r = defaults["r"]
        self.current_g = defaults["g"]
        self.current_b = defaults["b"]

        # --- GÓRNY PASEK ---
        top_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.pack_start(top_box, False, False, 0)
               
        sciezka_do_ikony = os.path.join(get_script_dir(), "xrandr_brightness_gtk_ikona.svg")
        self.icon_widget = Gtk.Image() 
        try:
            self.icon_widget.set_from_file(sciezka_do_ikony)
        except Exception:
            pass
        top_box.pack_start(self.icon_widget, False, False, 0)

        self.label = Gtk.Label(label=output_name, xalign=0)
        self.label.set_width_chars(12)
        top_box.pack_start(self.label, False, False, 0)

        # Suwak jasności
        self.scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 150, 1)
        self.scale.set_value(self.current_percent)
        self.scale.set_hexpand(True)
        self.scale.set_digits(0)
        self.scale.set_tooltip_text("Jasność (Software)")
        self.scale.connect("value-changed", self.on_brightness_changed)

        self.value_label = Gtk.Label(label=f"{self.current_percent:.0f}%", xalign=1)
        self.value_label.set_width_chars(5)

        top_box.pack_start(self.scale, True, True, 0)
        top_box.pack_start(self.value_label, False, False, 0)

        # --- DOLNA SEKCJA (KOLORY) ---
        self.expander = Gtk.Expander(label="Ustawienia kolorów (Gamma RGB)")
        self.pack_start(self.expander, False, False, 0)

        color_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        color_box.set_margin_start(40)
        color_box.set_margin_end(10)
        color_box.set_margin_bottom(10)
        self.expander.add(color_box)

        def create_color_scale(label_text, tooltip, init_val):
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
            lbl = Gtk.Label(label=label_text)
            lbl.set_width_chars(2)
            scl = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0.2, 2.0, 0.05)
            scl.set_value(init_val)
            scl.set_hexpand(True)
            scl.set_digits(2)
            scl.set_tooltip_text(tooltip)
            val_lbl = Gtk.Label(label=f"{init_val:.2f}")
            val_lbl.set_width_chars(4)
            row.pack_start(lbl, False, False, 0)
            row.pack_start(scl, True, True, 0)
            row.pack_start(val_lbl, False, False, 0)
            return row, scl, val_lbl

        # R
        self.r_row, self.r_scale, self.r_val_label = create_color_scale("R", "Red Gamma", self.current_r)
        self.r_scale.connect("value-changed", self.on_color_changed, "r")
        color_box.pack_start(self.r_row, False, False, 0)

        # G
        self.g_row, self.g_scale, self.g_val_label = create_color_scale("G", "Green Gamma", self.current_g)
        self.g_scale.connect("value-changed", self.on_color_changed, "g")
        color_box.pack_start(self.g_row, False, False, 0)

        # B
        self.b_row, self.b_scale, self.b_val_label = create_color_scale("B", "Blue Gamma", self.current_b)
        self.b_scale.connect("value-changed", self.on_color_changed, "b")
        color_box.pack_start(self.b_row, False, False, 0)
        
        reset_colors_btn = Gtk.Button(label="Resetuj kolory")
        reset_colors_btn.set_halign(Gtk.Align.END)
        reset_colors_btn.connect("clicked", self.reset_colors)
        color_box.pack_start(reset_colors_btn, False, False, 5)

        # Ważne: Jeśli wczytano ustawienia, aplikujemy je od razu (przez wywołanie trigger_update)
        # Mechanizm Gtk "value-changed" odpali się przy tworzeniu suwaków, więc apply pójdzie automatycznie.

    def on_brightness_changed(self, scale):
        percent = round(scale.get_value())
        self.current_percent = percent
        self.value_label.set_text(f"{percent}%")
        self.trigger_update()

    def on_color_changed(self, scale, channel):
        val = scale.get_value()
        if channel == "r":
            self.current_r = val
            self.r_val_label.set_text(f"{val:.2f}")
        elif channel == "g":
            self.current_g = val
            self.g_val_label.set_text(f"{val:.2f}")
        elif channel == "b":
            self.current_b = val
            self.b_val_label.set_text(f"{val:.2f}")
        self.trigger_update()

    def reset_colors(self, _btn):
        self.r_scale.set_value(1.0)
        self.g_scale.set_value(1.0)
        self.b_scale.set_value(1.0)

    def trigger_update(self):
        if hasattr(self, "_debounce_id") and self._debounce_id is not None:
            GLib.source_remove(self._debounce_id)
        # Czas debounce (60ms) - po tym czasie nastąpi aplikacja i zapis
        self._debounce_id = GLib.timeout_add(60, self._apply)

    def _apply(self):
        apply_settings(
            self.output_name, 
            self.current_percent, 
            self.current_r, 
            self.current_g, 
            self.current_b
        )
        
        # ZAPIS DO PLIKU
        settings_to_save = {
            "brightness": self.current_percent,
            "r": self.current_r,
            "g": self.current_g,
            "b": self.current_b
        }
        save_config_for_output(self.output_name, settings_to_save)

        self._debounce_id = None
        return False

    def set_percent(self, percent, apply=True):
        self.current_percent = percent
        self.scale.set_value(percent)

class MainWindow(Gtk.Window):
    def __init__(self):
        super().__init__(title=APP_TITLE)

        # ZWIĘKSZONY ROZMIAR OKNA
        self.set_default_size(540, 700) 
        self.set_border_width(12)
        
        # Ikona
        try:
            icon_path = os.path.join(get_script_dir(), "xrandr_brightness_gtk_ikona.svg")
            self.set_icon_from_file(icon_path)
        except Exception:
            pass
            
        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.add(vbox)

        # Master control
        master_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        master_label = Gtk.Label(label="Master (All)", xalign=0)
        master_label.set_width_chars(12)

        self.master_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 150, 1)
        self.master_scale.set_value(100)
        self.master_scale.set_hexpand(True)
        self.master_scale.set_digits(0)
        self.master_scale.set_tooltip_text("Zmień jasność wszystkich ekranów (bez zapisu kolorów)")
        self.master_scale.connect("value-changed", self.on_master_changed)

        self.master_value = Gtk.Label(label="100%", xalign=1)
        self.master_value.set_width_chars(5)

        master_box.pack_start(master_label, False, False, 0)
        master_box.pack_start(self.master_scale, True, True, 0)
        master_box.pack_start(self.master_value, False, False, 0)

        vbox.pack_start(master_box, False, False, 0)
        vbox.pack_start(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL), False, False, 4)

        # Scrollable area
        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        self.rows_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=15)
        scroller.add(self.rows_box)
        vbox.pack_start(scroller, True, True, 0)

        self.rows = []
        self.refresh_outputs()

        # Buttons
        btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        
        reset_btn = Gtk.Button(label="Reset Jasności (100%)")
        reset_btn.connect("clicked", self.on_reset)

        refresh_btn = Gtk.Button(label="Odśwież ekrany")
        refresh_btn.connect("clicked", self.on_refresh_click)

        btn_box.pack_start(reset_btn, False, False, 0)
        btn_box.pack_start(refresh_btn, False, False, 0)
        vbox.pack_start(btn_box, False, False, 0)

        self.connect("destroy", Gtk.main_quit)

    def refresh_outputs(self):
        # Wyczyść stare widgety
        for child in list(self.rows_box.get_children()):
            self.rows_box.remove(child)
        self.rows.clear()
        
        # Pobierz konfigurację
        saved_config = load_config()
        
        outputs = get_outputs()
        if not outputs:
            info = Gtk.Label(label="Nie wykryto ekranów przez xrandr.", xalign=0)
            self.rows_box.pack_start(info, True, True, 0)
        else:
            for out in outputs:
                # Sprawdź czy mamy zapisane ustawienia dla tego monitora
                initial = saved_config.get(out, None)
                
                row = BrightnessRow(out, initial_settings=initial)
                self.rows.append(row)
                self.rows_box.pack_start(row, False, False, 0)
        
        self.show_all()
        # Zwiń expandery, żeby było czyściej
        for row in self.rows:
            row.expander.set_expanded(False)

    def on_master_changed(self, scale):
        percent = round(scale.get_value())
        self.master_value.set_text(f"{percent}%")
        for row in self.rows:
            # Uwaga: użycie mastera nadpisuje indywidualne jasności
            row.set_percent(percent, apply=True)

    def on_reset(self, _btn):
        self.master_scale.set_value(100)
        for row in self.rows:
            row.set_percent(100, apply=True)

    def on_refresh_click(self, _btn):
        self.refresh_outputs()

def main():
    try:
        subprocess.run(["xrandr", "-v"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    except Exception:
        print("Error: xrandr is required but not available.", file=sys.stderr)

    win = MainWindow()
    win.show_all()
    # Wymuszamy zwinięcie expanderów na starcie
    for row in win.rows:
        row.expander.set_expanded(False)
        
    Gtk.main()

if __name__ == "__main__":
    main()