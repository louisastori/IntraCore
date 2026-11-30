use std::error::Error;
use std::io;
use std::net::SocketAddr;
use std::time::Duration;

use futures_util::StreamExt;
use serde::de::DeserializeOwned;
use tokio::net::TcpStream;
use tokio_tungstenite::tungstenite::Message;
use tokio_tungstenite::{MaybeTlsStream, WebSocketStream, connect_async};

use crate::domain::{SiteDefinition, WarehouseSnapshot};
use crate::layout::SiteLayout;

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

    pub async fn fetch_layout(&self, site_id: &str) -> Result<SiteLayout, String> {
        let url = self.sites_url(&[site_id, "layout"])?;
        send_json(self.http.get(url), "Le plan du site est invalide.").await
    }

    pub async fn save_layout(&self, plan: &SiteLayout) -> Result<SiteLayout, String> {
        let url = self.sites_url(&[&plan.site_id, "layout"])?;
        send_json(
            self.http.put(url).json(plan),
            "Vérifie les identifiants, les coordonnées et les dimensions des zones.",
        )
        .await
    }

    fn sites_url(&self, segments: &[&str]) -> Result<reqwest::Url, String> {
        let base = format!("http://{}/api/v1/sites", self.address);
        let mut url = reqwest::Url::parse(&base).map_err(|error| error.to_string())?;
        url.path_segments_mut()
            .map_err(|()| "Adresse du backend invalide.".to_owned())?
            .extend(segments.iter().copied());
        Ok(url)
    }
}

async fn send_json<T: DeserializeOwned>(
    request: reqwest::RequestBuilder,
    invalid_message: &str,
) -> Result<T, String> {
    let response = request.send().await.map_err(|error| error.to_string())?;
    let status = response.status();
    if status.is_success() {
        return response.json().await.map_err(|error| error.to_string());
    }
    let body = response.json::<serde_json::Value>().await.ok();
    let detail = body.as_ref().and_then(|body| body.get("detail"));
    if let Some(message) = detail.and_then(serde_json::Value::as_str) {
        return Err(message.to_owned());
    }
    if status == reqwest::StatusCode::UNPROCESSABLE_ENTITY {
        return Err(invalid_message.to_owned());
    }
    Err(format!("La requête a échoué ({status})."))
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
