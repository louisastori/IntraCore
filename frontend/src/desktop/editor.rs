use std::sync::atomic::{AtomicU64, Ordering};
use std::time::{SystemTime, UNIX_EPOCH};

use eframe::egui::{self, Context, DragValue, Ui};

use crate::domain::{SiteDefinition, SiteDimensions};
use crate::guided_site::{GuidedSitePreview, GuidedSiteRequest, SiteTemplate};
use crate::transport::SiteCommand;

use super::{form, view};

pub enum SiteEditAction {
    Save(SiteCommand),
    Preview(GuidedSiteRequest),
    Create(GuidedSiteRequest),
}

enum Mode {
    Create(GuidedDraft),
    Edit(SiteDefinition),
}

pub struct SiteEditor {
    mode: Mode,
    busy: bool,
    error: Option<String>,
    cancelled: bool,
}

struct GuidedDraft {
    key: String,
    name: String,
    length: String,
    width: String,
    height: String,
    template: SiteTemplate,
    preview: Option<Box<GuidedSitePreview>>,
}

impl GuidedDraft {
    fn new() -> Self {
        Self {
            key: creation_key(),
            name: String::new(),
            length: String::new(),
            width: String::new(),
            height: String::new(),
            template: SiteTemplate::Warehouse,
            preview: None,
        }
    }

    fn request(&self) -> Result<GuidedSiteRequest, String> {
        let name = self.name.trim();
        if name.is_empty() {
            return Err("Indique le nom du site.".to_owned());
        }
        let positive_meters = |value, field| {
            let meters = form::meters(value, field)?;
            if meters <= 0.0 {
                return Err(format!("La {field} doit être supérieure à zéro."));
            }
            Ok(meters)
        };
        Ok(GuidedSiteRequest {
            creation_key: self.key.clone(),
            name: name.to_owned(),
            dimensions: SiteDimensions {
                length_m: positive_meters(&self.length, "longueur")?,
                width_m: positive_meters(&self.width, "largeur")?,
                height_m: positive_meters(&self.height, "hauteur")?,
            },
            template: self.template,
        })
    }

    fn form(&mut self, ui: &mut Ui) -> bool {
        let changed = egui::Grid::new("guided_site_fields")
            .spacing([18.0, 7.0])
            .show(ui, |ui| {
                let label = ui.label("Nom du site");
                let name = ui
                    .add(egui::TextEdit::singleline(&mut self.name).desired_width(230.0))
                    .labelled_by(label.id)
                    .changed();
                ui.end_row();
                let length = form::field(ui, "Longueur (m)", &mut self.length);
                let width = form::field(ui, "Largeur (m)", &mut self.width);
                let height = form::field(ui, "Hauteur (m)", &mut self.height);
                name || length || width || height
            })
            .inner;
        ui.add_space(8.0);
        let old_template = self.template;
        ui.horizontal(|ui| {
            ui.radio_value(&mut self.template, SiteTemplate::Warehouse, "Plan type");
            ui.radio_value(&mut self.template, SiteTemplate::Blank, "Plan vierge");
        });
        if changed || self.template != old_template {
            self.key = creation_key();
            self.preview = None;
            return true;
        }
        false
    }
}

fn creation_key() -> String {
    static NEXT: AtomicU64 = AtomicU64::new(0);
    let epoch_ns = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap_or_default()
        .as_nanos();
    format!(
        "{epoch_ns:032x}{:08x}{:016x}",
        std::process::id(),
        NEXT.fetch_add(1, Ordering::Relaxed)
    )
}

impl SiteEditor {
    pub fn create() -> Self {
        Self::new(Mode::Create(GuidedDraft::new()))
    }

    pub fn edit(site: SiteDefinition) -> Self {
        Self::new(Mode::Edit(site))
    }

    fn new(mode: Mode) -> Self {
        Self {
            mode,
            busy: false,
            error: None,
            cancelled: false,
        }
    }

    pub fn show_failure(&mut self, error: String) {
        self.busy = false;
        self.error = Some(error);
    }

    pub fn show_preview(&mut self, key: &str, result: Result<Box<GuidedSitePreview>, String>) {
        if let Mode::Create(draft) = &mut self.mode
            && draft.key == key
        {
            self.busy = false;
            match result {
                Ok(preview) => draft.preview = Some(preview),
                Err(error) => self.error = Some(error),
            }
        }
    }

    pub fn cancelled(&self) -> bool {
        self.cancelled
    }

    pub fn show(&mut self, context: &Context) -> Option<SiteEditAction> {
        let title = match self.mode {
            Mode::Create(_) => "Créer un site",
            Mode::Edit(_) => "Modifier le site",
        };
        let mut action = None;
        egui::Window::new(title)
            .collapsible(false)
            .default_width(510.0)
            .min_width(400.0)
            .show(context, |ui| {
                ui.add_enabled_ui(!self.busy, |ui| match &mut self.mode {
                    Mode::Create(draft) => {
                        if draft.form(ui) {
                            self.error = None;
                        }
                        if let Some(preview) = &draft.preview {
                            view::guided_preview(ui, preview);
                        }
                        ui.add_space(8.0);
                        ui.horizontal(|ui| {
                            let preview = ui.button("Aperçu").clicked();
                            let ready =
                                draft.template == SiteTemplate::Blank || draft.preview.is_some();
                            let create = ui
                                .add_enabled(ready, egui::Button::new("Créer le site"))
                                .clicked();
                            if preview || create {
                                match draft.request() {
                                    Ok(request) => {
                                        self.error = None;
                                        action = Some(if create {
                                            SiteEditAction::Create(request)
                                        } else {
                                            SiteEditAction::Preview(request)
                                        });
                                    }
                                    Err(error) => self.error = Some(error),
                                }
                            }
                            if ui.button("Annuler").clicked() {
                                self.cancelled = true;
                            }
                        });
                    }
                    Mode::Edit(site) => {
                        let name = ui.label("Nom du site");
                        ui.text_edit_singleline(&mut site.name).labelled_by(name.id);
                        ui.add_space(8.0);
                        dimension(ui, "Longueur", &mut site.dimensions.length_m);
                        dimension(ui, "Largeur", &mut site.dimensions.width_m);
                        dimension(ui, "Hauteur", &mut site.dimensions.height_m);
                        ui.add_space(8.0);
                        ui.horizontal(|ui| {
                            if ui.button("Enregistrer").clicked() {
                                self.error = None;
                                action =
                                    Some(SiteEditAction::Save(SiteCommand::Update(site.clone())));
                            }
                            if ui.button("Annuler").clicked() {
                                self.cancelled = true;
                            }
                        });
                    }
                });
                if self.busy {
                    ui.label("Opération en cours…");
                }
                if let Some(error) = &self.error {
                    ui.colored_label(egui::Color32::from_rgb(255, 180, 171), error);
                }
            });
        self.busy |= action.is_some();
        action
    }
}

fn dimension(ui: &mut Ui, label: &str, value: &mut f64) {
    ui.horizontal(|ui| {
        let name = ui.label(label);
        ui.add(DragValue::new(value).speed(0.2).suffix(" m"))
            .labelled_by(name.id);
    });
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn guided_draft_accepts_french_decimals_and_reuses_its_key_on_retry() {
        let mut draft = GuidedDraft::new();
        draft.name = " Entrepôt Nord ".into();
        draft.length = "40,5".into();
        draft.width = "25".into();
        draft.height = "8".into();
        let request = draft.request().unwrap();
        assert_eq!(request.name, "Entrepôt Nord");
        assert_eq!(request.dimensions.length_m, 40.5);
        assert_eq!(request.creation_key, draft.request().unwrap().creation_key);
        assert_ne!(request.creation_key, GuidedDraft::new().key);
    }
}
