use std::net::SocketAddr;
use std::sync::mpsc::{self, Receiver, Sender};
use std::thread;
use std::time::Duration;

use eframe::egui::Context;
use tokio::sync::oneshot;

use crate::domain::WarehouseSnapshot;
use crate::transport::WarehouseClient;

pub enum BackendEvent {
    Snapshot(WarehouseSnapshot),
    Unavailable,
}

pub struct BackendMonitor {
    pub events: Receiver<BackendEvent>,
    stop: Option<oneshot::Sender<()>>,
}

impl BackendMonitor {
    pub fn start(context: Context) -> Self {
        let (sender, events) = mpsc::channel();
        let (stop, shutdown) = oneshot::channel();
        thread::spawn(move || {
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
                tokio::select! {
                    _ = shutdown => {},
                    _ = observe(&sender, &context) => {},
                }
            });
        });
        Self {
            events,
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

async fn observe(sender: &Sender<BackendEvent>, context: &Context) {
    let address = SocketAddr::from(([127, 0, 0, 1], 8000));
    let Ok(client) = WarehouseClient::new(address) else {
        send(sender, context, BackendEvent::Unavailable);
        return;
    };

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
