use eframe::egui::{
    self, Align2, Color32, DragValue, FontId, Key, Pos2, Rect, Sense, Stroke, StrokeKind, Ui, Vec2,
};

use crate::aisles::{AisleKind, AisleNetwork};
use crate::domain::SiteDefinition;
use crate::layout::{AccessSide, LayoutElement, LayoutKind, SiteLayout};

use super::plan_canvas::PlanProjection;
use super::view::{
    AISLE_FILL, ALERT_RED, CHARGE_TEAL, LOGISTICS_BLUE, MAIN_RED, RACK_GREEN, paint_bay,
    paint_wrapping,
};

const KINDS: [LayoutKind; 8] = [
    LayoutKind::Receiving,
    LayoutKind::Dispatch,
    LayoutKind::RackArea,
    LayoutKind::Obstacle,
    LayoutKind::Wrapping,
    LayoutKind::Charging,
    LayoutKind::ChargingBay,
    LayoutKind::DockBay,
];
const MOVEMENT_M: f64 = 0.1;
const HANDLE_SIZE: f32 = 12.0;

enum Gesture {
    Draw {
        start: Pos2,
        end: Pos2,
        kind: LayoutKind,
    },
    Move {
        origin: [f64; 2],
        grab: [f64; 2],
    },
    Resize,
}

pub struct LayoutEditor {
    pub draft: SiteLayout,
    pub saving: bool,
    pub error: Option<String>,
    placement_warning: Option<&'static str>,
    selected: Option<String>,
    tool: Option<LayoutKind>,
    gesture: Option<Gesture>,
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
            placement_warning: None,
            selected: None,
            tool: None,
            gesture: None,
        }
    }

    pub fn fail(&mut self, message: String) {
        self.saving = false;
        self.error = Some(message);
    }

    pub fn save(&mut self) -> SiteLayout {
        self.saving = true;
        self.error = None;
        self.draft.clone()
    }

    pub fn show(
        &mut self,
        ui: &mut Ui,
        site: &SiteDefinition,
        aisles: Option<&AisleNetwork>,
    ) -> Option<LayoutAction> {
        let mut action = None;
        ui.add_enabled_ui(!self.saving, |ui| {
            ui.horizontal_wrapped(|ui| {
                if ui
                    .selectable_label(self.tool.is_none(), "Sélectionner")
                    .clicked()
                {
                    self.tool = None;
                    self.placement_warning = None;
                }
                for kind in KINDS {
                    if ui
                        .selectable_label(self.tool == Some(kind), kind.label())
                        .clicked()
                    {
                        self.tool = Some(kind);
                        self.placement_warning = None;
                    }
                }
            });
            if self.tool.is_some() {
                ui.label("Trace un rectangle sur le plan.");
            } else {
                ui.label("Sélectionne une zone pour la déplacer ou tirer son coin.");
            }
            self.canvas(ui, site, aisles);
            self.selection_controls(ui, [site.dimensions.length_m, site.dimensions.width_m]);
            if let Some(message) = self.placement_warning {
                ui.colored_label(ALERT_RED, message);
            }
            ui.separator();
            ui.horizontal(|ui| {
                if ui.button("Enregistrer le plan").clicked() {
                    action = Some(LayoutAction::Save(self.save()));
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
            ui.colored_label(ALERT_RED, error);
        }
        action
    }

    fn selected_zone(&self) -> Option<&LayoutElement> {
        let id = self.selected.as_deref()?;
        self.draft.elements.iter().find(|zone| zone.id == id)
    }

    fn replace_selected(&mut self, candidate: LayoutElement, limits: [f64; 2]) {
        let Some(id) = self.selected.as_deref() else {
            return;
        };
        let Some(old) = self.selected_zone() else {
            return;
        };
        let mut elements = self.draft.elements.clone();
        for zone in &mut elements {
            if zone.id == id {
                *zone = candidate.clone();
            } else if zone.parent_id.as_deref() == Some(id) {
                zone.x_m += candidate.x_m - old.x_m;
                zone.y_m += candidate.y_m - old.y_m;
                zone.parent_id = Some(candidate.id.clone());
            }
        }
        self.placement_warning = elements
            .iter()
            .find_map(|zone| placement_issue(&elements, zone, Some(&zone.id), limits));
        if self.placement_warning.is_none() {
            self.selected = Some(candidate.id);
            self.draft.elements = elements;
        }
    }

    fn move_selected(&mut self, [x, y]: [f64; 2], [length, width]: [f64; 2]) {
        if let Some(mut zone) = self.selected_zone().cloned() {
            zone.x_m = x.clamp(0.0, (length - zone.length_m).max(0.0));
            zone.y_m = y.clamp(0.0, (width - zone.width_m).max(0.0));
            self.replace_selected(zone, [length, width]);
        }
    }

    fn add_zone(&mut self, kind: LayoutKind, start: [f64; 2], end: [f64; 2], limits: [f64; 2]) {
        let mut candidate = self.draw_candidate(kind, start, end);
        self.placement_warning = placement_issue(&self.draft.elements, &candidate, None, limits);
        if self.placement_warning.is_some() {
            return;
        }
        let mut sequence = 1;
        let mut id = format!("zone-{sequence}");
        while self.draft.elements.iter().any(|zone| zone.id == id) {
            sequence += 1;
            id = format!("zone-{sequence}");
        }
        candidate.id.clone_from(&id);
        self.draft.elements.push(candidate);
        self.selected = Some(id);
        self.tool = None;
    }

    fn draw_candidate(&self, kind: LayoutKind, start: [f64; 2], end: [f64; 2]) -> LayoutElement {
        let mut zone = drawn_zone(kind, start, end);
        if kind.is_bay() {
            zone.parent_id = self
                .draft
                .elements
                .iter()
                .find(|parent| kind.parent_kind(parent.kind) && parent.contains(&zone))
                .map(|parent| parent.id.clone());
            zone.access_side = Some(AccessSide::West);
        }
        zone
    }

    fn select_zone(&mut self, projection: PlanProjection, pointer: Pos2) {
        self.placement_warning = None;
        self.selected = self
            .draft
            .elements
            .iter()
            .rev()
            .filter(|zone| zone.kind.is_bay())
            .find(|zone| zone_rect(projection, zone).contains(pointer))
            .or_else(|| {
                self.draft
                    .elements
                    .iter()
                    .rev()
                    .find(|zone| zone_rect(projection, zone).contains(pointer))
            })
            .map(|zone| zone.id.clone());
    }

    fn start_gesture(&mut self, projection: PlanProjection, start: Pos2) {
        if !projection.bounds.contains(start) {
            return;
        }
        self.placement_warning = None;
        if let Some(kind) = self.tool {
            self.gesture = Some(Gesture::Draw {
                start,
                end: start,
                kind,
            });
            return;
        }
        if self
            .selected_zone()
            .is_some_and(|zone| resize_handle(zone_rect(projection, zone)).contains(start))
        {
            self.gesture = Some(Gesture::Resize);
            return;
        }
        self.select_zone(projection, start);
        if let Some(zone) = self.selected_zone() {
            self.gesture = Some(Gesture::Move {
                origin: [zone.x_m, zone.y_m],
                grab: projection.metric(start),
            });
        }
    }

    fn move_gesture(&mut self, projection: PlanProjection, pointer: Pos2) {
        let [x, y] = projection.metric(pointer);
        let limits = [projection.length_m, projection.width_m];
        match &mut self.gesture {
            Some(Gesture::Draw { start, end, kind }) => {
                *end = projection.screen([x, y]);
                let values = (*kind, projection.metric(*start));
                let candidate = self.draw_candidate(values.0, values.1, [x, y]);
                if candidate.length_m > 0.0 && candidate.width_m > 0.0 {
                    self.placement_warning =
                        placement_issue(&self.draft.elements, &candidate, None, limits);
                }
            }
            Some(Gesture::Move { origin, grab }) => {
                let target = [origin[0] + x - grab[0], origin[1] + y - grab[1]];
                self.move_selected(target, limits);
            }
            Some(Gesture::Resize) => {
                if let Some(mut zone) = self.selected_zone().cloned() {
                    if x > zone.x_m {
                        zone.length_m = x - zone.x_m;
                    }
                    if y > zone.y_m {
                        zone.width_m = y - zone.y_m;
                    }
                    self.replace_selected(zone, limits);
                }
            }
            None => {}
        }
    }

    fn canvas(&mut self, ui: &mut Ui, site: &SiteDefinition, aisles: Option<&AisleNetwork>) {
        let (frame, response) = ui.allocate_exact_size(
            Vec2::new(ui.available_width(), 310.0),
            Sense::click_and_drag(),
        );
        response.widget_info(|| {
            egui::WidgetInfo::labeled(egui::Role::Canvas, response.enabled(), "Plan de dessin")
        });
        let Some(projection) = PlanProjection::new(
            frame.shrink(12.0),
            site.dimensions.length_m,
            site.dimensions.width_m,
        ) else {
            return;
        };
        if ui.is_enabled() {
            if response.drag_started()
                && let Some(start) = ui.input(|input| input.pointer.press_origin())
            {
                response.request_focus();
                self.start_gesture(projection, start);
            }
            if (response.dragged() || response.drag_stopped())
                && let Some(pointer) = ui.input(|input| input.pointer.latest_pos())
            {
                self.move_gesture(projection, pointer);
            }
            if response.drag_stopped()
                && let Some(Gesture::Draw { start, end, kind }) = self.gesture.take()
                && (start.x - end.x).abs() >= 4.0
                && (start.y - end.y).abs() >= 4.0
            {
                self.add_zone(
                    kind,
                    projection.metric(start),
                    projection.metric(end),
                    [projection.length_m, projection.width_m],
                );
            }
            if response.clicked()
                && self.tool.is_none()
                && let Some(pointer) = response.interact_pointer_pos()
            {
                response.request_focus();
                self.select_zone(projection, pointer);
            }
            if response.has_focus() {
                for (key, delta) in [
                    (Key::ArrowLeft, [-MOVEMENT_M, 0.0]),
                    (Key::ArrowRight, [MOVEMENT_M, 0.0]),
                    (Key::ArrowUp, [0.0, MOVEMENT_M]),
                    (Key::ArrowDown, [0.0, -MOVEMENT_M]),
                ] {
                    if ui.input(|input| input.key_pressed(key)) {
                        self.nudge(delta, [projection.length_m, projection.width_m]);
                    }
                }
            }
        }
        self.paint(ui, frame, projection, aisles);
    }

    fn paint(
        &self,
        ui: &Ui,
        frame: Rect,
        projection: PlanProjection,
        aisles: Option<&AisleNetwork>,
    ) {
        let painter = ui.painter_at(frame);
        let edge = Color32::from_rgb(77, 94, 126);
        painter.rect_filled(frame, 6.0, Color32::from_rgb(8, 15, 28));
        painter.rect_stroke(
            projection.bounds,
            0.0,
            Stroke::new(1.0, edge),
            StrokeKind::Inside,
        );
        if let Some(aisles) = aisles {
            for aisle in &aisles.aisles {
                let bounds = &aisle.bounds;
                let rect = projection.rectangle(
                    bounds.min_x_m,
                    bounds.min_y_m,
                    bounds.max_x_m - bounds.min_x_m,
                    bounds.max_y_m - bounds.min_y_m,
                );
                let color = match aisle.definition.kind {
                    AisleKind::Internal => AISLE_FILL,
                    AisleKind::Main => MAIN_RED.gamma_multiply(0.4),
                };
                painter.rect_filled(rect, 0.0, color);
            }
        }
        let clipped = painter.with_clip_rect(projection.bounds);
        for zone in self
            .draft
            .elements
            .iter()
            .filter(|zone| !zone.kind.is_bay())
            .chain(self.draft.elements.iter().filter(|zone| zone.kind.is_bay()))
        {
            let rect = zone_rect(projection, zone);
            if !rect.is_finite() || !rect.is_positive() {
                continue;
            }
            let color = match zone.kind {
                LayoutKind::Receiving | LayoutKind::Dispatch => LOGISTICS_BLUE,
                LayoutKind::RackArea => RACK_GREEN,
                LayoutKind::Obstacle => ALERT_RED,
                LayoutKind::Charging | LayoutKind::ChargingBay => CHARGE_TEAL,
                LayoutKind::DockBay | LayoutKind::Wrapping => Color32::WHITE,
            };
            let selected = self.selected.as_deref() == Some(&zone.id);
            if zone.kind.is_bay() {
                paint_bay(&clipped, rect, zone);
            } else if zone.kind == LayoutKind::Wrapping {
                paint_wrapping(&clipped, rect);
            } else {
                clipped.rect_filled(rect, 0.0, color.gamma_multiply(0.28));
            }
            if selected || (!zone.kind.is_bay() && zone.kind != LayoutKind::Wrapping) {
                clipped.rect_stroke(
                    rect,
                    0.0,
                    Stroke::new(if selected { 2.0 } else { 1.0 }, color),
                    StrokeKind::Inside,
                );
            }
            if !zone.kind.is_bay()
                && zone.kind != LayoutKind::Wrapping
                && rect.width() >= 48.0
                && rect.height() >= 16.0
            {
                clipped.text(
                    rect.center(),
                    Align2::CENTER_CENTER,
                    zone.kind.label(),
                    FontId::proportional(11.0),
                    color,
                );
            }
            if selected {
                painter.rect_filled(resize_handle(rect), 2.0, color);
            }
        }
        if let Some(Gesture::Draw { start, end, .. }) = &self.gesture
            && self.placement_warning.is_none()
        {
            clipped.rect_stroke(
                Rect::from_two_pos(*start, *end),
                0.0,
                Stroke::new(2.0, Color32::WHITE),
                StrokeKind::Inside,
            );
        }
    }

    fn nudge(&mut self, [dx, dy]: [f64; 2], limits: [f64; 2]) {
        if let Some(zone) = self.selected_zone() {
            self.move_selected([zone.x_m + dx, zone.y_m + dy], limits);
        }
    }

    fn selection_controls(&mut self, ui: &mut Ui, limits: [f64; 2]) {
        if self.selected_zone().is_none() {
            return;
        }
        ui.horizontal_wrapped(|ui| {
            for (label, delta) in [
                ("Gauche", [-MOVEMENT_M, 0.0]),
                ("Droite", [MOVEMENT_M, 0.0]),
                ("Haut", [0.0, MOVEMENT_M]),
                ("Bas", [0.0, -MOVEMENT_M]),
            ] {
                if ui
                    .button(label)
                    .on_hover_text("Déplacer de 0,1 m")
                    .clicked()
                {
                    self.nudge(delta, limits);
                }
            }
            if ui.button("Retirer la zone").clicked()
                && let Some(id) = self.selected.take()
            {
                self.draft
                    .elements
                    .retain(|zone| zone.id != id && zone.parent_id.as_deref() != Some(&id));
                self.placement_warning = None;
            }
        });
        if let Some(mut zone) = self.selected_zone().cloned() {
            ui.horizontal_wrapped(|ui| {
                coordinate(ui, "Longueur", &mut zone.length_m);
                coordinate(ui, "Largeur", &mut zone.width_m);
            });
            if zone.kind.is_bay() {
                ui.horizontal_wrapped(|ui| {
                    ui.label("Accès");
                    for side in [
                        AccessSide::West,
                        AccessSide::East,
                        AccessSide::South,
                        AccessSide::North,
                    ] {
                        ui.selectable_value(&mut zone.access_side, Some(side), side.label());
                    }
                });
            }
            egui::CollapsingHeader::new("Réglages avancés").show(ui, |ui| {
                let label = ui.label("Identifiant de la zone");
                ui.text_edit_singleline(&mut zone.id).labelled_by(label.id);
                egui::ComboBox::from_id_salt("zone_type")
                    .selected_text(zone.kind.label())
                    .show_ui(ui, |ui| {
                        let is_bay = zone.kind.is_bay();
                        for kind in KINDS.into_iter().filter(|kind| !kind.is_bay() && !is_bay) {
                            ui.selectable_value(&mut zone.kind, kind, kind.label());
                        }
                    });
                coordinate(ui, "X", &mut zone.x_m);
                coordinate(ui, "Y", &mut zone.y_m);
            });
            if self.selected_zone() != Some(&zone) {
                self.replace_selected(zone, limits);
            }
        }
    }
}

fn drawn_zone(kind: LayoutKind, start: [f64; 2], end: [f64; 2]) -> LayoutElement {
    LayoutElement {
        id: String::new(),
        kind,
        x_m: start[0].min(end[0]),
        y_m: start[1].min(end[1]),
        length_m: (start[0] - end[0]).abs(),
        width_m: (start[1] - end[1]).abs(),
        parent_id: None,
        access_side: None,
    }
}

fn placement_issue(
    zones: &[LayoutElement],
    candidate: &LayoutElement,
    previous_id: Option<&str>,
    limits: [f64; 2],
) -> Option<&'static str> {
    if !candidate.fits_in(limits) {
        return Some("La zone doit tenir dans le bâtiment et avoir des dimensions positives.");
    }
    if candidate.kind.is_bay() && !zones.iter().any(|zone| zone.supports(candidate)) {
        return Some("L’emplacement doit tenir dans un quai ou une zone de recharge compatible.");
    }
    if zones
        .iter()
        .any(|zone| previous_id != Some(zone.id.as_str()) && candidate.conflicts_with(zone))
    {
        return Some("Les zones peuvent se toucher. Leurs surfaces doivent rester séparées.");
    }
    None
}

fn zone_rect(projection: PlanProjection, zone: &LayoutElement) -> Rect {
    projection.rectangle(zone.x_m, zone.y_m, zone.length_m, zone.width_m)
}

fn resize_handle(rect: Rect) -> Rect {
    Rect::from_center_size(rect.right_top(), Vec2::splat(HANDLE_SIZE))
}

fn coordinate(ui: &mut Ui, label: &str, value: &mut f64) {
    ui.horizontal(|ui| {
        let name = ui.label(label);
        ui.add(DragValue::new(value).speed(0.1).suffix(" m"))
            .labelled_by(name.id);
    });
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn drawing_a_bay_attaches_it_and_parent_movement_keeps_the_offset() {
        let plan = serde_json::from_value(serde_json::json!({"schema_version":"1", "site_id":"test", "elements":[
            {"id":"quai", "kind":"dispatch", "x_m":4.0, "y_m":2.0, "length_m":6.0, "width_m":5.0}
        ]})).unwrap();
        let mut editor = LayoutEditor::new(plan);
        editor.add_zone(LayoutKind::DockBay, [5.0, 3.0], [8.0, 4.5], [20.0, 12.0]);
        let bay = editor.selected_zone().unwrap();
        assert_eq!(bay.parent_id.as_deref(), Some("quai"));
        assert_eq!(bay.access_side, Some(AccessSide::West));
        editor.selected = Some("quai".into());
        editor.move_selected([6.0, 3.0], [20.0, 12.0]);
        assert_eq!(editor.draft.elements[1].x_m, 7.0);
        assert_eq!(editor.draft.elements[1].y_m, 4.0);
    }
    use crate::domain::SchemaVersion;

    #[test]
    fn selection_survives_reordering_and_movement_stays_inside() {
        let zone = LayoutElement {
            id: "zone-1".into(),
            kind: LayoutKind::Dispatch,
            x_m: 2.0,
            y_m: 1.0,
            length_m: 3.0,
            width_m: 2.0,
            parent_id: None,
            access_side: None,
        };
        let mut editor = LayoutEditor::new(SiteLayout {
            schema_version: SchemaVersion::V1,
            site_id: "site-demo".into(),
            elements: vec![
                zone.clone(),
                LayoutElement {
                    id: "zone-2".into(),
                    ..zone
                },
            ],
        });
        editor.selected = Some("zone-1".into());
        editor.draft.elements.reverse();
        editor.move_selected([100.0, -100.0], [10.0, 8.0]);
        let selected = editor.selected_zone().unwrap();
        assert_eq!(selected.id, "zone-1");
        assert_eq!([selected.x_m, selected.y_m], [7.0, 0.0]);
        assert_eq!(editor.draft.elements[0].x_m, 2.0);
    }

    #[test]
    fn a_pointer_can_move_a_selected_zone_and_resize_its_upper_corner() {
        let frame = Rect::from_min_size(Pos2::ZERO, Vec2::new(480.0, 320.0));
        let projection = PlanProjection::new(frame, 12.0, 8.0).unwrap();
        let mut editor = LayoutEditor::new(SiteLayout {
            schema_version: SchemaVersion::V1,
            site_id: "site-demo".into(),
            elements: Vec::new(),
        });
        editor.add_zone(LayoutKind::Receiving, [2.0, 6.0], [6.0, 3.0], [12.0, 8.0]);
        editor.start_gesture(projection, projection.screen([4.0, 4.5]));
        editor.move_gesture(projection, projection.screen([6.0, 5.5]));
        editor.gesture.take();
        let zone = editor.selected_zone().unwrap();
        assert_eq!([zone.x_m, zone.y_m], [4.0, 4.0]);
        editor.start_gesture(projection, projection.screen([8.0, 7.0]));
        editor.move_gesture(projection, projection.screen([9.0, 7.5]));
        let zone = editor.selected_zone().unwrap();
        assert_eq!([zone.length_m, zone.width_m], [5.0, 3.5]);
    }

    #[test]
    fn drawing_moving_and_resizing_respect_adjacent_zones() {
        let frame = Rect::from_min_size(Pos2::ZERO, Vec2::new(480.0, 320.0));
        let projection = PlanProjection::new(frame, 12.0, 8.0).unwrap();
        let mut editor = LayoutEditor::new(SiteLayout {
            schema_version: SchemaVersion::V1,
            site_id: "site-demo".into(),
            elements: Vec::new(),
        });
        let limits = [12.0, 8.0];
        editor.add_zone(LayoutKind::RackArea, [5.0, 1.0], [8.0, 4.0], limits);
        editor.add_zone(LayoutKind::Receiving, [6.0, 2.0], [9.0, 4.0], limits);
        assert_eq!(editor.draft.elements.len(), 1);
        editor.add_zone(LayoutKind::Receiving, [2.0, 1.0], [5.0, 4.0], limits);
        assert_eq!(editor.draft.elements.len(), 2);
        editor.move_selected([3.0, 1.0], [12.0, 8.0]);
        assert_eq!(editor.selected_zone().unwrap().x_m, 2.0);
        editor.start_gesture(projection, projection.screen([5.0, 4.0]));
        editor.move_gesture(projection, projection.screen([6.0, 4.0]));
        assert_eq!(editor.selected_zone().unwrap().length_m, 3.0);
    }

    #[test]
    fn wrapping_fits_inside_dispatch_and_numeric_edits_stay_in_bounds() {
        let limits = [12.0, 8.0];
        let mut editor = LayoutEditor::new(SiteLayout {
            schema_version: SchemaVersion::V1,
            site_id: "site-demo".into(),
            elements: Vec::new(),
        });
        editor.add_zone(LayoutKind::Dispatch, [7.0, 1.0], [12.0, 8.0], limits);
        editor.add_zone(LayoutKind::Wrapping, [10.0, 2.0], [11.0, 3.0], limits);
        assert_eq!(editor.draft.elements.len(), 2);
        let original = editor.selected_zone().unwrap().clone();
        editor.replace_selected(
            LayoutElement {
                x_m: 6.5,
                ..original.clone()
            },
            limits,
        );
        assert_eq!(editor.selected_zone(), Some(&original));
        editor.replace_selected(
            LayoutElement {
                length_m: 3.0,
                ..original.clone()
            },
            limits,
        );
        assert_eq!(editor.selected_zone(), Some(&original));
    }
}
