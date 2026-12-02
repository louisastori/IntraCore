use eframe::egui::{TextEdit, Ui};

pub fn meters(value: &str, field: &str) -> Result<f64, String> {
    value
        .trim()
        .replace(',', ".")
        .parse::<f64>()
        .ok()
        .filter(|number| number.is_finite())
        .ok_or_else(|| format!("Saisis une valeur en mètres pour {field}."))
}

pub fn field(ui: &mut Ui, label: &str, value: &mut String) -> bool {
    let response = ui.label(label);
    let changed = ui
        .add(TextEdit::singleline(value).desired_width(100.0))
        .labelled_by(response.id)
        .changed();
    ui.end_row();
    changed
}
