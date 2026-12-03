mod aisle_editor;
mod catalog_panel;
mod editor;
mod form;
mod launcher;
mod layout_editor;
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
            self.twin
                .receive_orders(sequence, Err("Le backend est indisponible.".into()));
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

impl eframe::App for Workspace {
    fn ui(&mut self, ui: &mut egui::Ui, _frame: &mut eframe::Frame) {
        while let Ok(event) = self.monitor.events.try_recv() {
            match event {
                BackendEvent::Snapshot(snapshot) => {
                    self.state.receive_snapshot(snapshot);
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
                    self.editor = None;
                    self.synchronize_site();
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
                            if edit {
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
                        }
                        Err(error) => {
                            if let Some(editor) = &mut self.layout_editor {
                                editor.fail(error);
                            }
                        }
                    }
                }
                BackendEvent::Racks { sequence, result } => self.racks.receive(sequence, result),
                BackendEvent::Aisles { sequence, result } => self.aisles.receive(sequence, result),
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
                BackendEvent::TwinOrders { sequence, result } => {
                    if let Some(request) = self.twin.receive_orders(sequence, result) {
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

        if let (Some(editor), Some(site)) = (&mut self.layout_editor, self.state.site()) {
            match editor.show(ui.ctx(), site, self.aisles.rendered()) {
                Some(LayoutAction::Save(plan)) => {
                    self.layout_sequence += 1;
                    if self
                        .monitor
                        .commands
                        .send(BackendCommand::SaveLayout {
                            sequence: self.layout_sequence,
                            plan,
                        })
                        .is_err()
                    {
                        editor.fail("Le backend est indisponible.".to_owned());
                    }
                }
                Some(LayoutAction::Cancel) => self.layout_editor = None,
                None => {}
            }
        }
        if let Some(plan) = &self.saved_layout
            && let Some(request) = self.racks.show(ui.ctx(), plan)
        {
            self.send_rack_request(request);
        }
        if let Some(request) = self.aisles.show(ui.ctx()) {
            self.send_aisle_request(request);
        }
        let layout = self
            .layout_editor
            .as_ref()
            .map(|editor| &editor.draft)
            .or(self.saved_layout.as_ref());
        let open_layout = view::show(
            ui,
            &mut self.state,
            self.connection,
            &mut self.editor,
            view::LayoutView {
                plan: layout,
                editing: self.layout_editor.is_some(),
                loading: self.layout_loading,
                error: self
                    .layout_error
                    .as_deref()
                    .or(self.racks.error.as_deref())
                    .or(self.aisles.error.as_deref()),
                racks: &self.racks.patterns,
                preview: self.racks.preview(),
                configuration_busy: self.racks.busy()
                    || self.aisles.busy()
                    || self.validation.is_open()
                    || self.catalog.is_open(),
                aisles: self.aisles.rendered(),
                supervisor: &self.supervision,
            },
        );
        self.synchronize_site();
        match open_layout {
            Some(view::PlanAction::EditLayout(id)) => self.request_layout(id, true),
            Some(view::PlanAction::EditRacks) => {
                if let Some(layout) = &self.saved_layout {
                    self.racks.open(layout);
                }
            }
            Some(view::PlanAction::ConfigureAisles) if self.aisles.saved.is_some() => {
                self.aisles.open();
            }
            Some(view::PlanAction::ConfigureAisles) => self.request_aisles(),
            Some(view::PlanAction::ValidateSite(id)) => {
                let request = self.validation.begin(&id);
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
            Some(view::PlanAction::ToggleSupervision) => self.supervision.toggle(),
            Some(view::PlanAction::Supervision(action)) => {
                if let Some(request) = self.supervision.apply(action) {
                    self.send_supervision_request(request);
                }
            }
            Some(view::PlanAction::SimulateDemo) => self.open_twin(),
            None => {}
        }
        if self.supervision.enabled() {
            ui.ctx()
                .request_repaint_after(std::time::Duration::from_millis(120));
            if matches!(self.connection, ConnectionStatus::Available)
                && let Some(request) = self.supervision.poll()
            {
                self.send_supervision_request(request);
            }
        }
        self.validation.show(ui.ctx());
        self.catalog.show(ui.ctx());
        if let Some(request) = self.twin.show(ui.ctx()) {
            self.send_twin_simulation(request);
        }
        if let Some(editor) = &mut self.editor {
            let command = editor.show(ui.ctx()).map(|action| match action {
                SiteEditAction::Save(site) => BackendCommand::SaveSite(site),
                SiteEditAction::Preview(request) => BackendCommand::PreviewSite(request),
                SiteEditAction::Create(request) => BackendCommand::CreateGuidedSite(request),
            });
            if let Some(command) = command
                && self.monitor.commands.send(command).is_err()
            {
                editor.show_failure("Le backend est indisponible.".to_owned());
            }
            if editor.cancelled() {
                self.editor = None;
            }
        }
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
