use std::sync::mpsc::{self, Receiver, Sender};
use std::thread;
use std::time::Duration;

use eframe::egui::Context;
use tokio::sync::{mpsc as async_mpsc, oneshot};

use crate::domain::WarehouseSnapshot;
use crate::layout::SiteLayout;
use crate::transport::{SiteCommand, WarehouseClient};

use super::launcher::BackendTarget;

pub enum BackendEvent {
    Snapshot(WarehouseSnapshot),
    Unavailable,
    SiteSaved {
        snapshot: WarehouseSnapshot,
        id: String,
        created: bool,
    },
    SiteSaveFailed(String),
    LayoutLoaded(Result<SiteLayout, String>),
    LayoutSaved(Result<SiteLayout, String>),
}

pub enum BackendCommand {
    SaveSite(SiteCommand),
    LoadLayout(String),
    SaveLayout(SiteLayout),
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
            BackendCommand::LoadLayout(id) => {
                BackendEvent::LayoutLoaded(client.fetch_layout(&id).await)
            }
            BackendCommand::SaveLayout(plan) => {
                BackendEvent::LayoutSaved(client.save_layout(&plan).await)
            }
        };
        if !send(sender, context, event) {
            return;
        }
    }
}
