#[cfg(test)]
mod tests {
    use super::*;

    fn report(site_id: &str) -> ValidationReport {
        serde_json::from_value(serde_json::json!({
            "schema_version": "1",
            "site_id": site_id,
            "diagnostics": [{
                "code": "overlapping_zones",
                "severity": "error",
                "message": "Deux zones se recouvrent.",
                "references": [{"kind": "zone", "id": "reception"}]
            }]
        }))
        .unwrap()
    }

    #[test]
    fn reads_a_typed_diagnostic() {
        let report = report("site-a");
        let diagnostic = &report.diagnostics[0];
        assert_eq!(diagnostic.severity, Severity::Error);
        assert_eq!(diagnostic.references[0].kind.label(), "Zone");
        assert_eq!(diagnostic.references[0].id, "reception");
    }

    #[test]
    fn an_old_response_cannot_reappear_after_changing_site_and_returning() {
        let mut workspace = ValidationWorkspace::default();
        let old = workspace.begin("site-a");
        workspace.select_site(Some("site-b"));
        let new = workspace.begin("site-a");
        workspace.receive(old.sequence, Ok(report("site-a")));
        assert!(matches!(
            workspace.active.as_ref().unwrap().state,
            ReportState::Loading
        ));
        workspace.receive(new.sequence, Ok(report("site-a")));
        assert!(matches!(
            workspace.active.unwrap().state,
            ReportState::Ready(_)
        ));
    }

    #[test]
    fn closing_the_window_discards_its_response() {
        let mut workspace = ValidationWorkspace::default();
        let old = workspace.begin("site-a");
        workspace.close();
        workspace.receive(old.sequence, Ok(report("site-a")));
        assert!(workspace.active.is_none());
    }
}
use eframe::egui::{self, Color32, Context, Ui};

use crate::validation::{Severity, ValidationReport};

#[derive(Clone)]
pub struct ValidationRequest {
    pub sequence: u64,
    pub site_id: String,
}

enum ReportState {
    Loading,
    Ready(ValidationReport),
    Failed(String),
}

struct ReportWindow {
    request: ValidationRequest,
    state: ReportState,
}

#[derive(Default)]
pub struct ValidationWorkspace {
    next: u64,
    active: Option<ReportWindow>,
}

impl ValidationWorkspace {
    pub fn begin(&mut self, site_id: &str) -> ValidationRequest {
        self.next += 1;
        let request = ValidationRequest {
            sequence: self.next,
            site_id: site_id.to_owned(),
        };
        self.active = Some(ReportWindow {
            request: request.clone(),
            state: ReportState::Loading,
        });
        request
    }

    pub fn select_site(&mut self, site_id: Option<&str>) {
        if self
            .active
            .as_ref()
            .is_some_and(|window| Some(window.request.site_id.as_str()) != site_id)
        {
            self.close();
        }
    }

    pub fn is_open(&self) -> bool {
        self.active.is_some()
    }

    pub fn close(&mut self) {
        self.active = None;
    }

    pub fn receive(&mut self, sequence: u64, result: Result<ValidationReport, String>) {
        let Some(window) = &mut self.active else {
            return;
        };
        if window.request.sequence != sequence || !matches!(window.state, ReportState::Loading) {
            return;
        }
        window.state = match result {
            Ok(report) if report.site_id == window.request.site_id => ReportState::Ready(report),
            Ok(_) => ReportState::Failed("Le rapport reçu concerne un autre site.".to_owned()),
            Err(error) => ReportState::Failed(error),
        };
    }

    pub fn show(&mut self, context: &Context) {
        let Some(window) = &mut self.active else {
            return;
        };
        let mut open = true;
        let mut close = false;
        egui::Window::new("Vérification du plan")
            .open(&mut open)
            .collapsible(false)
            .default_width(430.0)
            .show(context, |ui| {
                ui.label(&window.request.site_id);
                ui.separator();
                match &window.state {
                    ReportState::Loading => {
                        ui.label("Analyse de la géométrie…");
                    }
                    ReportState::Ready(report) => show_diagnostics(ui, report),
                    ReportState::Failed(error) => {
                        ui.colored_label(Color32::LIGHT_RED, error);
                    }
                }
                ui.separator();
                close = ui.button("Fermer").clicked();
            });
        if !open || close {
            self.close();
        }
    }
}

fn show_diagnostics(ui: &mut Ui, report: &ValidationReport) {
    if report.diagnostics.is_empty() {
        ui.label("Aucune anomalie géométrique détectée.");
        return;
    }
    let errors = report
        .diagnostics
        .iter()
        .filter(|item| item.severity == Severity::Error)
        .count();
    let warnings = report.diagnostics.len() - errors;
    ui.label(format!("{errors} erreur(s) · {warnings} avertissement(s)"));
    egui::ScrollArea::vertical()
        .max_height(280.0)
        .show(ui, |ui| {
            for diagnostic in &report.diagnostics {
                let (category, color) = match diagnostic.severity {
                    Severity::Error => ("Erreur", Color32::LIGHT_RED),
                    Severity::Warning => ("Avertissement", Color32::from_rgb(255, 185, 95)),
                };
                ui.colored_label(color, category);
                ui.label(&diagnostic.message);
                for reference in &diagnostic.references {
                    ui.monospace(format!("{} · {}", reference.kind.label(), reference.id));
                }
                ui.add_space(6.0);
            }
        });
}
