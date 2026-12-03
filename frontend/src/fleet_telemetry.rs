use std::collections::BTreeMap;

use serde::Deserialize;

use crate::aisles::Bounds;
use crate::domain::{SchemaVersion, VehiclePose, WarehouseSnapshot};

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
    #[serde(default)]
    pub destinations: Vec<FleetDestination>,
}

#[derive(Debug, Deserialize)]
pub struct FleetDestination {
    pub vehicle_id: String,
    pub target_id: Option<String>,
    pub target: Option<[f64; 2]>,
    pub points: Vec<[f64; 2]>,
    pub state: DestinationState,
    pub charge_percent: Option<u16>,
    pub message: Option<String>,
}

#[derive(Debug, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
pub enum DestinationState {
    ChargingRoute,
    Charging,
    Charged,
    Waiting,
    Unreachable,
    Leaving,
    Parked,
}

impl DestinationState {
    pub fn label(&self) -> &'static str {
        match self {
            Self::ChargingRoute => "Vers la recharge",
            Self::Charging => "En charge",
            Self::Charged => "Charge terminée",
            Self::Waiting => "En attente de place",
            Self::Unreachable => "Recharge inaccessible",
            Self::Leaving => "Libère la place",
            Self::Parked => "Stationné",
        }
    }
}

#[derive(Debug, Deserialize)]
pub struct TimedPose {
    pub elapsed_ms: u64,
    pub pose: VehiclePose,
    pub speed_m_s: f64,
}

pub fn interpolate_pose(first: &VehiclePose, last: &VehiclePose, fraction: f64) -> VehiclePose {
    use std::f64::consts::{PI, TAU};
    let delta = (last.heading_rad - first.heading_rad + PI).rem_euclid(TAU) - PI;
    VehiclePose {
        x_m: first.x_m + fraction * (last.x_m - first.x_m),
        y_m: first.y_m + fraction * (last.y_m - first.y_m),
        heading_rad: (first.heading_rad + fraction * delta + PI).rem_euclid(TAU) - PI,
    }
}

#[derive(Debug, Deserialize)]
pub struct TrafficScenario {
    pub id: String,
    pub label: String,
}

#[derive(Debug, Deserialize)]
pub struct TrafficScenarios {
    pub site_id: String,
    pub scenarios: Vec<TrafficScenario>,
}

#[derive(Debug, Deserialize)]
pub struct TrafficReplay {
    pub site_id: String,
    pub scenario: TrafficScenario,
    pub step_ms: u64,
    pub frames: Vec<FleetTelemetry>,
}

impl TrafficReplay {
    pub fn duration(&self) -> u64 {
        self.frames
            .last()
            .and_then(|report| report.frame.as_ref())
            .map_or(0, |frame| frame.elapsed_ms)
    }

    pub fn report_at(&self, elapsed: u64) -> Option<&FleetTelemetry> {
        self.frames.iter().rev().find(|report| {
            report
                .frame
                .as_ref()
                .is_some_and(|frame| frame.elapsed_ms <= elapsed)
        })
    }
}

#[cfg(test)]
mod replay_tests {
    use super::*;

    #[test]
    fn last_frame_keeps_refusal_after_playback_ends() {
        let frame = |tick, alerts| {
            serde_json::json!({
                "schema_version": "1", "site_id": "test-arret", "session_id": null,
                "traffic_enabled": true, "frame": { "tick": tick, "elapsed_ms": tick * 250,
                    "snapshot": {"schema_version":"1", "sites": [], "vehicles": []} },
                "reservations": [], "paths": [], "alerts": alerts, "radii_m": {}
            })
        };
        let replay: TrafficReplay = serde_json::from_value(serde_json::json!({
            "site_id":"test-arret", "scenario": {"id":"arret", "label":"Arrêt"}, "step_ms":250,
            "frames":[frame(0, serde_json::json!([])), frame(1, serde_json::json!([
                {"vehicle_id":"chariot", "other_id":"zone:barriere", "message":"Contact potentiel"}
            ]))]
        }))
        .unwrap();
        assert!(replay.report_at(249).unwrap().alerts.is_empty());
        assert_eq!(replay.duration(), 250);
        assert_eq!(
            replay.report_at(5_000).unwrap().alerts[0].message,
            "Contact potentiel"
        );
    }
}
