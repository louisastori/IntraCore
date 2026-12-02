#[cfg(test)]
mod tests {
    use super::*;

    fn network(site_id: &str) -> AisleNetwork {
        serde_json::from_value(serde_json::json!({
            "schema_version": "1",
            "site_id": site_id,
            "aisles": [],
            "junctions": []
        }))
        .unwrap()
    }

    #[test]
    fn previous_response_is_ignored_after_returning_to_the_same_site() {
        let mut workspace = AisleWorkspace::default();
        workspace.select_site(Some("site-a"));
        let previous = workspace.begin(AisleOperation::Load).unwrap();
        workspace.select_site(Some("site-b"));
        workspace.select_site(Some("site-a"));
        let current = workspace.begin(AisleOperation::Load).unwrap();
        workspace.receive(previous.sequence, Ok(network("site-a")));
        assert!(workspace.saved.is_none());
        workspace.receive(current.sequence, Ok(network("site-a")));
        assert!(workspace.saved.is_some());
    }

    #[test]
    fn a_delayed_preview_cannot_replace_the_current_draft() {
        let mut workspace = AisleWorkspace::default();
        workspace.select_site(Some("site-a"));
        let initial = workspace.begin(AisleOperation::Load).unwrap();
        workspace.receive(initial.sequence, Ok(network("site-a")));
        workspace.open();
        let requested = workspace.editor.as_ref().unwrap().plan();
        let request = workspace
            .begin(AisleOperation::Preview(requested.unwrap()))
            .unwrap();
        let editor = workspace.editor.as_mut().unwrap();
        editor.add_aisle();
        editor.changed();
        workspace.receive(request.sequence, Ok(network("site-a")));
        assert!(workspace.editor.as_ref().unwrap().preview.is_none());

        let editor = workspace.editor.as_mut().unwrap();
        editor.preview = Some(network("site-a"));
        editor.changed();
        assert!(editor.preview.is_none());
    }
}
use eframe::egui::{self, Context, Ui};

use crate::aisles::{AisleDefinition, AisleKind, AisleNetwork, AislePlan, Point};
use crate::domain::SchemaVersion;

use super::form::{field, meters};

pub enum AisleOperation {
    Load,
    Preview(AislePlan),
    Save(AislePlan),
}

pub struct AisleRequest {
    pub sequence: u64,
    pub site_id: String,
    pub operation: AisleOperation,
}

enum Pending {
    Load,
    Preview(u64),
    Save,
}

#[derive(Default)]
pub struct AisleWorkspace {
    site_id: Option<String>,
    sequence: u64,
    pending: Option<(u64, Pending)>,
    pub saved: Option<AisleNetwork>,
    editor: Option<AisleEditor>,
    pub error: Option<String>,
}

impl AisleWorkspace {
    pub fn select_site(&mut self, site_id: Option<&str>) {
        if self.site_id.as_deref() != site_id {
            self.site_id = site_id.map(str::to_owned);
            self.pending = None;
            self.saved = None;
            self.editor = None;
            self.error = None;
        }
    }

    pub fn begin(&mut self, operation: AisleOperation) -> Option<AisleRequest> {
        let site_id = self.site_id.clone()?;
        let pending = match &operation {
            AisleOperation::Load => Pending::Load,
            AisleOperation::Preview(_) => Pending::Preview(self.editor.as_ref()?.revision),
            AisleOperation::Save(_) => Pending::Save,
        };
        self.sequence += 1;
        self.pending = Some((self.sequence, pending));
        self.error = None;
        if let Some(editor) = &mut self.editor {
            editor.error = None;
        }
        Some(AisleRequest {
            sequence: self.sequence,
            site_id,
            operation,
        })
    }

    pub fn receive(&mut self, sequence: u64, result: Result<AisleNetwork, String>) {
        if self
            .pending
            .as_ref()
            .is_none_or(|(current, _)| *current != sequence)
        {
            return;
        }
        let Some((_, pending)) = self.pending.take() else {
            return;
        };
        match result {
            Ok(network) if self.site_id.as_deref() == Some(&network.site_id) => match pending {
                Pending::Load => self.saved = Some(network),
                Pending::Save => {
                    self.saved = Some(network);
                    self.editor = None;
                }
                Pending::Preview(revision) => {
                    if let Some(editor) = &mut self.editor
                        && editor.revision == revision
                    {
                        editor.preview = Some(network);
                    }
                }
            },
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

    pub fn open(&mut self) {
        if let Some(saved) = &self.saved {
            self.editor = Some(AisleEditor::new(saved));
        }
    }

    pub fn busy(&self) -> bool {
        self.pending.is_some() || self.editor.is_some()
    }

    pub fn rendered(&self) -> Option<&AisleNetwork> {
        self.editor
            .as_ref()
            .and_then(|editor| editor.preview.as_ref())
            .or(self.saved.as_ref())
    }

    pub fn show(&mut self, context: &Context) -> Option<AisleRequest> {
        let editor = self.editor.as_mut()?;
        match editor.show(context, self.pending.is_some())? {
            EditorAction::Submit(operation) => self.begin(operation),
            EditorAction::Close => {
                self.editor = None;
                None
            }
        }
    }
}

struct AisleEditor {
    site_id: String,
    aisles: Vec<AisleForm>,
    revision: u64,
    preview: Option<AisleNetwork>,
    error: Option<String>,
}

enum EditorAction {
    Submit(AisleOperation),
    Close,
}

impl AisleEditor {
    fn new(saved: &AisleNetwork) -> Self {
        Self {
            site_id: saved.site_id.clone(),
            aisles: saved
                .aisles
                .iter()
                .map(|aisle| AisleForm::from(&aisle.definition))
                .collect(),
            revision: 0,
            preview: None,
            error: None,
        }
    }

    fn changed(&mut self) {
        self.revision += 1;
        self.preview = None;
        self.error = None;
    }

    fn add_aisle(&mut self) {
        let id = (1..)
            .map(|index| format!("allee-{index}"))
            .find(|id| self.aisles.iter().all(|aisle| aisle.id != *id))
            .expect("a finite draft leaves an available identifier");
        self.aisles.push(AisleForm {
            id,
            kind: AisleKind::Internal,
            start_x: String::new(),
            start_y: String::new(),
            end_x: String::new(),
            end_y: String::new(),
            width: String::new(),
        });
    }

    fn plan(&self) -> Result<AislePlan, String> {
        Ok(AislePlan {
            schema_version: SchemaVersion::V1,
            site_id: self.site_id.clone(),
            aisles: self
                .aisles
                .iter()
                .map(AisleForm::definition)
                .collect::<Result<_, _>>()?,
        })
    }

    fn show(&mut self, context: &Context, pending: bool) -> Option<EditorAction> {
        let mut action = None;
        egui::Window::new("Allées de circulation")
            .default_width(345.0)
            .default_pos(egui::pos2(32.0, 170.0))
            .collapsible(false)
            .show(context, |ui| {
                ui.add_enabled_ui(!pending, |ui| {
                    ui.label("Indique les deux extrémités de l’axe et la largeur du couloir.");
                    if ui.button("Ajouter une allée").clicked() {
                        self.add_aisle();
                        self.changed();
                    }
                    self.show_aisles(ui);
                    if let Some(preview) = &self.preview {
                        ui.label(format!(
                            "Aperçu de {} allée(s) · {} jonction(s)",
                            preview.aisles.len(),
                            preview.junctions.len()
                        ));
                    }
                    ui.horizontal_wrapped(|ui| {
                        let preview = ui.button("Prévisualiser les allées").clicked();
                        let save = ui.button("Enregistrer les allées").clicked();
                        if preview || save {
                            match self.plan() {
                                Ok(plan) => {
                                    action = Some(EditorAction::Submit(if preview {
                                        AisleOperation::Preview(plan)
                                    } else {
                                        AisleOperation::Save(plan)
                                    }));
                                }
                                Err(error) => self.error = Some(error),
                            }
                        }
                        if ui.button("Fermer").clicked() {
                            action = Some(EditorAction::Close);
                        }
                    });
                });
                if pending {
                    ui.label("Calcul des allées…");
                }
                if let Some(error) = &self.error {
                    ui.colored_label(egui::Color32::from_rgb(255, 180, 171), error);
                }
            });
        action
    }

    fn show_aisles(&mut self, ui: &mut Ui) {
        let mut changed = false;
        let mut removed = None;
        egui::ScrollArea::vertical()
            .max_height(280.0)
            .show(ui, |ui| {
                for (index, aisle) in self.aisles.iter_mut().enumerate() {
                    ui.push_id(index, |ui| {
                        egui::CollapsingHeader::new(&aisle.id)
                            .id_salt("aisle")
                            .default_open(index == 0)
                            .show(ui, |ui| {
                                changed |= aisle.show(ui);
                                if ui.button("Retirer l’allée").clicked() {
                                    removed = Some(index);
                                }
                            });
                    });
                }
            });
        if let Some(index) = removed {
            self.aisles.remove(index);
            changed = true;
        }
        if changed {
            self.changed();
        }
    }
}

struct AisleForm {
    id: String,
    kind: AisleKind,
    start_x: String,
    start_y: String,
    end_x: String,
    end_y: String,
    width: String,
}

impl From<&AisleDefinition> for AisleForm {
    fn from(aisle: &AisleDefinition) -> Self {
        Self {
            id: aisle.id.clone(),
            kind: aisle.kind,
            start_x: aisle.start.x_m.to_string(),
            start_y: aisle.start.y_m.to_string(),
            end_x: aisle.end.x_m.to_string(),
            end_y: aisle.end.y_m.to_string(),
            width: aisle.width_m.to_string(),
        }
    }
}

impl AisleForm {
    fn definition(&self) -> Result<AisleDefinition, String> {
        let parse = |value: &str, label: &str| {
            meters(value, label).map_err(|error| format!("{} · {error}", self.id))
        };
        Ok(AisleDefinition {
            id: self.id.trim().to_owned(),
            kind: self.kind,
            start: Point {
                x_m: parse(&self.start_x, "le X de départ")?,
                y_m: parse(&self.start_y, "le Y de départ")?,
            },
            end: Point {
                x_m: parse(&self.end_x, "le X d’arrivée")?,
                y_m: parse(&self.end_y, "le Y d’arrivée")?,
            },
            width_m: parse(&self.width, "la largeur")?,
        })
    }

    fn show(&mut self, ui: &mut Ui) -> bool {
        let previous_kind = self.kind;
        egui::ComboBox::from_id_salt("aisle-kind")
            .selected_text(self.kind.label())
            .show_ui(ui, |ui| {
                for kind in [AisleKind::Internal, AisleKind::Main] {
                    ui.selectable_value(&mut self.kind, kind, kind.label());
                }
            });
        let mut changed = previous_kind != self.kind;
        egui::Grid::new("aisle-inputs")
            .num_columns(2)
            .show(ui, |ui| {
                changed |= field(ui, "Identifiant de l’allée", &mut self.id);
                changed |= field(ui, "X de départ (m)", &mut self.start_x);
                changed |= field(ui, "Y de départ (m)", &mut self.start_y);
                changed |= field(ui, "X d’arrivée (m)", &mut self.end_x);
                changed |= field(ui, "Y d’arrivée (m)", &mut self.end_y);
                changed |= field(ui, "Largeur du couloir (m)", &mut self.width);
            });
        changed
    }
}
