use eframe::egui::{self, Context, Ui};

use crate::layout::{LayoutKind, SiteLayout};
use crate::racks::{RackOrientation, RackParameters, RackPattern, SiteRacks};

pub enum RackOperation {
    List,
    Preview(String, RackParameters),
    Save(String, RackParameters),
    Remove(String),
}

pub struct RackRequest {
    pub sequence: u64,
    pub site_id: String,
    pub operation: RackOperation,
}

pub enum RackResult {
    Listed(SiteRacks),
    Preview(RackPattern),
    Saved(RackPattern),
    Removed(String),
}

#[derive(Default)]
pub struct RackWorkspace {
    site_id: Option<String>,
    sequence: u64,
    pending: Option<u64>,
    pub patterns: Vec<RackPattern>,
    editor: Option<RackEditor>,
    pub error: Option<String>,
}

impl RackWorkspace {
    pub fn select_site(&mut self, site_id: Option<&str>) -> bool {
        if self.site_id.as_deref() == site_id {
            return false;
        }
        self.site_id = site_id.map(str::to_owned);
        self.pending = None;
        self.editor = None;
        self.patterns.clear();
        self.error = None;
        true
    }

    pub fn begin(&mut self, operation: RackOperation) -> Option<RackRequest> {
        let site_id = self.site_id.clone()?;
        self.sequence += 1;
        self.pending = Some(self.sequence);
        self.error = None;
        if let Some(editor) = &mut self.editor {
            editor.error = None;
        }
        Some(RackRequest {
            sequence: self.sequence,
            site_id,
            operation,
        })
    }

    pub fn receive(&mut self, sequence: u64, result: Result<RackResult, String>) {
        if self.pending != Some(sequence) {
            return;
        }
        self.pending = None;
        match result {
            Ok(RackResult::Listed(data)) if self.site_id.as_deref() == Some(&data.site_id) => {
                self.patterns = data.patterns;
            }
            Ok(RackResult::Preview(pattern))
                if self.site_id.as_deref() == Some(&pattern.site_id) =>
            {
                if let Some(editor) = &mut self.editor
                    && editor.zone_id == pattern.zone_id
                {
                    editor.preview = Some(pattern);
                }
            }
            Ok(RackResult::Saved(pattern)) if self.site_id.as_deref() == Some(&pattern.site_id) => {
                self.patterns
                    .retain(|saved| saved.zone_id != pattern.zone_id);
                self.patterns.push(pattern);
                self.editor = None;
            }
            Ok(RackResult::Removed(zone_id)) => {
                self.patterns.retain(|saved| saved.zone_id != zone_id);
                self.editor = None;
            }
            Ok(_) => {}
            Err(error) => {
                if let Some(editor) = &mut self.editor {
                    editor.error = Some(error);
                } else {
                    self.error = Some(error);
                }
            }
        }
    }

    pub fn open(&mut self, plan: &SiteLayout) {
        if let Some(zone) = plan
            .elements
            .iter()
            .find(|zone| zone.kind == LayoutKind::RackArea)
        {
            let saved = self
                .patterns
                .iter()
                .find(|pattern| pattern.zone_id == zone.id);
            self.editor = Some(RackEditor::new(&zone.id, saved));
        }
    }

    pub fn busy(&self) -> bool {
        self.pending.is_some() || self.editor.is_some()
    }

    pub fn preview(&self) -> Option<&RackPattern> {
        self.editor.as_ref()?.visible_preview()
    }

    pub fn show(&mut self, context: &Context, plan: &SiteLayout) -> Option<RackRequest> {
        let editor = self.editor.as_mut()?;
        match editor.show(context, plan, &self.patterns, self.pending.is_some())? {
            RackEditorAction::Request(operation) => self.begin(operation),
            RackEditorAction::Close => {
                self.editor = None;
                None
            }
        }
    }
}

struct RackEditor {
    zone_id: String,
    form: RackForm,
    preview: Option<RackPattern>,
    error: Option<String>,
}

enum RackEditorAction {
    Request(RackOperation),
    Close,
}

impl RackEditor {
    fn new(zone_id: &str, saved: Option<&RackPattern>) -> Self {
        Self {
            zone_id: zone_id.to_owned(),
            form: RackForm::new(saved.map(|pattern| &pattern.parameters)),
            preview: None,
            error: None,
        }
    }

    fn visible_preview(&self) -> Option<&RackPattern> {
        let preview = self.preview.as_ref()?;
        (self.form.parameters().ok().as_ref() == Some(&preview.parameters)).then_some(preview)
    }

    fn show(
        &mut self,
        context: &Context,
        plan: &SiteLayout,
        patterns: &[RackPattern],
        pending: bool,
    ) -> Option<RackEditorAction> {
        let mut action = None;
        egui::Window::new("Implantation des racks")
            .default_width(345.0)
            .default_pos(egui::pos2(32.0, 170.0))
            .collapsible(false)
            .show(context, |ui| {
                ui.add_enabled_ui(!pending, |ui| {
                    let mut zone = self.zone_id.clone();
                    egui::ComboBox::from_id_salt("rack-zone")
                        .selected_text(&zone)
                        .show_ui(ui, |ui| {
                            for candidate in &plan.elements {
                                if candidate.kind == LayoutKind::RackArea {
                                    ui.selectable_value(
                                        &mut zone,
                                        candidate.id.clone(),
                                        &candidate.id,
                                    );
                                }
                            }
                        });
                    let saved = patterns.iter().find(|pattern| pattern.zone_id == zone);
                    if zone != self.zone_id {
                        *self = Self::new(&zone, saved);
                    }
                    ui.separator();
                    egui::ScrollArea::vertical()
                        .max_height(280.0)
                        .show(ui, |ui| {
                            self.form.show(ui);
                        });
                    if let Some(preview) = self.visible_preview() {
                        ui.label(format!("Aperçu de {} travée(s)", preview.bays.len()));
                    }
                    ui.horizontal_wrapped(|ui| {
                        let preview = ui.button("Prévisualiser").clicked();
                        let save = ui.button("Enregistrer les racks").clicked();
                        if preview || save {
                            self.preview = None;
                            match self.form.parameters() {
                                Ok(parameters) => {
                                    let operation = if preview {
                                        RackOperation::Preview(self.zone_id.clone(), parameters)
                                    } else {
                                        RackOperation::Save(self.zone_id.clone(), parameters)
                                    };
                                    action = Some(RackEditorAction::Request(operation));
                                }
                                Err(error) => self.error = Some(error),
                            }
                        }
                        if saved.is_some() && ui.button("Retirer les racks").clicked() {
                            action = Some(RackEditorAction::Request(RackOperation::Remove(
                                self.zone_id.clone(),
                            )));
                        }
                        if ui.button("Fermer").clicked() {
                            action = Some(RackEditorAction::Close);
                        }
                    });
                });
                if pending {
                    ui.label("Calcul des racks…");
                }
                if let Some(error) = &self.error {
                    ui.colored_label(egui::Color32::from_rgb(255, 180, 171), error);
                }
            });
        action
    }
}

struct RackForm {
    orientation: RackOrientation,
    rows: String,
    bays: String,
    bay_length: String,
    bay_depth: String,
    bay_gap: String,
    row_gap: String,
    offset_x: String,
    offset_y: String,
    reserve: String,
}

impl RackForm {
    fn new(parameters: Option<&RackParameters>) -> Self {
        Self {
            orientation: parameters.map_or(RackOrientation::X, |value| value.orientation),
            rows: parameters.map_or_else(String::new, |value| value.rows.to_string()),
            bays: parameters.map_or_else(String::new, |value| value.bays_per_row.to_string()),
            bay_length: parameters.map_or_else(String::new, |value| value.bay_length_m.to_string()),
            bay_depth: parameters.map_or_else(String::new, |value| value.bay_depth_m.to_string()),
            bay_gap: parameters.map_or_else(String::new, |value| value.bay_gap_m.to_string()),
            row_gap: parameters.map_or_else(String::new, |value| value.row_gap_m.to_string()),
            offset_x: parameters.map_or_else(String::new, |value| value.offset_x_m.to_string()),
            offset_y: parameters.map_or_else(String::new, |value| value.offset_y_m.to_string()),
            reserve: parameters.map_or_else(String::new, |value| {
                value
                    .level_heights_m
                    .iter()
                    .skip(1)
                    .map(ToString::to_string)
                    .collect::<Vec<_>>()
                    .join(" ")
            }),
        }
    }

    fn parameters(&self) -> Result<RackParameters, String> {
        fn count(value: &str, field: &str) -> Result<u32, String> {
            value
                .trim()
                .parse()
                .map_err(|_| format!("Saisis un nombre entier pour {field}."))
        }

        fn meters(value: &str, field: &str) -> Result<f64, String> {
            value
                .trim()
                .replace(',', ".")
                .parse::<f64>()
                .ok()
                .filter(|number| number.is_finite())
                .ok_or_else(|| format!("Saisis une valeur en mètres pour {field}."))
        }

        let mut level_heights_m = vec![0.0];
        for value in self.reserve.split_whitespace() {
            level_heights_m.push(meters(value, "les hauteurs de réserve")?);
        }
        Ok(RackParameters {
            orientation: self.orientation,
            rows: count(&self.rows, "les rangées")?,
            bays_per_row: count(&self.bays, "les travées")?,
            bay_length_m: meters(&self.bay_length, "la longueur de travée")?,
            bay_depth_m: meters(&self.bay_depth, "la profondeur de travée")?,
            bay_gap_m: meters(&self.bay_gap, "l’écart entre travées")?,
            row_gap_m: meters(&self.row_gap, "l’écart entre rangées")?,
            offset_x_m: meters(&self.offset_x, "le décalage X")?,
            offset_y_m: meters(&self.offset_y, "le décalage Y")?,
            level_heights_m,
        })
    }

    fn show(&mut self, ui: &mut Ui) {
        ui.horizontal(|ui| {
            ui.label("Orientation des travées");
            ui.selectable_value(&mut self.orientation, RackOrientation::X, "X");
            ui.selectable_value(&mut self.orientation, RackOrientation::Y, "Y");
        });
        egui::Grid::new("rack-inputs")
            .num_columns(2)
            .show(ui, |ui| {
                field(ui, "Rangées", &mut self.rows);
                field(ui, "Travées par rangée", &mut self.bays);
                field(ui, "Longueur de travée (m)", &mut self.bay_length);
                field(ui, "Profondeur de travée (m)", &mut self.bay_depth);
                field(ui, "Écart entre travées (m)", &mut self.bay_gap);
                field(ui, "Écart entre rangées (m)", &mut self.row_gap);
                field(ui, "Décalage X (m)", &mut self.offset_x);
                field(ui, "Décalage Y (m)", &mut self.offset_y);
                field(ui, "Hauteurs de réserve (m)", &mut self.reserve);
            });
        ui.label("N0 est à 0 m. Sépare les hauteurs de réserve par des espaces.");
    }
}

fn field(ui: &mut Ui, label: &str, value: &mut String) {
    let response = ui.label(label);
    ui.add(egui::TextEdit::singleline(value).desired_width(100.0))
        .labelled_by(response.id);
    ui.end_row();
}

#[cfg(test)]
mod tests {
    use super::*;

    fn pattern() -> RackPattern {
        serde_json::from_str(
            r#"{
                "site_id":"site-a","zone_id":"stock",
                "parameters":{
                    "orientation":"x","rows":2,"bays_per_row":3,
                    "bay_length_m":2.0,"bay_depth_m":1.0,"bay_gap_m":0.5,
                    "row_gap_m":2.0,"offset_x_m":1.0,"offset_y_m":0.5,
                    "level_heights_m":[0.0,1.4,2.8]
                },
                "bays":[]
            }"#,
        )
        .unwrap()
    }

    #[test]
    fn old_result_does_not_replace_data_after_switching_sites_and_back() {
        let mut racks = RackWorkspace::default();
        racks.select_site(Some("site-a"));
        let old = racks.begin(RackOperation::List).unwrap().sequence;
        racks.select_site(Some("site-b"));
        racks.select_site(Some("site-a"));
        let current = racks.begin(RackOperation::List).unwrap().sequence;
        racks.receive(old, Ok(RackResult::Saved(pattern())));
        assert!(racks.patterns.is_empty());
        assert_eq!(racks.pending, Some(current));
    }

    #[test]
    fn preview_is_hidden_when_the_form_changes() {
        let saved = pattern();
        let mut editor = RackEditor::new("stock", Some(&saved));
        editor.preview = Some(saved);
        assert!(editor.visible_preview().is_some());
        editor.form.rows = "3".into();
        assert!(editor.visible_preview().is_none());
    }

    #[test]
    fn preview_error_keeps_entered_values() {
        let mut racks = RackWorkspace::default();
        racks.select_site(Some("site-a"));
        let mut editor = RackEditor::new("stock", Some(&pattern()));
        editor.form.bay_length = "2,75".into();
        let parameters = editor.form.parameters().unwrap();
        assert_eq!(parameters.bay_length_m, 2.75);
        racks.editor = Some(editor);
        let query = racks
            .begin(RackOperation::Preview("stock".into(), parameters))
            .unwrap();
        racks.receive(query.sequence, Err("La zone est trop petite.".into()));
        let editor = racks.editor.unwrap();
        assert_eq!(editor.form.bay_length, "2,75");
        assert!(editor.error.is_some());
    }
}
