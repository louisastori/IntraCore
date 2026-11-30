use intracore_desktop::WINDOW_TITLE;

fn main() -> eframe::Result {
    eframe::run_ui_native(
        WINDOW_TITLE,
        eframe::NativeOptions::default(),
        |_ui, _frame| {},
    )
}
