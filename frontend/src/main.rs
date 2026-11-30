#![cfg_attr(windows, windows_subsystem = "windows")]

fn main() -> eframe::Result {
    intracore_desktop::desktop::launch()
}
