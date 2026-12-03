use std::sync::mpsc::{self, Receiver, Sender};
use std::thread;
use std::time::Duration;

use eframe::egui::Context;
use tokio::sync::{mpsc as async_mpsc, oneshot};

use crate::aisles::AisleNetwork;
use crate::domain::WarehouseSnapshot;
use crate::fleet_telemetry::{FleetTelemetry, TrafficScenarios};
use crate::guided_site::{GuidedSitePreview, GuidedSiteRequest};
use crate::layout::SiteLayout;
use crate::orders::SiteOrders;
use crate::transport::{SiteCommand, WarehouseClient};
use crate::validation::ValidationReport;
use crate::vehicle_catalog::VehicleProfile;

use super::aisle_editor::{AisleOperation, AisleRequest};
use super::catalog_panel::{CatalogOperation, CatalogRequest};
use super::launcher::BackendTarget;
use super::rack_editor::{RackOperation, RackRequest, RackResult};
use super::supervision_monitor::{SupervisionOperation, SupervisionRequest};
use super::twin_panel::{TwinOrdersRequest, TwinResult, TwinSimulationRequest, TwinTarget};
use super::validation_report::ValidationRequest;

pub enum BackendEvent {
    Snapshot(WarehouseSnapshot),
    Unavailable,
    SiteSaved {
        snapshot: WarehouseSnapshot,
        id: String,
        created: bool,
    },
    SiteSaveFailed(String),
    SitePreview {
        key: String,
        result: Result<Box<GuidedSitePreview>, String>,
    },
    LayoutLoaded {
        sequence: u64,
        edit: bool,
        result: Result<SiteLayout, String>,
    },
    LayoutSaved {
        sequence: u64,
        result: Result<SiteLayout, String>,
    },
    Racks {
        sequence: u64,
        result: Result<RackResult, String>,
    },
    Aisles {
        sequence: u64,
        result: Result<AisleNetwork, String>,
    },
    Validation {
        sequence: u64,
        result: Result<ValidationReport, String>,
    },
    Catalog {
        sequence: u64,
        result: Result<Vec<VehicleProfile>, String>,
    },
    Supervision {
        sequence: u64,
        operation: SupervisionOperation,
        result: Result<Option<FleetTelemetry>, String>,
    },
    TwinOrders {
        sequence: u64,
        result: Result<SiteOrders, String>,
        traffic: Result<TrafficScenarios, String>,
    },
    Twin {
        sequence: u64,
        result: Result<TwinResult, String>,
    },
}

pub enum BackendCommand {
    SaveSite(SiteCommand),
    PreviewSite(GuidedSiteRequest),
    CreateGuidedSite(GuidedSiteRequest),
    LoadLayout {
        sequence: u64,
        id: String,
        edit: bool,
    },
    SaveLayout {
        sequence: u64,
        plan: SiteLayout,
    },
    Racks(RackRequest),
    Aisles(AisleRequest),
    ValidateSite(ValidationRequest),
    LoadCatalog(CatalogRequest),
    LoadSupervision(SupervisionRequest),
    LoadTwinOrders(TwinOrdersRequest),
    SimulateOrder(TwinSimulationRequest),
}

pub struct BackendMonitor {
    pub events: Receiver<BackendEvent>,
    pub commands: async_mpsc::UnboundedSender<BackendCommand>,
    stop: Option<oneshot::Sender<()>>,
}

impl BackendMonitor {
    pub fn start(context: Context, target: BackendTarget) -> Self {
        let (sender, events) = mpsc::channel();
        let (stop, shutdown) = oneshot::channel();
        let (commands, mut requests) = async_mpsc::unbounded_channel();
        thread::spawn(move || {
            let Some(address) = target.resolve() else {
                send(&sender, &context, BackendEvent::Unavailable);
                return;
            };
            let runtime = match tokio::runtime::Builder::new_current_thread()
                .enable_all()
                .build()
            {
                Ok(runtime) => runtime,
                Err(_) => {
                    send(&sender, &context, BackendEvent::Unavailable);
                    return;
                }
            };
            runtime.block_on(async {
                let Ok(client) = WarehouseClient::new(address) else {
                    send(&sender, &context, BackendEvent::Unavailable);
                    return;
                };
                tokio::select! {
                    _ = shutdown => {},
                    _ = observe(&client, &sender, &context) => {},
                    _ = handle_commands(&client, &mut requests, &sender, &context) => {},
                }
            });
        });
        Self {
            events,
            commands,
            stop: Some(stop),
        }
    }
}

impl Drop for BackendMonitor {
    fn drop(&mut self) {
        if let Some(stop) = self.stop.take() {
            let _ = stop.send(());
        }
    }
}

fn send(sender: &Sender<BackendEvent>, context: &Context, event: BackendEvent) -> bool {
    if sender.send(event).is_err() {
        return false;
    }
    context.request_repaint();
    true
}

async fn observe(client: &WarehouseClient, sender: &Sender<BackendEvent>, context: &Context) {
    loop {
        if let Ok(snapshot) = client.fetch_snapshot().await {
            if !send(sender, context, BackendEvent::Snapshot(snapshot)) {
                return;
            }
            if let Ok(mut stream) = client.connect_stream().await {
                while let Ok(Some(snapshot)) = stream.next_snapshot().await {
                    if !send(sender, context, BackendEvent::Snapshot(snapshot)) {
                        return;
                    }
                }
            }
        }
        if !send(sender, context, BackendEvent::Unavailable) {
            return;
        }
        tokio::time::sleep(Duration::from_secs(2)).await;
    }
}

async fn handle_commands(
    client: &WarehouseClient,
    requests: &mut async_mpsc::UnboundedReceiver<BackendCommand>,
    sender: &Sender<BackendEvent>,
    context: &Context,
) {
    while let Some(request) = requests.recv().await {
        let event = match request {
            BackendCommand::SaveSite(change) => {
                let id = change.site().id.clone();
                let created = matches!(&change, SiteCommand::Create(_));
                match client.save_site(change).await {
                    Ok(snapshot) => BackendEvent::SiteSaved {
                        snapshot,
                        id,
                        created,
                    },
                    Err(error) => BackendEvent::SiteSaveFailed(error),
                }
            }
            BackendCommand::PreviewSite(request) => {
                let result = client.preview_site(&request).await.map(Box::new);
                BackendEvent::SitePreview {
                    key: request.creation_key,
                    result,
                }
            }
            BackendCommand::CreateGuidedSite(request) => {
                match client.create_guided_site(&request).await {
                    Ok(result) => BackendEvent::SiteSaved {
                        snapshot: result.snapshot,
                        id: result.site_id,
                        created: true,
                    },
                    Err(error) => BackendEvent::SiteSaveFailed(error),
                }
            }
            BackendCommand::LoadLayout { sequence, id, edit } => BackendEvent::LayoutLoaded {
                result: client.fetch_layout(&id).await,
                sequence,
                edit,
            },
            BackendCommand::SaveLayout { sequence, plan } => BackendEvent::LayoutSaved {
                sequence,
                result: client.save_layout(&plan).await,
            },
            BackendCommand::Racks(request) => {
                let result = handle_racks(client, &request.site_id, request.operation).await;
                BackendEvent::Racks {
                    sequence: request.sequence,
                    result,
                }
            }
            BackendCommand::Aisles(request) => {
                let result = match request.operation {
                    AisleOperation::Load => client.fetch_aisles(&request.site_id).await,
                    AisleOperation::Preview(plan) => client.preview_aisles(&plan).await,
                    AisleOperation::Save(plan) => client.save_aisles(&plan).await,
                };
                BackendEvent::Aisles {
                    sequence: request.sequence,
                    result,
                }
            }
            BackendCommand::ValidateSite(request) => BackendEvent::Validation {
                sequence: request.sequence,
                result: client.validate_site(&request.site_id).await,
            },
            BackendCommand::LoadSupervision(request) => {
                let operation = request.operation;
                let result = match &operation {
                    SupervisionOperation::Poll => {
                        client.fetch_supervision(&request.site_id).await.map(Some)
                    }
                    SupervisionOperation::StartAutopilot => client
                        .start_autopilot(&request.site_id, 250)
                        .await
                        .map(Some),
                    SupervisionOperation::StepAutopilot(session_id) => client
                        .step_autopilot(&request.site_id, session_id)
                        .await
                        .map(Some),
                    SupervisionOperation::EndShift(session_id) => client
                        .end_shift(&request.site_id, session_id)
                        .await
                        .map(Some),
                    SupervisionOperation::ReleaseCharging {
                        session_id,
                        vehicle_id,
                    } => client
                        .release_charging(&request.site_id, session_id, vehicle_id)
                        .await
                        .map(Some),
                    SupervisionOperation::StopSession(session_id) => client
                        .stop_simulation(&request.site_id, session_id)
                        .await
                        .map(|()| None),
                };
                BackendEvent::Supervision {
                    sequence: request.sequence,
                    operation,
                    result,
                }
            }
            BackendCommand::LoadTwinOrders(request) => {
                let (result, traffic) = tokio::join!(
                    client.fetch_orders(&request.site_id),
                    client.fetch_traffic_scenarios(&request.site_id)
                );
                BackendEvent::TwinOrders {
                    sequence: request.sequence,
                    result,
                    traffic,
                }
            }
            BackendCommand::SimulateOrder(request) => {
                let result = match request.target {
                    TwinTarget::Demo => client
                        .simulate_demo()
                        .await
                        .map(|replay| TwinResult::Order(Box::new(replay))),
                    TwinTarget::SiteOrder { site_id, order_id } => client
                        .simulate_site_order(&site_id, &order_id)
                        .await
                        .map(|replay| TwinResult::Order(Box::new(replay))),
                    TwinTarget::Traffic {
                        site_id,
                        scenario_id,
                    } => client
                        .replay_traffic(&site_id, &scenario_id)
                        .await
                        .map(TwinResult::Traffic),
                };
                BackendEvent::Twin {
                    sequence: request.sequence,
                    result,
                }
            }
            BackendCommand::LoadCatalog(request) => {
                let result = match request.operation {
                    CatalogOperation::List => client
                        .vehicle_models()
                        .await
                        .map(|catalog| catalog.profiles),
                    CatalogOperation::Model(id) => {
                        client.vehicle_model(&id).await.map(|profile| vec![profile])
                    }
                };
                BackendEvent::Catalog {
                    sequence: request.sequence,
                    result,
                }
            }
        };
        if !send(sender, context, event) {
            return;
        }
    }
}

async fn handle_racks(
    client: &WarehouseClient,
    site: &str,
    operation: RackOperation,
) -> Result<RackResult, String> {
    match operation {
        RackOperation::List => client.fetch_racks(site).await.map(RackResult::Listed),
        RackOperation::Preview(zone, parameters) => client
            .preview_racks(site, &zone, &parameters)
            .await
            .map(RackResult::Preview),
        RackOperation::Save(zone, parameters) => client
            .save_racks(site, &zone, &parameters)
            .await
            .map(RackResult::Saved),
        RackOperation::Remove(zone) => {
            client.remove_racks(site, &zone).await?;
            Ok(RackResult::Removed(zone))
        }
    }
}
