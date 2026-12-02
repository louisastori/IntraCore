use serde::Deserialize;

use crate::aisles::AisleNetwork;
use crate::domain::{SiteDefinition, VehicleCategory};
use crate::layout::SiteLayout;
use crate::racks::RackBay;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Phase {
    Receiving,
    Storage,
    Replenishment,
    Picking,
    Wrapping,
    Dispatch,
}

impl Phase {
    pub fn label(self) -> &'static str {
        match self {
            Self::Receiving => "Réception",
            Self::Storage => "Mise en réserve",
            Self::Replenishment => "Réapprovisionnement N0",
            Self::Picking => "Prélèvement",
            Self::Wrapping => "Filmage",
            Self::Dispatch => "Expédition",
        }
    }
}

#[derive(Debug, Deserialize)]
pub struct Location {
    pub bay_id: String,
    pub level_id: String,
}

impl Location {
    pub fn key(&self) -> (&str, &str) {
        (&self.bay_id, &self.level_id)
    }
}

#[derive(Debug, Deserialize)]
pub struct TwinEvent {
    pub phase: Phase,
    pub start_ms: u64,
    pub end_ms: u64,
    pub travel_ms: u64,
    pub path: Vec<[f64; 2]>,
    pub actor: Option<VehicleCategory>,
    pub sku: Option<String>,
    pub filled: Option<Location>,
    pub vacated: Option<Location>,
    pub arm: Vec<ArmSegment>,
}

#[derive(Debug, Deserialize)]
pub struct Point3 {
    pub x_m: f64,
    pub y_m: f64,
    pub z_m: f64,
}

#[derive(Debug, Deserialize)]
pub struct ArmSegment {
    pub start: Point3,
    pub end: Point3,
}

#[derive(Debug, Deserialize)]
pub struct TwinBlock {
    pub phase: Phase,
    pub message: String,
}

#[derive(Debug, Deserialize)]
pub struct TwinStats {
    pub elapsed_ms: u64,
    pub distance_1b_m: f64,
    pub distance_5_m: f64,
    pub received_pallets: u32,
    pub stored_pallets: u32,
    pub replenished_pallets: u32,
    pub picked_units: u32,
    pub wrapped_pallets: u32,
    pub dispatched_orders: u32,
}

#[derive(Debug, Deserialize)]
pub struct StoreOrder {
    pub store: String,
}

#[derive(Debug, Deserialize)]
pub struct Packing {
    pub mass_kg: f64,
}

#[derive(Debug, Deserialize)]
pub struct TwinReplay {
    pub site: SiteDefinition,
    pub order: StoreOrder,
    pub layout: SiteLayout,
    pub aisles: AisleNetwork,
    pub racks: Vec<RackBay>,
    pub initially_occupied: Vec<Location>,
    pub events: Vec<TwinEvent>,
    pub blocked: Option<TwinBlock>,
    pub packing: Option<Packing>,
    pub stats: TwinStats,
}
