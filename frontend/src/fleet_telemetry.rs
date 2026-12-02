use std::collections::BTreeMap;

use serde::Deserialize;

use crate::aisles::Bounds;
use crate::domain::{SchemaVersion, WarehouseSnapshot};

#[derive(Debug, Deserialize)]
pub struct SimulationFrame {
    pub tick: u64,
    pub elapsed_ms: u64,
    pub snapshot: WarehouseSnapshot,
}

#[derive(Debug, Deserialize)]
pub struct ReservedArea {
    pub vehicle_id: String,
    pub bounds: Bounds,
}

#[derive(Debug, Deserialize)]
pub struct PlannedPath {
    pub vehicle_id: String,
    pub points: Vec<[f64; 2]>,
    pub accepted: bool,
}

#[derive(Debug, Deserialize)]
pub struct TrafficAlert {
    pub vehicle_id: String,
    pub other_id: Option<String>,
    pub message: String,
}

#[derive(Debug, Deserialize)]
pub struct FleetTelemetry {
    pub schema_version: SchemaVersion,
    pub site_id: String,
    pub session_id: Option<String>,
    pub frame: Option<SimulationFrame>,
    pub traffic_enabled: bool,
    pub reservations: Vec<ReservedArea>,
    pub paths: Vec<PlannedPath>,
    pub alerts: Vec<TrafficAlert>,
    pub radii_m: BTreeMap<String, f64>,
}
