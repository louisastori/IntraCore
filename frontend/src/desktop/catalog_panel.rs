#[cfg(test)]
mod tests {
    use super::*;

    fn profile() -> VehicleProfile {
        serde_json::from_value(serde_json::json!({
            "id": "jungheinrich-ece-225",
            "aliases": ["model-1b-demo"],
            "manufacturer": "Jungheinrich",
            "designation": "ECE 225",
            "variant": "Compartiment L",
            "role": "1B",
            "provisional": true,
            "sources": [{
                "id": "data", "title": "ECE 2", "revision": "05/2025",
                "url": "https://example.org/ece.pdf", "pages": [3], "configuration": "VDI"
            }],
            "nominal": {"wheelbase_m": {"value": 2.57, "source_id": "data"}},
            "laden": {},
            "unladen": {}
        }))
        .unwrap()
    }

    #[test]
    fn deserializes_a_sourced_measurement_and_an_absent_overhang() {
        let vehicle = profile();
        assert!(vehicle.provisional);
        assert_eq!(vehicle.nominal.wheelbase_m.unwrap().value, 2.57);
        assert!(vehicle.nominal.front_overhang_m.is_none());
    }

    #[test]
    fn handles_a_missing_model_and_discards_an_earlier_response() {
        let mut catalog = CatalogWorkspace::default();
        let first = catalog.begin(CatalogOperation::List);
        let second = catalog.begin(CatalogOperation::Model("unknown".to_owned()));
        catalog.receive(
            second.sequence,
            Err("Fiche du chariot indisponible.".into()),
        );
        catalog.receive(first.sequence, Ok(vec![profile()]));
        assert!(
            matches!(catalog.state, Some(CatalogState::Failed(ref error)) if error.contains("indisponible"))
        );
        catalog.close();
        assert!(!catalog.is_open());
    }
}
use eframe::egui::{self, Color32, Context, Ui};

use crate::vehicle_catalog::{Measurement, VehicleProfile};

pub enum CatalogOperation {
    List,
    Model(String),
}

pub struct CatalogRequest {
    pub sequence: u64,
    pub operation: CatalogOperation,
}

enum CatalogState {
    Loading,
    Ready {
        profiles: Vec<VehicleProfile>,
        selected: usize,
    },
    Failed(String),
}

#[derive(Default)]
pub struct CatalogWorkspace {
    sequence: u64,
    state: Option<CatalogState>,
}

impl CatalogWorkspace {
    pub fn begin(&mut self, operation: CatalogOperation) -> CatalogRequest {
        self.sequence += 1;
        self.state = Some(CatalogState::Loading);
        CatalogRequest {
            sequence: self.sequence,
            operation,
        }
    }

    pub fn receive(&mut self, sequence: u64, result: Result<Vec<VehicleProfile>, String>) {
        if self.sequence != sequence || !matches!(self.state, Some(CatalogState::Loading)) {
            return;
        }
        self.state = Some(match result {
            Ok(profiles) => CatalogState::Ready {
                profiles,
                selected: 0,
            },
            Err(error) => CatalogState::Failed(error),
        });
    }

    pub fn is_open(&self) -> bool {
        self.state.is_some()
    }

    pub fn close(&mut self) {
        self.state = None;
    }

    pub fn show(&mut self, context: &Context) {
        let Some(state) = &mut self.state else { return };
        let mut open = true;
        let mut close = false;
        egui::Window::new("Catalogue des chariots")
            .open(&mut open)
            .collapsible(false)
            .default_width(510.0)
            .show(context, |ui| {
                match state {
                    CatalogState::Loading => {
                        ui.label("Chargement des fiches…");
                    }
                    CatalogState::Failed(error) => {
                        ui.colored_label(Color32::LIGHT_RED, error);
                    }
                    CatalogState::Ready { profiles, selected } => {
                        if profiles.len() > 1 {
                            ui.horizontal_wrapped(|ui| {
                                for (index, profile) in profiles.iter().enumerate() {
                                    ui.push_id(&profile.id, |ui| {
                                        ui.selectable_value(selected, index, &profile.designation);
                                    });
                                }
                            });
                            ui.separator();
                        }
                        if let Some(profile) = profiles.get(*selected) {
                            egui::ScrollArea::vertical()
                                .max_height(350.0)
                                .show(ui, |ui| show_profile(ui, profile));
                        } else {
                            ui.label("Aucune fiche disponible.");
                        }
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

fn show_profile(ui: &mut Ui, profile: &VehicleProfile) {
    ui.heading(format!("{} {}", profile.manufacturer, profile.designation));
    ui.label(&profile.variant);
    ui.label(format!("Rôle dans la simulation {}", profile.role.code()));
    if profile.provisional {
        ui.colored_label(Color32::from_rgb(255, 185, 95), "Référence provisoire");
    }
    ui.separator();
    let nominal = &profile.nominal;
    let measurements = [
        ("Longueur totale", &nominal.length_m, "m"),
        ("Largeur", &nominal.width_m, "m"),
        ("Empattement", &nominal.wheelbase_m, "m"),
        ("Rayon de braquage nominal", &nominal.turning_radius_m, "m"),
        ("Porte-à-faux avant", &nominal.front_overhang_m, "m"),
        ("Porte-à-faux arrière", &nominal.rear_overhang_m, "m"),
        ("Hauteur de levée", &nominal.lift_height_m, "m"),
        ("Capacité nominale", &nominal.capacity_kg, "kg"),
        ("Masse de service", &nominal.mass_kg, "kg"),
        ("Vitesse en charge", &profile.laden.speed_m_s, "m/s"),
        ("Vitesse à vide", &profile.unladen.speed_m_s, "m/s"),
        (
            "Rayon de braquage en charge",
            &profile.laden.turning_radius_m,
            "m",
        ),
        (
            "Rayon de braquage à vide",
            &profile.unladen.turning_radius_m,
            "m",
        ),
    ];
    egui::Grid::new(("vehicle-measurements", &profile.id))
        .num_columns(2)
        .show(ui, |ui| {
            for (label, measure, unit) in measurements {
                ui.label(label);
                show_measurement(ui, profile, measure.as_ref(), unit);
                ui.end_row();
            }
        });
    ui.separator();
    for (index, source) in profile.sources.iter().enumerate() {
        let pages = source
            .pages
            .iter()
            .map(u32::to_string)
            .collect::<Vec<_>>()
            .join(", ");
        ui.hyperlink_to(
            format!(
                "{} · {} · p. {} · [{}]",
                source.title,
                source.revision,
                pages,
                index + 1
            ),
            &source.url,
        );
        ui.label(&source.configuration);
    }
}

fn show_measurement(
    ui: &mut Ui,
    profile: &VehicleProfile,
    measure: Option<&Measurement>,
    unit: &str,
) {
    if let Some(measure) = measure {
        let source = profile
            .sources
            .iter()
            .position(|source| source.id == measure.source_id);
        let reference = source.map_or(String::new(), |index| format!(" [{}]", index + 1));
        ui.label(format!("{:.3} {unit}{reference}", measure.value));
    } else {
        ui.weak("À préciser");
    }
}
