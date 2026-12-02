use eframe::egui::{self, Context, DragValue, Ui};

use crate::layout::{LayoutElement, LayoutKind, SiteLayout};

const KINDS: [LayoutKind; 5] = [
    LayoutKind::Receiving,
    LayoutKind::Dispatch,
    LayoutKind::RackArea,
    LayoutKind::Obstacle,
    LayoutKind::Wrapping,
];

pub struct LayoutEditor {
    pub draft: SiteLayout,
    pub saving: bool,
    pub error: Option<String>,
}

pub enum LayoutAction {
    Save(SiteLayout),
    Cancel,
}

impl LayoutEditor {
    pub fn new(layout: SiteLayout) -> Self {
        Self {
            draft: layout,
            saving: false,
            error: None,
        }
    }

    pub fn fail(&mut self, message: String) {
        self.saving = false;
        self.error = Some(message);
    }

    pub fn show(&mut self, context: &Context) -> Option<LayoutAction> {
        let mut action = None;
        egui::Window::new(format!("Plan de {}", self.draft.site_id))
            .id(egui::Id::unique("layout_editor"))
            .default_width(430.0)
            .collapsible(false)
            .show(context, |ui| {
                ui.add_enabled_ui(!self.saving, |ui| {
                    if ui.button("Ajouter une zone").clicked() {
                        self.add_zone();
                    }
                    self.show_zones(ui);
                    ui.separator();
                    ui.horizontal(|ui| {
                        if ui.button("Enregistrer le plan").clicked() {
                            self.saving = true;
                            self.error = None;
                            action = Some(LayoutAction::Save(self.draft.clone()));
                        }
                        if ui.button("Annuler").clicked() {
                            action = Some(LayoutAction::Cancel);
                        }
                    });
                });
                if self.saving {
                    ui.label("Enregistrement…");
                }
                if let Some(error) = &self.error {
                    ui.colored_label(egui::Color32::from_rgb(255, 180, 171), error);
                }
            });
        action
    }

    fn add_zone(&mut self) {
        let mut sequence = 1;
        let mut id = format!("zone-{sequence}");
        while self.draft.elements.iter().any(|zone| zone.id == id) {
            sequence += 1;
            id = format!("zone-{sequence}");
        }
        self.draft.elements.push(LayoutElement {
            id,
            kind: LayoutKind::Receiving,
            x_m: 0.0,
            y_m: 0.0,
            length_m: 1.0,
            width_m: 1.0,
        });
    }

    fn show_zones(&mut self, ui: &mut Ui) {
        let mut removed = None;
        egui::ScrollArea::vertical()
            .max_height(380.0)
            .show(ui, |ui| {
                for (index, zone) in self.draft.elements.iter_mut().enumerate() {
                    ui.push_id(index, |ui| {
                        egui::CollapsingHeader::new(&zone.id)
                            .id_salt("zone")
                            .default_open(true)
                            .show(ui, |ui| {
                                ui.label("Identifiant de la zone");
                                ui.text_edit_singleline(&mut zone.id);
                                egui::ComboBox::from_id_salt("kind")
                                    .selected_text(zone.kind.label())
                                    .show_ui(ui, |ui| {
                                        for kind in KINDS {
                                            ui.selectable_value(&mut zone.kind, kind, kind.label());
                                        }
                                    });
                                coordinate(ui, "X", &mut zone.x_m);
                                coordinate(ui, "Y", &mut zone.y_m);
                                coordinate(ui, "Longueur", &mut zone.length_m);
                                coordinate(ui, "Largeur", &mut zone.width_m);
                                if ui.button("Retirer la zone").clicked() {
                                    removed = Some(index);
                                }
                            });
                    });
                }
            });
        if let Some(index) = removed {
            self.draft.elements.remove(index);
        }
    }
}

fn coordinate(ui: &mut Ui, label: &str, value: &mut f64) {
    ui.horizontal(|ui| {
        ui.label(label);
        ui.add(DragValue::new(value).speed(0.1).suffix(" m"));
    });
}
