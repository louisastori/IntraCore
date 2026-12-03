use std::error::Error;
use std::io;
use std::net::SocketAddr;
use std::time::Duration;

use futures_util::StreamExt;
use serde::de::DeserializeOwned;
use tokio::net::TcpStream;
use tokio_tungstenite::tungstenite::Message;
use tokio_tungstenite::{MaybeTlsStream, WebSocketStream, connect_async};

use crate::aisles::{AisleNetwork, AislePlan};
use crate::domain::{SiteDefinition, WarehouseSnapshot};
use crate::fleet_telemetry::{FleetTelemetry, TrafficReplay, TrafficScenarios};
use crate::guided_site::{GuidedSitePreview, GuidedSiteRequest, GuidedSiteResult};
use crate::layout::SiteLayout;
use crate::orders::SiteOrders;
use crate::racks::{RackParameters, RackPattern, SiteRacks};
use crate::twin_replay::TwinReplay;
use crate::validation::ValidationReport;
use crate::vehicle_catalog::{VehicleCatalog, VehicleProfile};

const CONNECTION_TIMEOUT: Duration = Duration::from_secs(3);

pub type StreamError = Box<dyn Error + Send + Sync>;

pub enum SiteCommand {
    Create(SiteDefinition),
    Update(SiteDefinition),
}

impl SiteCommand {
    pub fn site(&self) -> &SiteDefinition {
        match self {
            Self::Create(site) | Self::Update(site) => site,
        }
    }
}

pub struct WarehouseClient {
    address: SocketAddr,
    http: reqwest::Client,
}

impl WarehouseClient {
    pub fn new(address: SocketAddr) -> Result<Self, reqwest::Error> {
        let http = reqwest::Client::builder()
            .timeout(CONNECTION_TIMEOUT)
            .build()?;
        Ok(Self { address, http })
    }

    pub async fn fetch_snapshot(&self) -> Result<WarehouseSnapshot, reqwest::Error> {
        self.http
            .get(format!("http://{}/api/v1/snapshot", self.address))
            .send()
            .await?
            .error_for_status()?
            .json()
            .await
    }

    pub async fn connect_stream(&self) -> Result<SnapshotStream, StreamError> {
        let url = format!("ws://{}/api/v1/snapshot/stream", self.address);
        let (socket, _) = tokio::time::timeout(CONNECTION_TIMEOUT, connect_async(url)).await??;
        Ok(SnapshotStream { socket })
    }

    pub async fn save_site(&self, command: SiteCommand) -> Result<WarehouseSnapshot, String> {
        let request = match &command {
            SiteCommand::Create(_) => self.http.post(self.sites_url(&[])?),
            SiteCommand::Update(site) => self.http.put(self.sites_url(&[&site.id])?),
        };
        send_json(
            request.json(command.site()),
            "Le site est invalide. Vérifie le nom, l’identifiant et les dimensions.",
        )
        .await
    }

    pub async fn preview_site(
        &self,
        site: &GuidedSiteRequest,
    ) -> Result<GuidedSitePreview, String> {
        let url = self.sites_url(&["guided", "preview"])?;
        send_json(
            self.http.post(url).json(site),
            "Vérifie le nom et les dimensions.",
        )
        .await
    }

    pub async fn create_guided_site(
        &self,
        site: &GuidedSiteRequest,
    ) -> Result<GuidedSiteResult, String> {
        let url = self.sites_url(&["guided"])?;
        send_json(
            self.http.post(url).json(site),
            "Vérifie le nom et les dimensions.",
        )
        .await
    }

    pub async fn fetch_layout(&self, site_id: &str) -> Result<SiteLayout, String> {
        let url = self.sites_url(&[site_id, "layout"])?;
        send_json(self.http.get(url), "Le plan du site est invalide.").await
    }

    pub async fn validate_site(&self, site_id: &str) -> Result<ValidationReport, String> {
        let url = self.sites_url(&[site_id, "validation"])?;
        send_json(self.http.get(url), "Le rapport géométrique est invalide.").await
    }

    pub async fn fetch_supervision(&self, site_id: &str) -> Result<FleetTelemetry, String> {
        let url = self.sites_url(&[site_id, "simulation", "supervision"])?;
        send_json(self.http.get(url), "La télémétrie de flotte est invalide.").await
    }

    pub async fn fetch_traffic_scenarios(&self, site_id: &str) -> Result<TrafficScenarios, String> {
        let url = self.sites_url(&[site_id, "simulation", "scenarios"])?;
        send_json(
            self.http.get(url),
            "La liste des scénarios de trafic est invalide.",
        )
        .await
    }

    pub async fn replay_traffic(
        &self,
        site_id: &str,
        scenario: &str,
    ) -> Result<TrafficReplay, String> {
        let url = self.sites_url(&[site_id, "simulation", "scenarios", scenario, "replay"])?;
        send_json(
            self.http.post(url).timeout(Duration::from_secs(15)),
            "Le rejeu de trafic est invalide.",
        )
        .await
    }

    pub async fn start_autopilot(
        &self,
        site_id: &str,
        step_ms: u32,
    ) -> Result<FleetTelemetry, String> {
        let url = self.sites_url(&[site_id, "simulation", "autopilot", "start"])?;
        send_json(
            self.http
                .post(url)
                .json(&serde_json::json!({ "step_ms": step_ms })),
            "Impossible de démarrer la simulation des robots.",
        )
        .await
    }

    pub async fn step_autopilot(
        &self,
        site_id: &str,
        session_id: &str,
    ) -> Result<FleetTelemetry, String> {
        let url = self.sites_url(&[site_id, "simulation", "autopilot", "step"])?;
        send_json(
            self.http
                .post(url)
                .json(&serde_json::json!({ "session_id": session_id })),
            "Impossible de faire avancer la simulation.",
        )
        .await
    }

    pub async fn end_shift(
        &self,
        site_id: &str,
        session_id: &str,
    ) -> Result<FleetTelemetry, String> {
        let url = self.sites_url(&[site_id, "simulation", "autopilot", "end-shift"])?;
        send_json(
            self.http
                .post(url)
                .timeout(Duration::from_secs(15))
                .json(&serde_json::json!({"session_id": session_id})),
            "Impossible de démarrer le retour à la recharge.",
        )
        .await
    }

    pub async fn release_charging(
        &self,
        site_id: &str,
        session_id: &str,
        vehicle_id: &str,
    ) -> Result<FleetTelemetry, String> {
        let url = self.sites_url(&[site_id, "simulation", "autopilot", "charging", "release"])?;
        send_json(
            self.http
                .post(url)
                .json(&serde_json::json!({"session_id": session_id, "vehicle_id": vehicle_id})),
            "Impossible de libérer la place de recharge.",
        )
        .await
    }

    pub async fn stop_simulation(&self, site_id: &str, session_id: &str) -> Result<(), String> {
        let mut url = self.sites_url(&[site_id, "simulation"])?;
        url.query_pairs_mut().append_pair("session_id", session_id);
        let response = self
            .http
            .delete(url)
            .send()
            .await
            .map_err(|error| error.to_string())?;
        if response.status().is_success() {
            return Ok(());
        }
        Err(response_error(response, "Impossible d’arrêter la simulation.").await)
    }

    pub async fn simulate_demo(&self) -> Result<TwinReplay, String> {
        let url = self.api_url(&["simulation-demo"])?;
        send_json(self.http.get(url), "Le rapport de simulation est invalide.").await
    }

    pub async fn fetch_orders(&self, site_id: &str) -> Result<SiteOrders, String> {
        let url = self.sites_url(&[site_id, "orders"])?;
        send_json(
            self.http.get(url),
            "La liste des commandes du site est invalide.",
        )
        .await
    }

    pub async fn simulate_site_order(
        &self,
        site_id: &str,
        order_id: &str,
    ) -> Result<TwinReplay, String> {
        let url = self.sites_url(&[site_id, "orders", order_id, "simulation", "default"])?;
        send_json(
            self.http.post(url).timeout(Duration::from_secs(15)),
            "Le rapport de simulation est invalide.",
        )
        .await
    }

    pub async fn vehicle_models(&self) -> Result<VehicleCatalog, String> {
        let url = self.api_url(&["vehicle-models"])?;
        send_json(
            self.http.get(url),
            "Le catalogue des chariots est invalide.",
        )
        .await
    }

    pub async fn vehicle_model(&self, model_id: &str) -> Result<VehicleProfile, String> {
        let url = self.api_url(&["vehicle-models", model_id])?;
        send_json(self.http.get(url), "La fiche du chariot est invalide.").await
    }

    pub async fn save_layout(&self, plan: &SiteLayout) -> Result<SiteLayout, String> {
        let url = self.sites_url(&[&plan.site_id, "layout"])?;
        send_json(
            self.http.put(url).json(plan),
            "Vérifie les identifiants, les coordonnées et les dimensions des zones.",
        )
        .await
    }

    pub async fn fetch_aisles(&self, site_id: &str) -> Result<AisleNetwork, String> {
        let url = self.sites_url(&[site_id, "aisles"])?;
        send_json(self.http.get(url), INVALID_AISLES).await
    }

    pub async fn preview_aisles(&self, plan: &AislePlan) -> Result<AisleNetwork, String> {
        let url = self.sites_url(&[&plan.site_id, "aisles", "preview"])?;
        send_json(self.http.post(url).json(plan), INVALID_AISLES).await
    }

    pub async fn save_aisles(&self, plan: &AislePlan) -> Result<AisleNetwork, String> {
        let url = self.sites_url(&[&plan.site_id, "aisles"])?;
        send_json(self.http.put(url).json(plan), INVALID_AISLES).await
    }

    pub async fn fetch_racks(&self, site_id: &str) -> Result<SiteRacks, String> {
        let url = self.sites_url(&[site_id, "rack-patterns"])?;
        send_json(self.http.get(url), "La liste des racks est invalide.").await
    }

    pub async fn preview_racks(
        &self,
        site_id: &str,
        zone_id: &str,
        parameters: &RackParameters,
    ) -> Result<RackPattern, String> {
        let url = self.sites_url(&[site_id, "rack-patterns", zone_id, "preview"])?;
        send_json(
            self.http.post(url).json(parameters),
            INVALID_RACK_PARAMETERS,
        )
        .await
    }

    pub async fn save_racks(
        &self,
        site_id: &str,
        zone_id: &str,
        parameters: &RackParameters,
    ) -> Result<RackPattern, String> {
        let url = self.sites_url(&[site_id, "rack-patterns", zone_id])?;
        send_json(self.http.put(url).json(parameters), INVALID_RACK_PARAMETERS).await
    }

    pub async fn remove_racks(&self, site_id: &str, zone_id: &str) -> Result<(), String> {
        let url = self.sites_url(&[site_id, "rack-patterns", zone_id])?;
        let response = self
            .http
            .delete(url)
            .send()
            .await
            .map_err(|error| error.to_string())?;
        if response.status().is_success() {
            return Ok(());
        }
        Err(response_error(response, INVALID_RACK_PARAMETERS).await)
    }

    fn sites_url(&self, segments: &[&str]) -> Result<reqwest::Url, String> {
        let paths: Vec<_> = std::iter::once("sites")
            .chain(segments.iter().copied())
            .collect();
        self.api_url(&paths)
    }

    fn api_url(&self, segments: &[&str]) -> Result<reqwest::Url, String> {
        let base = format!("http://{}/api/v1", self.address);
        let mut url = reqwest::Url::parse(&base).map_err(|error| error.to_string())?;
        url.path_segments_mut()
            .map_err(|()| "Adresse du backend invalide.".to_owned())?
            .extend(segments.iter().copied());
        Ok(url)
    }
}

const INVALID_RACK_PARAMETERS: &str =
    "Vérifie les dimensions positives, les écarts, les décalages et l’ordre des niveaux.";
const INVALID_AISLES: &str = "Vérifie les identifiants uniques, les axes horizontaux ou verticaux et les largeurs positives.";

async fn send_json<T: DeserializeOwned>(
    request: reqwest::RequestBuilder,
    invalid_message: &str,
) -> Result<T, String> {
    let response = request.send().await.map_err(|error| error.to_string())?;
    let status = response.status();
    if status.is_success() {
        return response.json().await.map_err(|error| error.to_string());
    }
    Err(response_error(response, invalid_message).await)
}

async fn response_error(response: reqwest::Response, invalid_message: &str) -> String {
    let status = response.status();
    let body = response.json::<serde_json::Value>().await.ok();
    let detail = body.as_ref().and_then(|body| body.get("detail"));
    if let Some(message) = detail.and_then(serde_json::Value::as_str) {
        return message.to_owned();
    }
    if status == reqwest::StatusCode::UNPROCESSABLE_ENTITY {
        return invalid_message.to_owned();
    }
    format!("La requête a échoué ({status}).")
}

pub struct SnapshotStream {
    socket: WebSocketStream<MaybeTlsStream<TcpStream>>,
}

impl SnapshotStream {
    pub async fn next_snapshot(&mut self) -> Result<Option<WarehouseSnapshot>, StreamError> {
        while let Some(message) = self.socket.next().await {
            match message? {
                Message::Text(text) => return Ok(Some(serde_json::from_str(&text)?)),
                Message::Close(_) => return Ok(None),
                Message::Binary(_) => {
                    return Err(io::Error::new(
                        io::ErrorKind::InvalidData,
                        "expected a text snapshot",
                    )
                    .into());
                }
                _ => {}
            }
        }
        Ok(None)
    }
}
