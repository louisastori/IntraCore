mod aisle_editor;
mod catalog_panel;
mod editor;
mod form;
mod launcher;
mod layout_editor;
mod navigation;
mod network;
mod plan_canvas;
mod rack_editor;
mod supervision_monitor;
mod twin_panel;
mod validation_report;
mod view;

use eframe::egui::{self, ViewportBuilder};

use crate::WINDOW_TITLE;
use crate::domain::{SiteDefinition, VehicleState, WarehouseSnapshot};
use crate::layout::SiteLayout;
use aisle_editor::{AisleOperation, AisleRequest, AisleWorkspace};
use catalog_panel::CatalogWorkspace;
use editor::{SiteEditAction, SiteEditor};
use launcher::ManagedBackend;
use layout_editor::{LayoutAction, LayoutEditor};
use navigation::{Destination, Navigation, Page};
use network::{BackendCommand, BackendEvent, BackendMonitor};
use rack_editor::{RackOperation, RackRequest, RackWorkspace};
use supervision_monitor::{SupervisionMonitor, SupervisionRequest};
use twin_panel::{TwinOrdersRequest, TwinPanel, TwinSimulationRequest};
use validation_report::ValidationWorkspace;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Source {
    Demo,
    Backend,
}

pub struct DesktopState {
    source: Source,
    demo: WarehouseSnapshot,
    backend: Option<WarehouseSnapshot>,
    site_id: Option<String>,
    vehicle_id: Option<String>,
}

impl DesktopState {
    pub fn demo() -> Result<Self, serde_json::Error> {
        let demo = serde_json::from_str(include_str!(
            "../../contracts/examples/warehouse-snapshot-v1.json"
        ))?;
        let mut state = Self {
            source: Source::Demo,
            demo,
            backend: None,
            site_id: None,
            vehicle_id: None,
        };
        state.select_first_site();
        Ok(state)
    }

    pub fn source(&self) -> Source {
        self.source
    }

    pub fn select_source(&mut self, source: Source) {
        if self.source != source {
            self.source = source;
            self.select_first_site();
        }
    }

    fn snapshot(&self) -> Option<&WarehouseSnapshot> {
        match self.source {
            Source::Demo => Some(&self.demo),
            Source::Backend => self.backend.as_ref(),
        }
    }

    fn select_first_site(&mut self) {
        self.site_id = self
            .snapshot()
            .and_then(|snapshot| snapshot.sites.first())
            .map(|site| site.id.clone());
        self.select_first_vehicle();
    }

    fn select_first_vehicle(&mut self) {
        let vehicle_id = self.vehicles().next().map(|vehicle| vehicle.id.clone());
        self.vehicle_id = vehicle_id;
    }

    pub fn site(&self) -> Option<&SiteDefinition> {
        let id = self.site_id.as_deref()?;
        self.snapshot()?.sites.iter().find(|site| site.id == id)
    }

    pub fn select_site(&mut self, id: &str) {
        if self
            .snapshot()
            .is_some_and(|snapshot| snapshot.sites.iter().any(|site| site.id == id))
            && self.site_id.as_deref() != Some(id)
        {
            self.site_id = Some(id.to_owned());
            self.select_first_vehicle();
        }
    }

    pub fn vehicles(&self) -> impl Iterator<Item = &VehicleState> {
        let site_id = self.site_id.as_deref();
        self.snapshot()
            .into_iter()
            .flat_map(|snapshot| &snapshot.vehicles)
            .filter(move |vehicle| Some(vehicle.site_id.as_str()) == site_id)
    }

    pub fn vehicle(&self) -> Option<&VehicleState> {
        let id = self.vehicle_id.as_deref()?;
        self.vehicles().find(|vehicle| vehicle.id == id)
    }

    pub fn select_vehicle(&mut self, id: &str) {
        if self.vehicles().any(|vehicle| vehicle.id == id) {
            self.vehicle_id = Some(id.to_owned());
        }
    }

    pub fn receive_snapshot(&mut self, snapshot: WarehouseSnapshot) {
        for demo_site in &mut self.demo.sites {
            if let Some(saved) = snapshot.sites.iter().find(|site| site.id == demo_site.id) {
                demo_site.clone_from(saved);
            }
        }
        self.backend = Some(snapshot);
        if self.source == Source::Backend {
            if self.site().is_none() {
                self.select_first_site();
            } else if self.vehicle().is_none() {
                self.select_first_vehicle();
            }
        }
    }
}

#[derive(Clone, Copy)]
enum ConnectionStatus {
    Checking,
    Available,
    Unavailable,
}

struct Workspace {
    state: DesktopState,
    monitor: BackendMonitor,
    connection: ConnectionStatus,
    open_backend: bool,
    navigation: Navigation,
    editor: Option<SiteEditor>,
    saved_layout: Option<SiteLayout>,
    layout_editor: Option<LayoutEditor>,
    layout_loading: bool,
    layout_error: Option<String>,
    layout_sequence: u64,
    site_requested: bool,
    racks: RackWorkspace,
    aisles: AisleWorkspace,
    validation: ValidationWorkspace,
    catalog: CatalogWorkspace,
    supervision: SupervisionMonitor,
    twin: TwinPanel,
}

impl Workspace {
    fn editor_pending(&self) -> bool {
        self.editor.as_ref().is_some_and(SiteEditor::busy)
            || self
                .layout_editor
                .as_ref()
                .is_some_and(|editor| editor.saving)
            || self.racks.editing() && self.racks.pending()
            || self.aisles.editing() && self.aisles.pending()
    }

    fn request_navigation(&mut self, destination: Destination) {
        let unchanged = match &destination {
            Destination::Page(page) => *page == self.navigation.page,
            Destination::Site(id) => self.state.site_id.as_ref() == Some(id),
            Destination::Source(source) => self.state.source() == *source,
        };
        if unchanged || self.editor_pending() {
            return;
        }
        let dirty = self.editor.as_ref().is_some_and(SiteEditor::dirty)
            || self
                .layout_editor
                .as_ref()
                .is_some_and(|editor| Some(&editor.draft) != self.saved_layout.as_ref())
            || self.racks.dirty()
            || self.aisles.dirty();
        if let Some(destination) = self.navigation.request(destination, dirty) {
            self.navigate(destination);
        }
    }

    fn navigate(&mut self, destination: Destination) {
        self.editor = None;
        self.layout_editor = None;
        if self.layout_loading {
            self.layout_sequence += 1;
            self.layout_loading = false;
        }
        self.racks.close();
        self.aisles.close();
        self.validation.close();
        self.catalog.close();
        self.twin.close();
        self.navigation.stay();
        self.navigation.page = match destination {
            Destination::Page(page) => page,
            Destination::Site(id) => {
                self.state.select_site(&id);
                Page::Overview
            }
            Destination::Source(source) => {
                self.state.select_source(source);
                Page::Overview
            }
        };
        self.synchronize_site();
        let site = self.state.site().cloned();
        match (self.navigation.page, site) {
            (Page::CreateSite, _) => self.editor = Some(SiteEditor::create()),
            (Page::EditSite, Some(site)) => self.editor = Some(SiteEditor::edit(site)),
            (Page::Layout, Some(site)) => self.request_layout(site.id, true),
            (Page::Racks, _) if self.racks.error.is_some() => self.request_racks(),
            (Page::Aisles, _) if self.aisles.saved.is_none() && !self.aisles.pending() => {
                self.request_aisles()
            }
            (Page::Validation, Some(site)) => {
                let request = self.validation.begin(&site.id);
                let sequence = request.sequence;
                if self
                    .monitor
                    .commands
                    .send(BackendCommand::ValidateSite(request))
                    .is_err()
                {
                    self.validation
                        .receive(sequence, Err("Le backend est indisponible.".into()));
                }
            }
            (Page::Supervision, _) => self.supervision.open(),
            (Page::Simulation, _) => self.open_twin(),
            _ => {}
        }
    }

    fn finish_edit(&mut self) {
        let destination = self
            .navigation
            .take_destination()
            .unwrap_or(Destination::Page(Page::Overview));
        self.navigate(destination);
    }

    fn send_site_action(&mut self, action: SiteEditAction) {
        let command = match action {
            SiteEditAction::Save(site) => BackendCommand::SaveSite(site),
            SiteEditAction::Preview(request) => BackendCommand::PreviewSite(request),
            SiteEditAction::Create(request) => BackendCommand::CreateGuidedSite(request),
        };
        if self.monitor.commands.send(command).is_err()
            && let Some(editor) = &mut self.editor
        {
            editor.show_failure("Le backend est indisponible.".into());
        }
    }

    fn save_layout(&mut self, plan: SiteLayout) {
        self.layout_sequence += 1;
        if self
            .monitor
            .commands
            .send(BackendCommand::SaveLayout {
                sequence: self.layout_sequence,
                plan,
            })
            .is_err()
            && let Some(editor) = &mut self.layout_editor
        {
            editor.fail("Le backend est indisponible.".into());
        }
    }

    fn save_draft(&mut self) {
        if let Some(action) = self.editor.as_mut().and_then(SiteEditor::save) {
            self.send_site_action(action);
        } else if let Some(plan) = self.layout_editor.as_mut().map(LayoutEditor::save) {
            self.save_layout(plan);
        } else if let Some(request) = self.racks.save() {
            self.send_rack_request(request);
        } else if let Some(request) = self.aisles.save() {
            self.send_aisle_request(request);
        }
    }

    fn show_leave_prompt(&mut self, ui: &mut egui::Ui) {
        if self.navigation.pending.is_none() {
            return;
        }
        ui.label("Modifications non enregistrées");
        let enabled = !self.editor_pending();
        ui.add_enabled_ui(enabled, |ui| {
            ui.horizontal_wrapped(|ui| {
                if ui.button("Enregistrer et continuer").clicked() {
                    self.save_draft();
                }
                if ui.button("Abandonner").clicked()
                    && let Some(destination) = self.navigation.take_destination()
                {
                    self.navigate(destination);
                }
                if ui.button("Rester").clicked() {
                    self.navigation.stay();
                }
            });
        });
        ui.separator();
    }

    fn show_page(&mut self, ui: &mut egui::Ui, page: Page) {
        match page {
            Page::CreateSite | Page::EditSite => {
                if let Some(editor) = &mut self.editor {
                    let action = editor.show(ui);
                    let cancelled = editor.cancelled();
                    if let Some(action) = action {
                        self.send_site_action(action);
                    }
                    if cancelled {
                        self.request_navigation(Destination::Page(Page::Overview));
                    }
                }
            }
            Page::Layout => {
                if let (Some(editor), Some(site)) = (&mut self.layout_editor, self.state.site()) {
                    match editor.show(ui, site, self.aisles.rendered()) {
                        Some(LayoutAction::Save(plan)) => self.save_layout(plan),
                        Some(LayoutAction::Cancel) => {
                            self.request_navigation(Destination::Page(Page::Overview))
                        }
                        None => {}
                    }
                } else if let Some(error) = &self.layout_error {
                    ui.colored_label(view::ALERT_RED, error);
                } else if self.layout_loading {
                    ui.label("Chargement du plan…");
                }
            }
            Page::Racks => {
                if !self.racks.editing()
                    && !self.racks.pending()
                    && self.racks.error.is_none()
                    && let Some(plan) = &self.saved_layout
                {
                    self.racks.open(plan);
                }
                if let Some(plan) = &self.saved_layout
                    && let Some(request) = self.racks.show(ui, plan)
                {
                    self.send_rack_request(request);
                }
                if !self.racks.editing() {
                    show_load_status(ui, self.racks.error.as_deref(), "Chargement des racks…");
                }
                if self.racks.preview().is_some() {
                    view::show_geometry_preview(ui, &self.state, &self.geometry());
                }
            }
            Page::Aisles => {
                if !self.aisles.editing() && !self.aisles.pending() {
                    self.aisles.open();
                }
                if let Some(request) = self.aisles.show(ui) {
                    self.send_aisle_request(request);
                }
                if !self.aisles.editing() {
                    show_load_status(ui, self.aisles.error.as_deref(), "Chargement des allées…");
                }
                if self.aisles.preview().is_some() {
                    view::show_geometry_preview(ui, &self.state, &self.geometry());
                }
            }
            Page::Validation => self.validation.show(ui),
            Page::Simulation => {
                let geometry = view::LayoutView {
                    plan: self.saved_layout.as_ref(),
                    racks: &self.racks.patterns,
                    preview: None,
                    aisles: self.aisles.saved.as_ref(),
                    supervisor: &self.supervision,
                };
                if let Some(request) = self.twin.show(ui, &geometry) {
                    self.send_twin_simulation(request);
                }
            }
            Page::Overview | Page::Supervision => {}
        }
    }

    fn geometry(&self) -> view::LayoutView<'_> {
        view::LayoutView {
            plan: self.saved_layout.as_ref(),
            racks: &self.racks.patterns,
            preview: self.racks.preview(),
            aisles: self.aisles.rendered(),
            supervisor: &self.supervision,
        }
    }

    fn send_rack_request(&mut self, request: RackRequest) {
        let sequence = request.sequence;
        if self
            .monitor
            .commands
            .send(BackendCommand::Racks(request))
            .is_err()
        {
            self.racks
                .receive(sequence, Err("Le backend est indisponible.".into()));
        }
    }

    fn request_racks(&mut self) {
        if let Some(request) = self.racks.begin(RackOperation::List) {
            self.send_rack_request(request);
        }
    }

    fn send_aisle_request(&mut self, request: AisleRequest) {
        let sequence = request.sequence;
        if self
            .monitor
            .commands
            .send(BackendCommand::Aisles(request))
            .is_err()
        {
            self.aisles
                .receive(sequence, Err("Le backend est indisponible.".into()));
        }
    }

    fn request_aisles(&mut self) {
        if let Some(request) = self.aisles.begin(AisleOperation::Load) {
            self.send_aisle_request(request);
        }
    }

    fn send_supervision_request(&mut self, request: SupervisionRequest) {
        let sequence = request.sequence;
        let operation = request.operation.clone();
        if self
            .monitor
            .commands
            .send(BackendCommand::LoadSupervision(request))
            .is_err()
        {
            self.supervision.receive(
                sequence,
                &operation,
                Err("Le backend est indisponible.".into()),
            );
        }
    }

    fn send_twin_orders(&mut self, request: TwinOrdersRequest) {
        let sequence = request.sequence;
        if self
            .monitor
            .commands
            .send(BackendCommand::LoadTwinOrders(request))
            .is_err()
        {
            self.twin.receive_options(
                sequence,
                Err("Le backend est indisponible.".into()),
                Ok(crate::fleet_telemetry::TrafficScenarios {
                    site_id: String::new(),
                    scenarios: Vec::new(),
                }),
            );
        }
    }

    fn send_twin_simulation(&mut self, request: TwinSimulationRequest) {
        let sequence = request.sequence;
        if self
            .monitor
            .commands
            .send(BackendCommand::SimulateOrder(request))
            .is_err()
        {
            self.twin
                .receive_simulation(sequence, Err("Le backend est indisponible.".into()));
        }
    }

    fn open_twin(&mut self) {
        let site_id = (self.state.source() == Source::Backend)
            .then(|| self.state.site().map(|site| site.id.clone()))
            .flatten();
        let (orders_req, sim_req) = self.twin.open(site_id.as_deref());
        if let Some(request) = orders_req {
            self.send_twin_orders(request);
        }
        if let Some(request) = sim_req {
            self.send_twin_simulation(request);
        }
    }

    fn request_layout(&mut self, id: String, edit: bool) {
        self.layout_sequence += 1;
        self.layout_error = None;
        let command = BackendCommand::LoadLayout {
            sequence: self.layout_sequence,
            id,
            edit,
        };
        let sent = self.monitor.commands.send(command).is_ok();
        self.layout_loading = edit && sent;
        if !sent {
            self.layout_error = Some("Le backend est indisponible.".to_owned());
        }
    }

    fn synchronize_site(&mut self) {
        let id = self.state.site().map(|site| site.id.clone());
        self.validation.select_site(id.as_deref());
        self.supervision.select_site(id.as_deref());
        let backend_site = (self.state.source() == Source::Backend)
            .then_some(id.as_deref())
            .flatten();
        if let Some(request) = self.twin.select_site(backend_site) {
            self.send_twin_orders(request);
        }
        if self.racks.select_site(id.as_deref()) {
            self.aisles.select_site(id.as_deref());
            self.layout_sequence += 1;
            self.saved_layout = None;
            self.layout_editor = None;
            self.layout_loading = false;
            self.layout_error = None;
            self.site_requested = false;
        }
        if !matches!(self.connection, ConnectionStatus::Available) {
            self.site_requested = false;
        } else if !self.site_requested
            && let Some(id) = id
        {
            self.site_requested = true;
            if self.layout_editor.is_none() && !self.layout_loading {
                self.request_layout(id, false);
            }
            if !self.racks.busy() {
                self.request_racks();
            }
            if !self.aisles.busy() {
                self.request_aisles();
            }
        }
    }
}

fn show_load_status(ui: &mut egui::Ui, error: Option<&str>, loading: &str) {
    if let Some(error) = error {
        ui.colored_label(view::ALERT_RED, error);
    } else {
        ui.label(loading);
    }
}

impl eframe::App for Workspace {
    fn ui(&mut self, ui: &mut egui::Ui, _frame: &mut eframe::Frame) {
        while let Ok(event) = self.monitor.events.try_recv() {
            match event {
                BackendEvent::Snapshot(snapshot) => {
                    self.state.receive_snapshot(snapshot);
                    if std::mem::take(&mut self.open_backend) {
                        self.state.select_source(Source::Backend);
                    }
                    self.connection = ConnectionStatus::Available;
                }
                BackendEvent::Unavailable => self.connection = ConnectionStatus::Unavailable,
                BackendEvent::SiteSaved {
                    snapshot,
                    id,
                    created,
                } => {
                    self.state.receive_snapshot(snapshot);
                    if created {
                        self.state.select_source(Source::Backend);
                    }
                    self.state.select_site(&id);
                    self.finish_edit();
                }
                BackendEvent::SiteSaveFailed(error) => {
                    if let Some(editor) = &mut self.editor {
                        editor.show_failure(error);
                    }
                }
                BackendEvent::SitePreview { key, result } => {
                    if let Some(editor) = &mut self.editor {
                        editor.show_preview(&key, result);
                    }
                }
                BackendEvent::LayoutLoaded {
                    sequence,
                    edit,
                    result,
                } if sequence == self.layout_sequence => {
                    self.layout_loading = false;
                    match result {
                        Ok(layout)
                            if self
                                .state
                                .site()
                                .is_some_and(|site| site.id == layout.site_id) =>
                        {
                            if edit && self.navigation.page == Page::Layout {
                                self.layout_editor = Some(LayoutEditor::new(layout.clone()));
                            }
                            self.saved_layout = Some(layout);
                        }
                        Ok(_) => {}
                        Err(error) => self.layout_error = Some(error),
                    }
                }
                BackendEvent::LayoutSaved { sequence, result }
                    if sequence == self.layout_sequence =>
                {
                    match result {
                        Ok(layout) => {
                            self.saved_layout = Some(layout);
                            self.layout_editor = None;
                            self.request_racks();
                            self.finish_edit();
                        }
                        Err(error) => {
                            if let Some(editor) = &mut self.layout_editor {
                                editor.fail(error);
                            }
                        }
                    }
                }
                BackendEvent::Racks { sequence, result } => {
                    let editing = self.racks.editing();
                    self.racks.receive(sequence, result);
                    if editing && !self.racks.editing() {
                        self.finish_edit();
                    }
                }
                BackendEvent::Aisles { sequence, result } => {
                    let editing = self.aisles.editing();
                    self.aisles.receive(sequence, result);
                    if editing && !self.aisles.editing() {
                        self.finish_edit();
                    }
                }
                BackendEvent::Validation { sequence, result } => {
                    self.validation.receive(sequence, result)
                }
                BackendEvent::Catalog { sequence, result } => {
                    self.catalog.receive(sequence, result)
                }
                BackendEvent::Supervision {
                    sequence,
                    operation,
                    result,
                } => self.supervision.receive(sequence, &operation, result),
                BackendEvent::TwinOrders {
                    sequence,
                    result,
                    traffic,
                } => {
                    if let Some(request) = self.twin.receive_options(sequence, result, traffic) {
                        self.send_twin_simulation(request);
                    }
                }
                BackendEvent::Twin { sequence, result } => {
                    self.twin.receive_simulation(sequence, result)
                }
                BackendEvent::LayoutLoaded { .. } | BackendEvent::LayoutSaved { .. } => {}
            }
        }
        self.synchronize_site();

        let racks_available = self.saved_layout.as_ref().is_some_and(|plan| {
            plan.elements
                .iter()
                .any(|zone| zone.kind == crate::layout::LayoutKind::RackArea)
        });
        let locked = self.editor_pending();
        match view::show_chrome(
            ui,
            &mut self.state,
            self.connection,
            view::Chrome {
                page: self.navigation.page,
                locked,
                racks_available,
                supervisor: &self.supervision,
            },
        ) {
            Some(view::PlanAction::Navigate(destination)) => self.request_navigation(destination),
            Some(view::PlanAction::OpenCatalog(operation)) => {
                let request = self.catalog.begin(operation);
                let sequence = request.sequence;
                if self
                    .monitor
                    .commands
                    .send(BackendCommand::LoadCatalog(request))
                    .is_err()
                {
                    self.catalog
                        .receive(sequence, Err("Le backend est indisponible.".into()));
                }
            }
            _ => {}
        }
        egui::CentralPanel::default()
            .frame(view::central_frame())
            .show(ui, |ui| {
                self.show_leave_prompt(ui);
                let page = self.navigation.page;
                if page != Page::Overview {
                    ui.horizontal_wrapped(|ui| {
                        ui.heading(page.label());
                        if page != Page::CreateSite
                            && page != Page::Supervision
                            && let Some(site) = self.state.site()
                        {
                            ui.label(&site.name);
                        }
                    });
                    ui.separator();
                }
                if matches!(page, Page::Overview | Page::Supervision) {
                    let geometry = view::LayoutView {
                        plan: self.saved_layout.as_ref(),
                        racks: &self.racks.patterns,
                        preview: None,
                        aisles: self.aisles.saved.as_ref(),
                        supervisor: &self.supervision,
                    };
                    let action = view::show_map_page(
                        ui,
                        &mut self.state,
                        self.connection,
                        &geometry,
                        page == Page::Supervision,
                    );
                    if let Some(view::PlanAction::Supervision(action)) = action
                        && let Some(request) = self.supervision.apply(action)
                    {
                        self.send_supervision_request(request);
                    }
                } else {
                    egui::ScrollArea::vertical()
                        .id_salt(page)
                        .show(ui, |ui| self.show_page(ui, page));
                }
            });
        if self.supervision.enabled() {
            ui.ctx()
                .request_repaint_after(std::time::Duration::from_millis(32));
            if matches!(self.connection, ConnectionStatus::Available)
                && let Some(request) = self.supervision.poll()
            {
                self.send_supervision_request(request);
            }
        }
        self.catalog.show(ui.ctx());
    }
}

pub fn launch() -> eframe::Result {
    let (backend, target) = ManagedBackend::start();
    let options = eframe::NativeOptions {
        viewport: ViewportBuilder::default()
            .with_inner_size([1210.0, 760.0])
            .with_min_inner_size([850.0, 540.0]),
        ..Default::default()
    };
    let result = eframe::run_native(
        WINDOW_TITLE,
        options,
        Box::new(move |context| {
            view::configure(&context.egui_ctx);
            Ok(Box::new(Workspace {
                state: DesktopState::demo()?,
                monitor: BackendMonitor::start(context.egui_ctx.clone(), target),
                connection: ConnectionStatus::Checking,
                open_backend: std::env::var_os("INTRACORE_OPEN_BACKEND")
                    .is_some_and(|value| value == "1"),
                navigation: Navigation::default(),
                editor: None,
                saved_layout: None,
                layout_editor: None,
                layout_loading: false,
                layout_error: None,
                layout_sequence: 0,
                site_requested: false,
                racks: RackWorkspace::default(),
                aisles: AisleWorkspace::default(),
                validation: ValidationWorkspace::default(),
                catalog: CatalogWorkspace::default(),
                supervision: SupervisionMonitor::default(),
                twin: TwinPanel::default(),
            }))
        }),
    );
    drop(backend);
    result
}
