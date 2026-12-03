use eframe::egui::{
    self, Align, Align2, Color32, FontId, Frame, Layout, Margin, Pos2, Rect, RichText, Sense,
    Shape, Stroke, StrokeKind, Ui, Vec2,
};

use crate::aisles::{AisleKind, AisleNetwork};
use crate::domain::{SiteDefinition, VehicleCategory, VehicleState};
use crate::fleet_telemetry::{DestinationState, FleetTelemetry};
use crate::guided_site::GuidedSitePreview;
use crate::layout::{AccessSide, LayoutElement, LayoutKind, SiteLayout};
use crate::racks::RackPattern;

use super::catalog_panel::CatalogOperation;
use super::navigation::{Destination, Page};
use super::plan_canvas::PlanProjection;
use super::supervision_monitor::{SupervisionAction, SupervisionMonitor};
use super::{ConnectionStatus, DesktopState, Source};

const BACKGROUND: Color32 = Color32::from_rgb(11, 19, 38);
const SURFACE: Color32 = Color32::from_rgb(19, 27, 46);
const RAISED: Color32 = Color32::from_rgb(34, 42, 61);
const INK: Color32 = Color32::from_rgb(218, 226, 253);
const MUTED: Color32 = Color32::from_rgb(157, 171, 201);
const EDGE: Color32 = Color32::from_rgb(53, 67, 92);
const CYAN: Color32 = Color32::from_rgb(76, 215, 246);
const AMBER: Color32 = Color32::from_rgb(255, 185, 95);
pub(super) const LOGISTICS_BLUE: Color32 = Color32::from_rgb(112, 173, 248);
pub(super) const RACK_GREEN: Color32 = Color32::from_rgb(121, 205, 150);
pub(super) const CHARGE_TEAL: Color32 = Color32::from_rgb(73, 218, 197);
pub(super) const MAIN_RED: Color32 = Color32::from_rgb(225, 105, 109);
pub(super) const AISLE_FILL: Color32 = Color32::from_rgb(43, 48, 57);
const PICKER_YELLOW: Color32 = Color32::from_rgb(255, 221, 88);
const FORKLIFT_VIOLET: Color32 = Color32::from_rgb(190, 149, 255);
pub(super) const ALERT_RED: Color32 = Color32::from_rgb(255, 100, 104);

pub fn configure(context: &egui::Context) {
    let mut visuals = egui::Visuals::dark();
    visuals.panel_fill = BACKGROUND;
    visuals.override_text_color = Some(INK);
    visuals.selection.bg_fill = Color32::from_rgb(35, 76, 126);
    visuals.widgets.inactive.weak_bg_fill = RAISED;
    visuals.widgets.hovered.weak_bg_fill = Color32::from_rgb(44, 58, 84);
    context.set_visuals(visuals);
}

fn panel(fill: Color32) -> Frame {
    Frame::new().fill(fill).inner_margin(Margin::same(16))
}

pub struct LayoutView<'a> {
    pub plan: Option<&'a SiteLayout>,
    pub racks: &'a [RackPattern],
    pub preview: Option<&'a RackPattern>,
    pub aisles: Option<&'a AisleNetwork>,
    pub supervisor: &'a SupervisionMonitor,
}

pub enum PlanAction {
    Navigate(Destination),
    OpenCatalog(CatalogOperation),
    Supervision(SupervisionAction),
}

pub struct Chrome<'a> {
    pub page: Page,
    pub locked: bool,
    pub racks_available: bool,
    pub supervisor: &'a SupervisionMonitor,
}

pub fn show_chrome(
    ui: &mut Ui,
    state: &mut DesktopState,
    connection: ConnectionStatus,
    chrome: Chrome<'_>,
) -> Option<PlanAction> {
    let mut action = egui::Panel::top("workspace_header")
        .frame(panel(SURFACE))
        .show(ui, |ui| header(ui, state, connection, chrome.locked))
        .inner;
    egui::Panel::left("sites")
        .exact_size(224.0)
        .frame(panel(SURFACE))
        .show(ui, |ui| {
            egui::ScrollArea::vertical().show(ui, |ui| {
                if let Some(destination) = site_list(ui, state, connection, &chrome) {
                    action = Some(PlanAction::Navigate(destination));
                }
            });
        });
    if matches!(chrome.page, Page::Overview | Page::Supervision) {
        egui::Panel::right("inspector")
            .exact_size(224.0)
            .frame(panel(SURFACE))
            .show(ui, |ui| {
                let available = matches!(connection, ConnectionStatus::Available) && !chrome.locked;
                if let Some(operation) = inspector(ui, state, available, chrome.supervisor) {
                    action = Some(PlanAction::OpenCatalog(operation));
                }
            });
    }
    action
}

pub fn central_frame() -> Frame {
    panel(BACKGROUND)
}

fn header(
    ui: &mut Ui,
    state: &DesktopState,
    connection: ConnectionStatus,
    locked: bool,
) -> Option<PlanAction> {
    let mut action = None;
    ui.horizontal(|ui| {
        ui.label(RichText::new("IntraCore").size(22.0).strong().color(CYAN));
        ui.with_layout(Layout::right_to_left(Align::Center), |ui| {
            let (status, color) = match connection {
                ConnectionStatus::Checking => ("Connexion au backend…", MUTED),
                ConnectionStatus::Available => ("Backend connecté", CYAN),
                ConnectionStatus::Unavailable => ("Backend indisponible", AMBER),
            };
            ui.label(RichText::new(status).color(color));
            ui.separator();
            for (source, label) in [
                (Source::Backend, "Données du backend"),
                (Source::Demo, "Démonstration"),
            ] {
                if ui
                    .add_enabled(
                        !locked,
                        egui::Button::selectable(state.source() == source, label),
                    )
                    .clicked()
                {
                    action = Some(PlanAction::Navigate(Destination::Source(source)));
                }
            }
        });
    });
    action
}

fn site_list(
    ui: &mut Ui,
    state: &DesktopState,
    connection: ConnectionStatus,
    chrome: &Chrome<'_>,
) -> Option<Destination> {
    ui.heading("Sites");
    ui.add_space(8.0);
    if let Some(snapshot) = state.snapshot() {
        let selected = egui::ScrollArea::vertical()
            .id_salt("site-list")
            .max_height(155.0)
            .show(ui, |ui| {
                for site in &snapshot.sites {
                    let active = state.site_id.as_deref() == Some(site.id.as_str());
                    if ui
                        .add_enabled(!chrome.locked, egui::Button::selectable(active, &site.name))
                        .clicked()
                    {
                        return Some(Destination::Site(site.id.clone()));
                    }
                }
                None
            })
            .inner;
        if selected.is_some() {
            return selected;
        }
    }
    ui.add_space(10.0);
    ui.separator();
    let connected = matches!(connection, ConnectionStatus::Available);
    let has_site = state.site().is_some();
    for page in Page::ACTIONS {
        let available = match page {
            Page::Overview => true,
            Page::CreateSite | Page::Simulation => connected,
            Page::Racks => connected && chrome.racks_available,
            _ => connected && has_site,
        };
        if ui
            .add_enabled(
                available && !chrome.locked,
                egui::Button::selectable(chrome.page == page, page.label()),
            )
            .clicked()
        {
            return Some(Destination::Page(page));
        }
    }
    None
}

fn inspector(
    ui: &mut Ui,
    state: &mut DesktopState,
    catalog_available: bool,
    supervisor: &SupervisionMonitor,
) -> Option<CatalogOperation> {
    ui.heading("Flotte");
    ui.add_space(10.0);
    let mut selected = None;
    let mut has_vehicles = false;
    egui::ScrollArea::vertical()
        .max_height(230.0)
        .show(ui, |ui| {
            for vehicle in state.vehicles() {
                has_vehicles = true;
                let active = state.vehicle_id.as_deref() == Some(vehicle.id.as_str());
                let label = RichText::new(format!("{}  {}", vehicle.category.code(), vehicle.id))
                    .color(vehicle_color(vehicle.category));
                if ui.selectable_label(active, label).clicked() {
                    selected = Some(vehicle.id.clone());
                }
            }
        });
    if let Some(id) = selected {
        state.select_vehicle(&id);
    }
    if !has_vehicles {
        ui.label(RichText::new("Aucun véhicule sur ce site").color(MUTED));
    }
    if let Some(vehicle) = state.vehicle() {
        let pose = supervisor
            .report(&vehicle.site_id)
            .and_then(|report| report.frame.as_ref())
            .and_then(|frame| {
                frame
                    .snapshot
                    .vehicles
                    .iter()
                    .find(|state| state.id == vehicle.id)
            })
            .map_or(&vehicle.pose, |state| &state.pose);
        ui.add_space(15.0);
        ui.separator();
        ui.add_space(12.0);
        ui.label(RichText::new("Inspection du véhicule").strong());
        ui.add_space(8.0);
        ui.monospace(&vehicle.id);
        ui.label(RichText::new(&vehicle.model_id).color(MUTED));
        ui.add_space(6.0);
        ui.monospace(format!("X  {:.2} m", pose.x_m));
        ui.monospace(format!("Y  {:.2} m", pose.y_m));
        ui.monospace(format!("Angle  {:.2} rad", pose.heading_rad));
        if ui
            .add_enabled(catalog_available, egui::Button::new("Fiche du modèle"))
            .clicked()
        {
            return Some(CatalogOperation::Model(vehicle.model_id.clone()));
        }
    }
    if let Some(report) = state.site().and_then(|site| supervisor.report(&site.id))
        && !report.alerts.is_empty()
    {
        ui.separator();
        ui.colored_label(ALERT_RED, format!("▲ {} alerte(s)", report.alerts.len()));
        egui::ScrollArea::vertical()
            .id_salt("traffic_alerts")
            .max_height(140.0)
            .show(ui, |ui| {
                for alert in &report.alerts {
                    ui.strong(&alert.vehicle_id);
                    ui.label(&alert.message);
                    if let Some(other) = &alert.other_id {
                        ui.monospace(other);
                    }
                }
            });
    }
    ui.add_space(10.0);
    ui.add_enabled(
        catalog_available,
        egui::Button::new("Catalogue des chariots"),
    )
    .clicked()
    .then_some(CatalogOperation::List)
}

pub fn show_map_page(
    ui: &mut Ui,
    state: &mut DesktopState,
    connection: ConnectionStatus,
    layout: &LayoutView<'_>,
    live_controls: bool,
) -> Option<PlanAction> {
    let Some(site) = state.site() else {
        ui.heading("Plan d’entrepôt");
        let message = if state.snapshot().is_some() {
            "Aucun site dans cette source."
        } else {
            "En attente d’un état du backend."
        };
        ui.label(RichText::new(message).color(MUTED));
        return None;
    };

    let report = live_controls
        .then(|| layout.supervisor.report(&site.id))
        .flatten();
    let live = report.and_then(|report| report.frame.as_ref());
    let vehicles: Vec<_> = match live {
        Some(frame) => frame
            .snapshot
            .vehicles
            .iter()
            .filter(|vehicle| vehicle.site_id == site.id)
            .cloned()
            .map(|mut vehicle| {
                vehicle.pose = layout.supervisor.display_pose(&vehicle);
                vehicle
            })
            .collect(),
        None => state.vehicles().cloned().collect(),
    };
    ui.label(RichText::new(&site.name).size(24.0).strong());
    ui.horizontal(|ui| {
        ui.monospace(format!(
            "{:.1} × {:.1} m    H {:.1} m",
            site.dimensions.length_m, site.dimensions.width_m, site.dimensions.height_m,
        ));
        ui.separator();
        ui.label(format!("{} véhicule(s)", vehicles.len()));
    });
    ui.add_space(7.0);
    ui.horizontal_wrapped(|ui| {
        ui.colored_label(PICKER_YELLOW, "Catégorie 1B");
        ui.colored_label(FORKLIFT_VIOLET, "Catégorie 5");
        let rack_count: usize = layout
            .racks
            .iter()
            .filter(|pattern| pattern.site_id == site.id)
            .map(|pattern| pattern.bays.len())
            .sum();
        if rack_count > 0 {
            ui.label(format!("{rack_count} travée(s) enregistrée(s)"));
        }
        if let Some(network) = layout
            .aisles
            .filter(|network| network.site_id == site.id && !network.aisles.is_empty())
        {
            ui.label(format!(
                "{} allée(s) · {} jonction(s)",
                network.aisles.len(),
                network.junctions.len()
            ));
        }
        if state.source() == Source::Backend && matches!(connection, ConnectionStatus::Unavailable)
        {
            ui.label(RichText::new("Dernier état reçu").color(MUTED));
        }
    });
    let mut supervision_action = None;
    if live_controls {
        let connected = matches!(connection, ConnectionStatus::Available);
        let busy = layout.supervisor.busy();
        ui.horizontal_wrapped(|ui| {
            if let Some(error) = &layout.supervisor.error {
                ui.colored_label(AMBER, error);
            }
            if let Some(frame) = live {
                ui.label(format!(
                    "Pas {} · {:.3} s",
                    frame.tick,
                    frame.elapsed_ms as f64 / 1000.0
                ));
                if report.is_some_and(|telemetry| telemetry.traffic_enabled) {
                    ui.colored_label(AMBER, "Réservation");
                    ui.label("┄ Trajet");
                    ui.label("○ Enveloppe");
                    ui.colored_label(ALERT_RED, "▲ Alerte");
                } else {
                    ui.label("Session cinématique");
                }
                ui.separator();
                if layout.supervisor.is_owned_session(&site.id) {
                    let toggle_label = if layout.supervisor.playing() {
                        "Pause"
                    } else {
                        "Lecture"
                    };
                    if ui
                        .add_enabled(connected, egui::Button::new(toggle_label))
                        .clicked()
                    {
                        supervision_action =
                            Some(PlanAction::Supervision(SupervisionAction::TogglePlay));
                    }
                    if ui
                        .add_enabled(connected && !busy, egui::Button::new("Pas suivant"))
                        .clicked()
                    {
                        supervision_action =
                            Some(PlanAction::Supervision(SupervisionAction::StepOnce));
                    }
                    if report.is_some_and(|telemetry| telemetry.destinations.is_empty())
                        && ui
                            .add_enabled(connected && !busy, egui::Button::new("Fin de journée"))
                            .clicked()
                    {
                        supervision_action =
                            Some(PlanAction::Supervision(SupervisionAction::EndShift));
                    }
                } else if layout.supervisor.has_external_session(&site.id) {
                    ui.label(RichText::new("Session externe (observation)").color(MUTED));
                }
                if ui
                    .add_enabled(connected && !busy, egui::Button::new("Arrêter la session"))
                    .clicked()
                {
                    supervision_action =
                        Some(PlanAction::Supervision(SupervisionAction::StopSession));
                }
            } else if report.is_some() {
                ui.label("Aucune simulation ouverte pour ce site.");
                if ui
                    .add_enabled(
                        connected && !busy && !vehicles.is_empty(),
                        egui::Button::new("Démarrer les robots"),
                    )
                    .clicked()
                {
                    supervision_action =
                        Some(PlanAction::Supervision(SupervisionAction::StartAutopilot));
                }
            } else {
                ui.label("Chargement de la supervision…");
            }
        });
    }
    if let Some(report) = report {
        ui.horizontal_wrapped(|ui| {
            for destination in &report.destinations {
                let color = match destination.state {
                    DestinationState::Waiting | DestinationState::Unreachable => AMBER,
                    _ => CHARGE_TEAL,
                };
                let mut label =
                    format!("{} · {}", destination.vehicle_id, destination.state.label());
                if let Some(place) = &destination.target_id {
                    label.push_str(&format!(" · {place}"));
                }
                if let Some(percent) = destination.charge_percent {
                    label.push_str(&format!(" · {percent} %"));
                }
                let rendered = ui.colored_label(color, label);
                if let Some(reason) = &destination.message {
                    rendered.on_hover_text(reason);
                }
                if destination.state == DestinationState::Charged
                    && state.vehicle_id.as_deref() == Some(&destination.vehicle_id)
                    && layout.supervisor.is_owned_session(&site.id)
                    && ui
                        .add_enabled(
                            !layout.supervisor.busy()
                                && matches!(connection, ConnectionStatus::Available),
                            egui::Button::new("Libérer la place"),
                        )
                        .clicked()
                {
                    supervision_action = Some(PlanAction::Supervision(
                        SupervisionAction::ReleaseCharging(destination.vehicle_id.clone()),
                    ));
                }
            }
        });
    }
    ui.add_space(9.0);

    let size = Vec2::new(ui.available_width(), ui.available_height());
    let selected = show_map(
        ui,
        site,
        vehicles.iter(),
        state.vehicle_id.as_deref(),
        layout,
        report,
        size,
    );
    if let Some(id) = selected {
        state.select_vehicle(&id);
    }
    supervision_action
}

pub(super) fn guided_preview(ui: &mut Ui, preview: &GuidedSitePreview) {
    let supervisor = SupervisionMonitor::default();
    let size = Vec2::new(ui.available_width(), 240.0);
    show_map(
        ui,
        &preview.site,
        std::iter::empty(),
        None,
        &LayoutView {
            plan: Some(&preview.layout),
            racks: &preview.racks,
            preview: None,
            aisles: Some(&preview.aisles),
            supervisor: &supervisor,
        },
        None,
        size,
    );
}

pub fn show_geometry_preview(ui: &mut Ui, state: &DesktopState, layout: &LayoutView<'_>) {
    if let Some(site) = state.site() {
        let size = Vec2::new(ui.available_width(), 235.0);
        show_map(
            ui,
            site,
            state.vehicles(),
            state.vehicle_id.as_deref(),
            layout,
            None,
            size,
        );
    }
}

pub(super) fn show_replay_map(ui: &mut Ui, layout: &LayoutView<'_>, report: &FleetTelemetry) {
    let Some(frame) = &report.frame else { return };
    let Some(site) = frame
        .snapshot
        .sites
        .iter()
        .find(|site| site.id == report.site_id)
    else {
        return;
    };
    ui.horizontal_wrapped(|ui| {
        ui.colored_label(PICKER_YELLOW, "Chariot 1B");
        ui.colored_label(FORKLIFT_VIOLET, "Chariot 5");
        ui.colored_label(AMBER, "Réservation");
        ui.label("┄ Trajet");
    });
    for alert in &report.alerts {
        ui.colored_label(
            ALERT_RED,
            format!("▲ {} · {}", alert.vehicle_id, alert.message),
        );
    }
    let width = ui.available_width();
    show_map(
        ui,
        site,
        frame
            .snapshot
            .vehicles
            .iter()
            .filter(|v| v.site_id == site.id),
        None,
        layout,
        Some(report),
        Vec2::new(width, (width * 0.53).clamp(230.0, 480.0)),
    );
}

pub(super) fn paint_bay(painter: &egui::Painter, rect: Rect, zone: &LayoutElement) {
    let Some(side) = zone.access_side else { return };
    let (a, b, c, d) = match side {
        AccessSide::West => (
            rect.left_top(),
            rect.right_top(),
            rect.right_bottom(),
            rect.left_bottom(),
        ),
        AccessSide::East => (
            rect.right_top(),
            rect.left_top(),
            rect.left_bottom(),
            rect.right_bottom(),
        ),
        AccessSide::South => (
            rect.left_bottom(),
            rect.left_top(),
            rect.right_top(),
            rect.right_bottom(),
        ),
        AccessSide::North => (
            rect.left_top(),
            rect.left_bottom(),
            rect.right_bottom(),
            rect.right_top(),
        ),
    };
    let color = if zone.kind == LayoutKind::ChargingBay {
        CHARGE_TEAL
    } else {
        Color32::WHITE
    };
    let stroke = Stroke::new(1.5, color);
    painter.add(Shape::line(vec![a, b, c, d], stroke));
    let mouth = a.lerp(d, 0.5);
    let inward = b.lerp(c, 0.5) - mouth;
    painter.arrow(mouth + inward * 0.16, inward * 0.58, stroke);
}

pub(super) fn paint_wrapping(painter: &egui::Painter, rect: Rect) {
    let stroke = Stroke::new(1.5, Color32::WHITE);
    painter.add(Shape::line(
        vec![
            rect.left_top(),
            rect.right_top(),
            rect.right_bottom(),
            rect.left_bottom(),
        ],
        stroke,
    ));
    let radius = (rect.width().min(rect.height()) * 0.28).min(11.0);
    let center = rect.center();
    for direction in [-1.0, 1.0] {
        let offset = Vec2::new(radius, direction * radius);
        painter.line_segment(
            [center - offset, center + offset],
            Stroke::new(2.0, Color32::WHITE),
        );
    }
}

fn show_map<'a>(
    ui: &mut Ui,
    site: &SiteDefinition,
    vehicles: impl Iterator<Item = &'a VehicleState>,
    selected_vehicle: Option<&str>,
    layout: &LayoutView<'_>,
    report: Option<&FleetTelemetry>,
    size: Vec2,
) -> Option<String> {
    let available = size.max(Vec2::splat(1.0));
    let (rect, _) = ui.allocate_exact_size(available, Sense::hover());
    let painter = ui.painter_at(rect);
    painter.rect_filled(rect, 6.0, Color32::from_rgb(7, 14, 27));
    let space = rect.shrink(26.0);
    if space.width() <= 1.0 || space.height() <= 1.0 {
        return None;
    }
    let projection = PlanProjection::new(space, site.dimensions.length_m, site.dimensions.width_m)?;
    let plan = projection.bounds;
    painter.rect_filled(plan, 0.0, BACKGROUND);
    for index in 1..10 {
        let fraction = index as f32 / 10.0;
        let x = plan.left() + plan.width() * fraction;
        let y = plan.top() + plan.height() * fraction;
        painter.vline(x, plan.y_range(), Stroke::new(1.0, SURFACE));
        painter.hline(plan.x_range(), y, Stroke::new(1.0, SURFACE));
    }
    painter.rect_stroke(plan, 0.0, Stroke::new(1.0, EDGE), StrokeKind::Inside);
    let project = |x: f64, y: f64| projection.screen([x, y]);
    let metric_rect =
        |left, bottom, right, top| Rect::from_min_max(project(left, top), project(right, bottom));
    let plan_painter = painter.with_clip_rect(plan);
    if let Some(layout) = layout.plan.filter(|layout| layout.site_id == site.id) {
        let zones = layout
            .elements
            .iter()
            .filter(|zone| zone.kind != LayoutKind::Wrapping && !zone.kind.is_bay());
        let stations = layout
            .elements
            .iter()
            .filter(|zone| zone.kind == LayoutKind::Wrapping);
        let bays = layout.elements.iter().filter(|zone| zone.kind.is_bay());
        for zone in zones.chain(stations).chain(bays) {
            let zone_rect = metric_rect(
                zone.x_m,
                zone.y_m,
                zone.x_m + zone.length_m,
                zone.y_m + zone.width_m,
            );
            if !zone_rect.is_finite() || !zone_rect.is_positive() {
                continue;
            }
            if zone.kind.is_bay() {
                paint_bay(&plan_painter, zone_rect, zone);
                continue;
            }
            if zone.kind == LayoutKind::Wrapping {
                paint_wrapping(&plan_painter, zone_rect);
                ui.interact(
                    zone_rect.intersect(plan),
                    ui.scope_id().with(("filmage", &zone.id)),
                    Sense::hover(),
                )
                .on_hover_text("Filmage");
                continue;
            }
            let color = match zone.kind {
                LayoutKind::Receiving | LayoutKind::Dispatch | LayoutKind::Wrapping => {
                    LOGISTICS_BLUE
                }
                LayoutKind::RackArea => RACK_GREEN,
                LayoutKind::Obstacle => Color32::from_rgb(255, 74, 83),
                LayoutKind::Charging | LayoutKind::ChargingBay => CHARGE_TEAL,
                LayoutKind::DockBay => Color32::WHITE,
            };
            plan_painter.rect_filled(zone_rect, 0.0, color.gamma_multiply(0.23));
            plan_painter.rect_stroke(zone_rect, 0.0, Stroke::new(1.0, color), StrokeKind::Inside);
            let label = match zone.kind {
                LayoutKind::Receiving | LayoutKind::Dispatch | LayoutKind::Charging => {
                    zone.kind.label()
                }
                _ => &zone.id,
            };
            plan_painter.text(
                zone_rect.center(),
                Align2::CENTER_CENTER,
                label,
                FontId::monospace(11.0),
                color,
            );
        }
    }
    if let Some(network) = layout.aisles.filter(|network| network.site_id == site.id) {
        for aisle in &network.aisles {
            let bounds = &aisle.bounds;
            let rect = metric_rect(
                bounds.min_x_m,
                bounds.min_y_m,
                bounds.max_x_m,
                bounds.max_y_m,
            );
            if !rect.is_finite() || !rect.is_positive() {
                continue;
            }
            let (fill, edge) = match aisle.definition.kind {
                AisleKind::Internal => (AISLE_FILL, MUTED),
                AisleKind::Main => (MAIN_RED.gamma_multiply(0.42), MAIN_RED),
            };
            plan_painter.rect_filled(rect, 0.0, fill);
            plan_painter.rect_stroke(rect, 0.0, Stroke::new(1.0, edge), StrokeKind::Inside);
            let start = &aisle.definition.start;
            let end = &aisle.definition.end;
            plan_painter.line_segment(
                [project(start.x_m, start.y_m), project(end.x_m, end.y_m)],
                Stroke::new(1.0, edge.gamma_multiply(0.5)),
            );
        }
        for junction in &network.junctions {
            let bounds = &junction.bounds;
            let rect = metric_rect(
                bounds.min_x_m,
                bounds.min_y_m,
                bounds.max_x_m,
                bounds.max_y_m,
            );
            if rect.is_finite() {
                plan_painter.circle_filled(rect.center(), 2.5, INK);
            }
        }
    }
    let preview = layout.preview.filter(|pattern| pattern.site_id == site.id);
    for pattern in layout
        .racks
        .iter()
        .filter(|pattern| {
            pattern.site_id == site.id
                && preview.is_none_or(|draft| draft.zone_id != pattern.zone_id)
        })
        .chain(preview)
    {
        let color = if preview.is_some_and(|draft| draft.zone_id == pattern.zone_id) {
            Color32::from_rgb(206, 214, 119)
        } else {
            RACK_GREEN
        };
        for bay in &pattern.bays {
            let rect = metric_rect(
                bay.x_m,
                bay.y_m,
                bay.x_m + bay.length_m,
                bay.y_m + bay.width_m,
            );
            if rect.is_finite() && rect.is_positive() {
                plan_painter.rect_filled(rect, 0.0, color.gamma_multiply(0.55));
                plan_painter.rect_stroke(rect, 0.0, Stroke::new(1.0, color), StrokeKind::Inside);
            }
        }
    }

    if let Some(report) = report {
        paint_traffic(&plan_painter, report, &metric_rect, &project);
    }
    let mut clicked = None;
    for vehicle in vehicles {
        let position = project(vehicle.pose.x_m, vehicle.pose.y_m);
        if !plan.contains(position) {
            continue;
        }
        let color = vehicle_color(vehicle.category);
        if let Some(report) = report {
            if let Some(radius) = report.radii_m.get(&vehicle.id) {
                let edge = project(vehicle.pose.x_m + radius, vehicle.pose.y_m);
                let pixels = (edge.x - position.x).abs();
                if pixels.is_finite() {
                    plan_painter.circle_stroke(
                        position,
                        pixels,
                        Stroke::new(1.0, color.gamma_multiply(0.55)),
                    );
                }
            }
            if report
                .alerts
                .iter()
                .any(|alert| alert.vehicle_id == vehicle.id)
            {
                let center = position + Vec2::new(13.0, -13.0);
                plan_painter.add(Shape::convex_polygon(
                    vec![
                        center + Vec2::new(0.0, -6.0),
                        center + Vec2::new(6.0, 5.0),
                        center + Vec2::new(-6.0, 5.0),
                    ],
                    ALERT_RED,
                    Stroke::NONE,
                ));
            }
        }
        let hit_area = Rect::from_center_size(position, Vec2::splat(24.0));
        if ui
            .interact(hit_area, ui.scope_id().with(&vehicle.id), Sense::click())
            .on_hover_text(&vehicle.id)
            .clicked()
        {
            clicked = Some(vehicle.id.clone());
        }
        if selected_vehicle == Some(vehicle.id.as_str()) {
            painter.circle_stroke(position, 15.0, Stroke::new(1.0, color));
        }
        painter.circle_filled(position, 7.0, color);
        let heading = vehicle.pose.heading_rad;
        let arrow = Vec2::new(heading.cos() as f32, -heading.sin() as f32) * 20.0;
        painter.arrow(position, arrow, Stroke::new(2.0, color));
        painter.text(
            position + Vec2::new(0.0, 19.0),
            Align2::CENTER_TOP,
            &vehicle.id,
            FontId::monospace(11.0),
            INK,
        );
    }
    clicked
}

fn paint_traffic(
    painter: &egui::Painter,
    report: &FleetTelemetry,
    metric_rect: &impl Fn(f64, f64, f64, f64) -> Rect,
    project: &impl Fn(f64, f64) -> Pos2,
) {
    for destination in &report.destinations {
        let points: Vec<_> = destination
            .points
            .iter()
            .map(|point| project(point[0], point[1]))
            .collect();
        if points.len() >= 2 && points.iter().all(|point| point.is_finite()) {
            painter.extend(Shape::dashed_line(
                &points,
                Stroke::new(1.5, CHARGE_TEAL),
                5.0,
                3.0,
            ));
        }
        if let Some([x, y]) = destination.target {
            let target = project(x, y);
            paint_target(painter, target, CHARGE_TEAL);
            if let Some(label) = &destination.target_id {
                painter.text(
                    target + Vec2::new(0.0, -9.0),
                    Align2::CENTER_BOTTOM,
                    label,
                    FontId::proportional(11.0),
                    CHARGE_TEAL,
                );
            }
        }
    }
    for reservation in &report.reservations {
        let bounds = &reservation.bounds;
        let rect = metric_rect(
            bounds.min_x_m,
            bounds.min_y_m,
            bounds.max_x_m,
            bounds.max_y_m,
        );
        if rect.is_finite() && rect.is_positive() {
            painter.rect_filled(rect, 0.0, AMBER.gamma_multiply(0.28));
            painter.rect_stroke(rect, 0.0, Stroke::new(1.0, AMBER), StrokeKind::Inside);
        }
    }
    for route in &report.paths {
        let points: Vec<_> = route
            .points
            .iter()
            .map(|point| project(point[0], point[1]))
            .collect();
        if points.len() >= 2 && points.iter().all(|point| point.is_finite()) {
            let color = if route.accepted {
                LOGISTICS_BLUE
            } else {
                ALERT_RED
            };
            painter.extend(Shape::dashed_line(
                &points,
                Stroke::new(2.0, color),
                5.0,
                3.0,
            ));
        }
    }
}

pub(super) fn paint_target(painter: &egui::Painter, target: Pos2, color: Color32) {
    if target.is_finite() {
        painter.circle_stroke(target, 7.0, Stroke::new(1.4, color));
        painter.circle_filled(target, 2.0, color);
    }
}

pub(super) fn vehicle_color(category: VehicleCategory) -> Color32 {
    match category {
        VehicleCategory::Category1B => PICKER_YELLOW,
        VehicleCategory::Category5 => FORKLIFT_VIOLET,
    }
}
