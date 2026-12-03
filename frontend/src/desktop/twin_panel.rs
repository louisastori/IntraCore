use std::collections::HashSet;
use std::time::{Duration, Instant};

use eframe::egui::{
    self, Align2, Color32, FontId, Pos2, Rect, RichText, Sense, Shape, Stroke, StrokeKind, Ui, Vec2,
};

use crate::aisles::AisleKind;
use crate::fleet_telemetry::{TrafficReplay, TrafficScenario, TrafficScenarios};
use crate::layout::LayoutKind;
use crate::orders::{SiteOrders, StoreOrder};
use crate::twin_replay::{ArmSegment, Point3, TwinEvent, TwinReplay};

use super::view::{
    AISLE_FILL, ALERT_RED, CHARGE_TEAL, LOGISTICS_BLUE, LayoutView, MAIN_RED, RACK_GREEN,
    paint_bay, paint_target, paint_wrapping, show_replay_map, vehicle_color,
};

const EMPTY: Color32 = Color32::from_rgb(89, 100, 116);
const OCCUPIED: Color32 = Color32::from_rgb(25, 117, 75);
const RESERVED: Color32 = Color32::from_rgb(255, 166, 88);
const SPEED: u64 = 12;

#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub enum TwinSelection {
    #[default]
    Demo,
    SiteOrder(String),
    Traffic(String),
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum TwinTarget {
    Demo,
    SiteOrder {
        site_id: String,
        order_id: String,
    },
    Traffic {
        site_id: String,
        scenario_id: String,
    },
}

pub enum TwinResult {
    Order(Box<TwinReplay>),
    Traffic(TrafficReplay),
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct TwinOrdersRequest {
    pub sequence: u64,
    pub site_id: String,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct TwinSimulationRequest {
    pub sequence: u64,
    pub target: TwinTarget,
}

#[derive(Default)]
pub struct TwinPanel {
    opened: bool,
    site_id: Option<String>,
    orders_sequence: u64,
    orders_pending: Option<u64>,
    orders_loaded: bool,
    orders: Vec<StoreOrder>,
    orders_error: Option<String>,
    traffic: Vec<TrafficScenario>,
    traffic_error: Option<String>,
    selection: TwinSelection,
    sim_sequence: u64,
    sim_pending: Option<u64>,
    loading: bool,
    replay: Option<TwinResult>,
    error: Option<String>,
    elapsed_ms: u64,
    played_from: Option<(Instant, u64)>,
}

impl TwinPanel {
    pub fn close(&mut self) {
        self.opened = false;
        self.orders_pending = None;
        self.sim_pending = None;
        self.loading = false;
        self.played_from = None;
    }

    pub fn select_site(&mut self, site_id: Option<&str>) -> Option<TwinOrdersRequest> {
        if self.site_id.as_deref() == site_id {
            return None;
        }
        self.site_id = site_id.map(str::to_owned);
        self.orders_pending = None;
        self.orders_loaded = false;
        self.orders.clear();
        self.traffic.clear();
        self.traffic_error = None;
        self.orders_error = None;
        self.selection = TwinSelection::Demo;
        self.sim_pending = None;
        self.loading = false;
        self.replay = None;
        self.error = None;
        self.elapsed_ms = 0;
        self.played_from = None;
        if self.opened {
            return self.request_orders();
        }
        None
    }

    pub fn open(
        &mut self,
        site_id: Option<&str>,
    ) -> (Option<TwinOrdersRequest>, Option<TwinSimulationRequest>) {
        self.opened = true;
        let site_changed = self.site_id.as_deref() != site_id;
        if site_changed {
            let orders_req = self.select_site(site_id);
            if orders_req.is_some() {
                return (orders_req, None);
            }
        }
        if self.site_id.is_some() && !self.orders_loaded && self.orders_pending.is_none() {
            return (self.request_orders(), None);
        }
        if self.replay.is_none()
            && !self.loading
            && !matches!(self.selection, TwinSelection::Traffic(_))
        {
            return (None, self.start_simulation());
        }
        (None, None)
    }

    fn request_orders(&mut self) -> Option<TwinOrdersRequest> {
        let site_id = self.site_id.clone()?;
        self.orders_sequence += 1;
        self.orders_pending = Some(self.orders_sequence);
        self.orders_error = None;
        Some(TwinOrdersRequest {
            sequence: self.orders_sequence,
            site_id,
        })
    }

    pub fn receive_options(
        &mut self,
        sequence: u64,
        result: Result<SiteOrders, String>,
        traffic: Result<TrafficScenarios, String>,
    ) -> Option<TwinSimulationRequest> {
        if self.orders_pending != Some(sequence) {
            return None;
        }
        self.orders_pending = None;
        self.traffic_error = None;
        self.traffic = match traffic {
            Ok(doc) if self.site_id.as_deref() == Some(doc.site_id.as_str()) => doc.scenarios,
            Ok(_) => Vec::new(),
            Err(error) => {
                self.traffic_error = Some(error);
                Vec::new()
            }
        };
        let request = match result {
            Ok(doc) if self.site_id.as_deref() == Some(doc.site_id.as_str()) => {
                self.orders_loaded = true;
                self.orders = doc.orders;
                self.orders_error = None;
                if let Some(first) = self.orders.first() {
                    self.selection = TwinSelection::SiteOrder(first.id.clone());
                    return self.start_simulation();
                }
                self.selection = TwinSelection::Demo;
                None
            }
            Ok(_) => None,
            Err(error) => {
                self.orders_loaded = true;
                self.orders.clear();
                self.orders_error = Some(error);
                self.selection = TwinSelection::Demo;
                None
            }
        };
        if let Some(first) = self.traffic.first() {
            self.set_selection(TwinSelection::Traffic(first.id.clone()));
        }
        request
    }

    pub fn set_selection(&mut self, selection: TwinSelection) {
        if self.selection != selection {
            self.selection = selection;
            self.sim_pending = None;
            self.loading = false;
            self.error = None;
            self.replay = None;
            self.played_from = None;
        }
    }

    pub fn start_simulation(&mut self) -> Option<TwinSimulationRequest> {
        let target = match &self.selection {
            TwinSelection::Demo => TwinTarget::Demo,
            TwinSelection::SiteOrder(order_id) => TwinTarget::SiteOrder {
                site_id: self.site_id.clone()?,
                order_id: order_id.clone(),
            },
            TwinSelection::Traffic(scenario_id) => TwinTarget::Traffic {
                site_id: self.site_id.clone()?,
                scenario_id: scenario_id.clone(),
            },
        };
        self.sim_sequence += 1;
        self.sim_pending = Some(self.sim_sequence);
        self.loading = true;
        self.replay = None;
        self.error = None;
        self.elapsed_ms = 0;
        self.played_from = None;
        Some(TwinSimulationRequest {
            sequence: self.sim_sequence,
            target,
        })
    }

    pub fn receive_simulation(&mut self, sequence: u64, result: Result<TwinResult, String>) {
        if self.sim_pending != Some(sequence) {
            return;
        }
        self.sim_pending = None;
        self.loading = false;
        match result {
            Ok(TwinResult::Traffic(replay))
                if self.site_id.as_deref() != Some(&replay.site_id)
                    || self.selection != TwinSelection::Traffic(replay.scenario.id.clone()) =>
            {
                self.error = Some("Le rejeu concerne un autre scénario.".into());
            }
            Ok(replay) => {
                self.replay = Some(replay);
                self.played_from = Some((Instant::now(), 0));
            }
            Err(error) => self.error = Some(error),
        }
    }

    pub fn show(
        &mut self,
        ui: &mut egui::Ui,
        layout: &LayoutView<'_>,
    ) -> Option<TwinSimulationRequest> {
        let mut request = None;
        if self.orders_pending.is_some() {
            ui.horizontal(|ui| {
                ui.spinner();
                ui.label("Chargement des commandes du site…");
            });
        }
        if let Some(error) = &self.orders_error {
            ui.colored_label(ALERT_RED, error);
        }
        if let Some(error) = &self.traffic_error {
            ui.colored_label(ALERT_RED, error);
        }
        let mut next_selection: Option<TwinSelection> = None;
        ui.horizontal_wrapped(|ui| {
            ui.label("Scénario :");
            let current_label = match &self.selection {
                TwinSelection::Demo => "Démonstration embarquée".to_owned(),
                TwinSelection::SiteOrder(id) => self
                    .orders
                    .iter()
                    .find(|order| &order.id == id)
                    .map_or_else(|| id.clone(), order_label),
                TwinSelection::Traffic(id) => self
                    .traffic
                    .iter()
                    .find(|entry| &entry.id == id)
                    .map_or_else(|| id.clone(), |entry| entry.label.clone()),
            };
            egui::ComboBox::from_id_salt("twin_order_selector")
                .selected_text(current_label)
                .width(380.0)
                .show_ui(ui, |ui| {
                    if ui
                        .selectable_label(
                            self.selection == TwinSelection::Demo,
                            "Démonstration embarquée",
                        )
                        .clicked()
                    {
                        next_selection = Some(TwinSelection::Demo);
                    }
                    for order in &self.orders {
                        let candidate = TwinSelection::SiteOrder(order.id.clone());
                        if ui
                            .selectable_label(self.selection == candidate, order_label(order))
                            .clicked()
                        {
                            next_selection = Some(candidate);
                        }
                    }
                    for entry in &self.traffic {
                        let option = TwinSelection::Traffic(entry.id.clone());
                        if ui
                            .selectable_label(self.selection == option, &entry.label)
                            .clicked()
                        {
                            next_selection = Some(option);
                        }
                    }
                });
            if let Some(selection) = next_selection.take() {
                self.set_selection(selection);
                if !matches!(self.selection, TwinSelection::Traffic(_)) {
                    request = self.start_simulation();
                }
            }
            if ui
                .add_enabled(!self.loading, egui::Button::new("Lancer"))
                .clicked()
            {
                request = self.start_simulation();
            }
        });
        if self.site_id.is_some()
            && self.orders_loaded
            && self.orders.is_empty()
            && self.traffic.is_empty()
            && self.orders_error.is_none()
        {
            ui.label(
                "Aucune commande enregistrée pour ce site. La démonstration embarquée reste disponible.",
            );
        }
        ui.separator();
        if self.loading {
            ui.horizontal(|ui| {
                ui.spinner();
                ui.label("Calcul du scénario…");
            });
        }
        if let Some(error) = &self.error {
            ui.colored_label(ALERT_RED, error);
        }
        if let Some(replay) = &self.replay {
            let (duration, speed) = match replay {
                TwinResult::Order(replay) => (
                    replay.stats.elapsed_ms,
                    if replay.events.iter().any(|e| e.dock_bay_id.is_some()) {
                        6
                    } else {
                        SPEED
                    },
                ),
                TwinResult::Traffic(replay) => (replay.duration(), 1),
            };
            if let Some((started, origin)) = self.played_from {
                let played = started.elapsed().as_millis() as u64;
                self.elapsed_ms = (origin + played * speed).min(duration);
                if self.elapsed_ms >= duration {
                    self.played_from = None;
                } else {
                    ui.ctx().request_repaint_after(Duration::from_millis(32));
                }
            }
            match replay {
                TwinResult::Order(replay) => {
                    ui.label(
                        RichText::new(format!("{} · {}", replay.site.name, replay.order.store))
                            .strong(),
                    );
                    let next = replay
                        .events
                        .iter()
                        .find(|event| self.elapsed_ms < event.end_ms)
                        .map(|event| {
                            event
                                .poses
                                .iter()
                                .map(|pose| event.start_ms + pose.elapsed_ms)
                                .find(|timestamp| *timestamp > self.elapsed_ms)
                                .unwrap_or(event.end_ms)
                        });
                    controls(
                        ui,
                        duration,
                        next,
                        speed,
                        &mut self.elapsed_ms,
                        &mut self.played_from,
                    );
                    let active = replay
                        .events
                        .iter()
                        .find(|event| self.elapsed_ms < event.end_ms);
                    map(ui, replay, active, self.elapsed_ms);
                    describe(ui, replay, active, self.elapsed_ms);
                    if let Some(event) = active.filter(|event| {
                        !event.arm.is_empty() && self.elapsed_ms >= event.start_ms + event.travel_ms
                    }) {
                        arm(ui, &event.arm);
                    }
                    stats(ui, replay);
                }
                TwinResult::Traffic(replay) => {
                    ui.label(RichText::new(&replay.scenario.label).strong());
                    let next = self
                        .elapsed_ms
                        .checked_div(replay.step_ms)
                        .map(|tick| ((tick + 1) * replay.step_ms).min(duration));
                    controls(
                        ui,
                        duration,
                        next,
                        speed,
                        &mut self.elapsed_ms,
                        &mut self.played_from,
                    );
                    if let Some(report) = replay.report_at(self.elapsed_ms) {
                        show_replay_map(ui, layout, report);
                    }
                }
            }
        }
        request
    }
}

fn order_label(order: &StoreOrder) -> String {
    format!(
        "{} · {} ({} l., {} u.)",
        order.id,
        order.store,
        order.lines.len(),
        order.total_units()
    )
}

fn controls(
    ui: &mut Ui,
    duration: u64,
    next: Option<u64>,
    speed: u64,
    elapsed_ms: &mut u64,
    played_from: &mut Option<(Instant, u64)>,
) {
    ui.horizontal_wrapped(|ui| {
        if ui.button("Rejouer").clicked() {
            *elapsed_ms = 0;
            *played_from = Some((Instant::now(), 0));
        }
        let action = if played_from.is_some() {
            "Pause"
        } else {
            "Lecture"
        };
        if ui
            .add_enabled(*elapsed_ms < duration, egui::Button::new(action))
            .clicked()
        {
            *played_from = if played_from.is_some() {
                None
            } else {
                Some((Instant::now(), *elapsed_ms))
            };
        }
        if ui
            .add_enabled(*elapsed_ms < duration, egui::Button::new("Étape suivante"))
            .clicked()
            && let Some(timestamp) = next
        {
            *elapsed_ms = timestamp;
            *played_from = None;
        }
        ui.label(format!(
            "{:.1} / {:.1} s simulées · lecture ×{speed}",
            *elapsed_ms as f64 / 1000.0,
            duration as f64 / 1000.0,
        ));
    });
    if ui
        .add(
            egui::Slider::new(elapsed_ms, 0..=duration)
                .text("Temps simulé")
                .show_value(false),
        )
        .changed()
    {
        *played_from = None;
    }
}

fn describe(ui: &mut Ui, replay: &TwinReplay, active: Option<&TwinEvent>, elapsed_ms: u64) {
    if let Some(event) = active {
        ui.horizontal_wrapped(|ui| {
            ui.label(RichText::new(event.phase.label()).strong());
            if let Some(sku) = &event.sku {
                ui.label(sku);
            }
            if let Some(actor) = event.actor {
                ui.colored_label(vehicle_color(actor), format!("Chariot {}", actor.code()));
            }
            if let Some(bay) = &event.dock_bay_id {
                ui.label(format!("Destination · {bay}"));
                if event
                    .timed_pose(elapsed_ms)
                    .is_some_and(|(_, speed)| speed < 0.0)
                {
                    ui.colored_label(RESERVED, "Marche arrière");
                }
            }
        });
    } else if let Some(problem) = &replay.blocked {
        ui.colored_label(
            ALERT_RED,
            format!("▲ {} · {}", problem.phase.label(), problem.message),
        );
    } else if replay.stats.dispatched_orders > 0 {
        ui.label(RichText::new("Commande expédiée en simulation").strong());
        if let Some(bay) = replay
            .events
            .last()
            .and_then(|event| event.dock_bay_id.as_ref())
        {
            ui.colored_label(RACK_GREEN, format!("Palette déposée · {bay}"));
        }
    }
}

fn stats(ui: &mut Ui, replay: &TwinReplay) {
    let stats = &replay.stats;
    ui.separator();
    ui.horizontal_wrapped(|ui| {
        ui.label(format!(
            "{} palettes reçues · {} stockées · {} réapprovisionnées",
            stats.received_pallets, stats.stored_pallets, stats.replenished_pallets
        ));
    });
    ui.horizontal_wrapped(|ui| {
        ui.label(format!(
            "{} articles prélevés · {} palettes filmées · {} commandes expédiées",
            stats.picked_units, stats.wrapped_pallets, stats.dispatched_orders
        ));
    });
    ui.horizontal_wrapped(|ui| {
        ui.label(format!(
            "1B {:.1} m · 5 {:.1} m",
            stats.distance_1b_m, stats.distance_5_m
        ));
        if let Some(packing) = &replay.packing {
            ui.separator();
            ui.label(format!("Charge préparée {:.2} kg", packing.mass_kg));
        }
    });
}

fn map(ui: &mut Ui, replay: &TwinReplay, active: Option<&TwinEvent>, elapsed_ms: u64) {
    let size = ui.available_width();
    let (frame, _) = ui.allocate_exact_size(
        Vec2::new(size, (size * 0.53).clamp(245.0, 390.0)),
        Sense::hover(),
    );
    let painter = ui.painter_at(frame);
    painter.rect_filled(frame, 6.0, Color32::from_rgb(8, 15, 28));
    let space = frame.shrink(14.0);
    let dimensions = &replay.site.dimensions;
    let scale = (f64::from(space.width()) / dimensions.length_m)
        .min(f64::from(space.height()) / dimensions.width_m);
    let bounds = Rect::from_center_size(
        space.center(),
        Vec2::new(
            (dimensions.length_m * scale) as f32,
            (dimensions.width_m * scale) as f32,
        ),
    );
    let project = |[x, y]: [f64; 2]| {
        Pos2::new(
            bounds.left() + (x * scale) as f32,
            bounds.bottom() - (y * scale) as f32,
        )
    };
    let metric_rect =
        |x, y, length, width| Rect::from_min_max(project([x, y + width]), project([x + length, y]));
    painter.rect_stroke(bounds, 0.0, Stroke::new(1.0, EMPTY), StrokeKind::Inside);
    for zone in replay
        .layout
        .elements
        .iter()
        .filter(|zone| !zone.kind.is_bay())
        .chain(
            replay
                .layout
                .elements
                .iter()
                .filter(|zone| zone.kind.is_bay()),
        )
    {
        let rect = metric_rect(zone.x_m, zone.y_m, zone.length_m, zone.width_m);
        if zone.kind.is_bay() {
            paint_bay(&painter, rect, zone);
            if replay.events.iter().any(|event| {
                event.end_ms <= elapsed_ms && event.dock_bay_id.as_deref() == Some(&zone.id)
            }) {
                let center = Rect::from_center_size(rect.center(), rect.size() * 0.40);
                painter.rect_filled(center, 1.0, OCCUPIED);
                painter.rect_stroke(
                    center,
                    1.0,
                    Stroke::new(1.0, RACK_GREEN),
                    StrokeKind::Inside,
                );
            }
            continue;
        }
        if zone.kind == LayoutKind::Wrapping {
            paint_wrapping(&painter, rect);
            continue;
        }
        let color = match zone.kind {
            LayoutKind::RackArea => RACK_GREEN,
            LayoutKind::Obstacle => ALERT_RED,
            LayoutKind::Charging => CHARGE_TEAL,
            _ => LOGISTICS_BLUE,
        };
        painter.rect_filled(rect, 1.0, color.gamma_multiply(0.28));
        if matches!(
            zone.kind,
            LayoutKind::Receiving | LayoutKind::Dispatch | LayoutKind::Charging
        ) {
            painter.text(
                Pos2::new(rect.center().x, rect.top() + 4.0),
                Align2::CENTER_TOP,
                zone.kind.label(),
                FontId::proportional(12.0),
                color,
            );
        }
    }
    for aisle in &replay.aisles.aisles {
        let area = &aisle.bounds;
        let rect = metric_rect(
            area.min_x_m,
            area.min_y_m,
            area.max_x_m - area.min_x_m,
            area.max_y_m - area.min_y_m,
        );
        let color = if aisle.definition.kind == AisleKind::Main {
            MAIN_RED.gamma_multiply(0.5)
        } else {
            AISLE_FILL
        };
        painter.rect_filled(rect, 0.0, color);
    }
    let mut occupied: HashSet<_> = replay
        .initially_occupied
        .iter()
        .map(|location| location.key())
        .collect();
    for event in replay
        .events
        .iter()
        .take_while(|event| event.end_ms <= elapsed_ms)
    {
        if let Some(location) = &event.vacated {
            occupied.remove(&location.key());
        }
        if let Some(location) = &event.filled {
            occupied.insert(location.key());
        }
    }
    for bay in &replay.racks {
        let rect = metric_rect(bay.x_m, bay.y_m, bay.length_m, bay.width_m);
        let any = bay
            .levels
            .iter()
            .any(|level| occupied.contains(&(bay.id.as_str(), level.id.as_str())));
        painter.rect_filled(rect.shrink(0.4), 0.0, if any { OCCUPIED } else { EMPTY });
        if occupied.contains(&(bay.id.as_str(), "N0")) {
            painter.rect_stroke(rect, 0.0, Stroke::new(1.0, RACK_GREEN), StrokeKind::Inside);
        }
    }
    if let Some(event) = active {
        let path: Vec<Pos2> = event.path.iter().map(|point| project(*point)).collect();
        if path.len() > 1 {
            painter.extend(Shape::dashed_line(
                &path,
                Stroke::new(2.0, RESERVED),
                6.0,
                4.0,
            ));
        }
        if let Some(destination) = path.last() {
            paint_target(&painter, *destination, RESERVED);
        }
        if let Some(actor) = event.actor {
            let color = vehicle_color(actor);
            if let Some((pose, speed)) = event.timed_pose(elapsed_ms) {
                let position = project([pose.x_m, pose.y_m]);
                let forward = Vec2::new(
                    pose.heading_rad.cos() as f32,
                    -pose.heading_rad.sin() as f32,
                );
                painter.circle_filled(position, 6.0, color);
                painter.arrow(position, forward * 16.0, Stroke::new(2.0, color));
                if speed < 0.0 {
                    painter.arrow(position, -forward * 15.0, Stroke::new(2.0, RESERVED));
                }
            } else if let Some(position) = position_at(
                &path,
                elapsed_ms.saturating_sub(event.start_ms),
                event.travel_ms,
            ) {
                painter.circle_filled(position, 5.0, color);
                painter.circle_stroke(position, 8.0, Stroke::new(1.0, color.gamma_multiply(0.5)));
            }
        }
    }
    ui.horizontal_wrapped(|ui| {
        ui.colored_label(EMPTY, "Emplacement vide");
        ui.colored_label(RACK_GREEN, "Emplacement occupé");
        ui.colored_label(RESERVED, "Trajet en cours");
    });
}

fn position_at(path: &[Pos2], elapsed: u64, travel: u64) -> Option<Pos2> {
    let final_point = *path.last()?;
    if elapsed >= travel {
        return Some(final_point);
    }
    let length: f32 = path.windows(2).map(|pair| pair[0].distance(pair[1])).sum();
    let mut remaining = length * (elapsed as f32 / travel as f32);
    for pair in path.windows(2) {
        let distance = pair[0].distance(pair[1]);
        if distance > 0.0 && remaining <= distance {
            return Some(pair[0].lerp(pair[1], remaining / distance));
        }
        remaining -= distance;
    }
    Some(final_point)
}

fn arm(ui: &mut Ui, segments: &[ArmSegment]) {
    ui.label("Bras simulé · position de dépôt");
    let (frame, _) = ui.allocate_exact_size(Vec2::new(170.0, 64.0), Sense::hover());
    let painter = ui.painter_at(frame);
    let project = |point: &Point3| {
        frame.center()
            + Vec2::new(
                (point.x_m * 22.0 - point.y_m * 13.0) as f32,
                (10.0 - point.z_m * 28.0 + point.y_m * 8.0) as f32,
            )
    };
    for segment in segments {
        let end = project(&segment.end);
        painter.line_segment([project(&segment.start), end], Stroke::new(3.0, RACK_GREEN));
        painter.circle_filled(end, 3.0, LOGISTICS_BLUE);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn traffic_option_is_selected_without_launching_and_old_result_is_ignored() {
        let mut panel = TwinPanel::default();
        let (load, _) = panel.open(Some("test-arret"));
        let request = load.unwrap();
        let scenarios = serde_json::from_value(serde_json::json!({
            "schema_version": "1", "site_id": "test-arret",
            "scenarios": [{"id": "arret", "label": "Arrêt avant collision"}]
        }))
        .unwrap();
        let empty = SiteOrders {
            schema_version: "1".into(),
            site_id: "test-arret".into(),
            orders: vec![],
        };
        assert!(
            panel
                .receive_options(request.sequence, Ok(empty), Ok(scenarios))
                .is_none()
        );
        assert_eq!(panel.selection, TwinSelection::Traffic("arret".into()));
        assert!(!panel.loading);
        let replay = panel.start_simulation().unwrap();
        assert_eq!(
            replay.target,
            TwinTarget::Traffic {
                site_id: "test-arret".into(),
                scenario_id: "arret".into()
            }
        );
        panel.select_site(Some("test-flotte"));
        panel.receive_simulation(replay.sequence, Err("réponse périmée".into()));
        assert!(panel.error.is_none());
        assert!(panel.replay.is_none());
    }

    #[test]
    fn replay_interpolates_travel_distance_and_stops_at_destination() {
        let path = [Pos2::ZERO, Pos2::new(10.0, 0.0), Pos2::new(10.0, 30.0)];
        assert_eq!(position_at(&path, 50, 100), Some(Pos2::new(10.0, 10.0)));
        assert_eq!(position_at(&path, 100, 100), Some(path[2]));
        assert_eq!(position_at(&[], 50, 100), None);
    }

    #[test]
    fn switches_between_demo_and_site_orders_and_rejects_stale_responses() {
        let mut panel = TwinPanel::default();
        let (orders_req, sim_req) = panel.open(Some("test-mini"));
        let orders_req = orders_req.expect("loads site orders on open");
        assert_eq!(orders_req.site_id, "test-mini");
        assert!(sim_req.is_none());

        let loaded = SiteOrders {
            schema_version: "1".into(),
            site_id: "test-mini".into(),
            orders: vec![StoreOrder {
                id: "cmd-000001".into(),
                store: "Magasin Lille 01".into(),
                lines: vec![],
            }],
        };
        let auto_sim = panel
            .receive_options(
                orders_req.sequence,
                Ok(loaded),
                Ok(TrafficScenarios {
                    site_id: "test-mini".into(),
                    scenarios: vec![],
                }),
            )
            .expect("auto-starts first site order");
        assert_eq!(
            auto_sim.target,
            TwinTarget::SiteOrder {
                site_id: "test-mini".into(),
                order_id: "cmd-000001".into(),
            }
        );

        // Basculement vers la démonstration : la réponse de la commande précédente est ignorée
        panel.set_selection(TwinSelection::Demo);
        let demo_req = panel.start_simulation().expect("starts demo");
        assert_eq!(demo_req.target, TwinTarget::Demo);
        panel.receive_simulation(auto_sim.sequence, Err("réponse périmée".into()));
        assert!(panel.error.is_none());
        assert!(panel.loading);

        // Changement de site : les commandes de l'ancien site sont ignorées
        let next_orders = panel
            .select_site(Some("test-vierge"))
            .expect("loads next site");
        assert_eq!(next_orders.site_id, "test-vierge");
        let empty = SiteOrders {
            schema_version: "1".into(),
            site_id: "test-vierge".into(),
            orders: vec![],
        };
        assert!(
            panel
                .receive_options(
                    next_orders.sequence,
                    Ok(empty),
                    Ok(TrafficScenarios {
                        site_id: "test-vierge".into(),
                        scenarios: vec![]
                    })
                )
                .is_none()
        );
        assert_eq!(panel.selection, TwinSelection::Demo);
    }
}
