use serde::Deserialize;

use crate::aisles::AisleNetwork;
use crate::domain::{SiteDefinition, VehicleCategory};
use crate::fleet_telemetry::{TimedPose, interpolate_pose};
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
    #[serde(default)]
    pub poses: Vec<TimedPose>,
    #[serde(default)]
    pub dock_bay_id: Option<String>,
}

impl TwinEvent {
    pub fn timed_pose(&self, elapsed: u64) -> Option<(crate::domain::VehiclePose, f64)> {
        let relative = elapsed.saturating_sub(self.start_ms);
        let index = self
            .poses
            .partition_point(|frame| frame.elapsed_ms <= relative);
        let current = self.poses.get(index.saturating_sub(1))?;
        if let Some(next) = self.poses.get(index)
            && next.elapsed_ms > current.elapsed_ms
        {
            let fraction = relative.saturating_sub(current.elapsed_ms) as f64
                / (next.elapsed_ms - current.elapsed_ms) as f64;
            return Some((
                interpolate_pose(&current.pose, &next.pose, fraction),
                next.speed_m_s,
            ));
        }
        Some((current.pose.clone(), current.speed_m_s))
    }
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

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn replay_uses_short_heading_interpolation_and_still_loads_legacy_events() {
        let legacy = serde_json::json!({"phase":"dispatch", "start_ms":100, "end_ms":800,
            "travel_ms":500, "path":[[0, 0], [1, 0]], "actor":"1B", "arm": []});
        let legacy_event: TwinEvent = serde_json::from_value(legacy.clone()).unwrap();
        assert!(legacy_event.timed_pose(150).is_none());
        let mut detail = legacy;
        detail["dock_bay_id"] = serde_json::json!("depot-a");
        detail["poses"] = serde_json::json!([
            {"elapsed_ms":0, "pose":{"x_m":0,"y_m":0,"heading_rad":3.13}, "speed_m_s":0},
            {"elapsed_ms":500, "pose":{"x_m":1,"y_m":0,"heading_rad":-3.13}, "speed_m_s":-1}
        ]);
        let event: TwinEvent = serde_json::from_value(detail).unwrap();
        let (pose, speed) = event.timed_pose(350).unwrap();
        assert_eq!(pose.x_m, 0.5);
        assert!((pose.heading_rad.abs() - std::f64::consts::PI).abs() < 1e-8);
        assert!(speed < 0.0);
        assert_eq!(event.dock_bay_id.as_deref(), Some("depot-a"));
    }
}
