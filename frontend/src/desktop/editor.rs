use eframe::egui::{self, Context, DragValue, Ui};

use crate::domain::{SiteDefinition, SiteDimensions};
use crate::transport::SiteCommand;

pub struct SiteEditor {
    site: SiteDefinition,
    is_new: bool,
    saving: bool,
    error: Option<String>,
    cancelled: bool,
}

impl SiteEditor {
    pub fn create() -> Self {
        Self {
            is_new: true,
            ..Self::edit(SiteDefinition {
                id: String::new(),
                name: String::new(),
                dimensions: SiteDimensions {
                    length_m: 0.0,
                    width_m: 0.0,
                    height_m: 0.0,
                },
            })
        }
    }

    pub fn edit(site: SiteDefinition) -> Self {
        Self {
            site,
            is_new: false,
            saving: false,
            error: None,
            cancelled: false,
        }
    }

    pub fn show_failure(&mut self, error: String) {
        self.saving = false;
        self.error = Some(error);
    }

    pub fn cancelled(&self) -> bool {
        self.cancelled
    }

    pub fn show(&mut self, context: &Context) -> Option<SiteCommand> {
        let title = if self.is_new {
            "Créer un site"
        } else {
            "Modifier le site"
        };
        let mut result = None;
        egui::Window::new(title)
            .collapsible(false)
            .resizable(false)
            .show(context, |ui| {
                ui.add_enabled_ui(!self.saving, |ui| {
                    ui.label("Identifiant (minuscules, chiffres et tirets)");
                    ui.add_enabled(self.is_new, egui::TextEdit::singleline(&mut self.site.id));
                    ui.label("Nom du site");
                    ui.text_edit_singleline(&mut self.site.name);
                    ui.add_space(8.0);
                    dimension(ui, "Longueur", &mut self.site.dimensions.length_m);
                    dimension(ui, "Largeur", &mut self.site.dimensions.width_m);
                    dimension(ui, "Hauteur", &mut self.site.dimensions.height_m);
                    ui.add_space(8.0);
                    ui.horizontal(|ui| {
                        if ui.button("Enregistrer").clicked() {
                            self.saving = true;
                            self.error = None;
                            result = Some(if self.is_new {
                                SiteCommand::Create(self.site.clone())
                            } else {
                                SiteCommand::Update(self.site.clone())
                            });
                        }
                        if ui.button("Annuler").clicked() {
                            self.cancelled = true;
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
        result
    }
}

fn dimension(ui: &mut Ui, label: &str, value: &mut f64) {
    ui.horizontal(|ui| {
        ui.label(label);
        ui.add(DragValue::new(value).speed(0.2).suffix(" m"));
    });
}
