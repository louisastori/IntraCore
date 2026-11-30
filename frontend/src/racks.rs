use serde::{Deserialize, Serialize};

use crate::domain::SchemaVersion;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum RackOrientation {
    X,
    Y,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum RackRole {
    Picking,
    Reserve,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct RackParameters {
    pub orientation: RackOrientation,
    pub rows: u32,
    pub bays_per_row: u32,
    pub bay_length_m: f64,
    pub bay_depth_m: f64,
    pub bay_gap_m: f64,
    pub row_gap_m: f64,
    pub offset_x_m: f64,
    pub offset_y_m: f64,
    pub level_heights_m: Vec<f64>,
}

#[derive(Debug, Deserialize)]
pub struct RackLevel {
    pub id: String,
    pub height_m: f64,
    pub role: RackRole,
}

#[derive(Debug, Deserialize)]
pub struct RackBay {
    pub id: String,
    pub x_m: f64,
    pub y_m: f64,
    pub length_m: f64,
    pub width_m: f64,
    pub levels: Vec<RackLevel>,
}

#[derive(Debug, Deserialize)]
pub struct RackPattern {
    pub site_id: String,
    pub zone_id: String,
    pub parameters: RackParameters,
    pub bays: Vec<RackBay>,
}

#[derive(Debug, Deserialize)]
pub struct SiteRacks {
    pub schema_version: SchemaVersion,
    pub site_id: String,
    pub patterns: Vec<RackPattern>,
}
