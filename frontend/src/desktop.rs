mod editor;
mod launcher;
mod layout_editor;
mod network;
mod view;

use eframe::egui::{self, ViewportBuilder};

use crate::WINDOW_TITLE;
use crate::domain::{SiteDefinition, VehicleState, WarehouseSnapshot};
use crate::layout::SiteLayout;
use editor::SiteEditor;
use launcher::ManagedBackend;
use layout_editor::{LayoutAction, LayoutEditor};
use network::{BackendCommand, BackendEvent, BackendMonitor};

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
                }
                BackendEvent::SiteSaveFailed(error) => {
                    if let Some(editor) = &mut self.editor {
                        editor.show_failure(error);
                    }
                }
                BackendEvent::LayoutLoaded(result) => {
                    self.layout_loading = false;
                    match result {
                        Ok(layout)
                            if self
                                .state
                                .site()
                                .is_some_and(|site| site.id == layout.site_id) =>
                        {
                            self.saved_layout = Some(layout.clone());
                            self.layout_editor = Some(LayoutEditor::new(layout));
                        }
                        Ok(_) => {}
                        Err(error) => self.layout_error = Some(error),
                    }
                }
                BackendEvent::LayoutSaved(result) => match result {
                    Ok(layout) => {
                        self.saved_layout = Some(layout);
                        self.layout_editor = None;
                    }
                    Err(error) => {
                        if let Some(editor) = &mut self.layout_editor {
                            editor.fail(error);
                        }
                    }
                },
            }
        }

        if let Some(editor) = &mut self.layout_editor {
            match editor.show(ui.ctx()) {
                Some(LayoutAction::Save(plan)) => {
                    if self
                        .monitor
                        .commands
                        .send(BackendCommand::SaveLayout(plan))
                        .is_err()
                    {
                        editor.fail("Le backend est indisponible.".to_owned());
                    }
                }
                Some(LayoutAction::Cancel) => self.layout_editor = None,
                None => {}
            }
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
                error: self.layout_error.as_deref(),
            },
        );
        if let Some(site_id) = open_layout {
            self.layout_error = None;
            self.layout_loading = self
                .monitor
                .commands
                .send(BackendCommand::LoadLayout(site_id))
                .is_ok();
            if !self.layout_loading {
                self.layout_error = Some("Le backend est indisponible.".to_owned());
            }
        }
        if let Some(editor) = &mut self.editor {
            let command = editor.show(ui.ctx());
            if let Some(command) = command
                && self
                    .monitor
                    .commands
                    .send(BackendCommand::SaveSite(command))
                    .is_err()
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
            }))
        }),
    );
    drop(backend);
    result
}
