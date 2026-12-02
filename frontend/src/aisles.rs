use serde::{Deserialize, Serialize};

use crate::domain::SchemaVersion;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum AisleKind {
    Internal,
    Main,
}

impl AisleKind {
    pub fn label(self) -> &'static str {
        match self {
            Self::Internal => "Allée interne",
            Self::Main => "Axe principal",
        }
    }
}

#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct Point {
    pub x_m: f64,
    pub y_m: f64,
}

#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct AisleDefinition {
    pub id: String,
    pub kind: AisleKind,
    pub start: Point,
    pub end: Point,
    pub width_m: f64,
}

#[derive(Debug, Deserialize, Serialize)]
pub struct AislePlan {
    pub schema_version: SchemaVersion,
    pub site_id: String,
    pub aisles: Vec<AisleDefinition>,
}

#[derive(Debug, Deserialize)]
pub struct Bounds {
    pub min_x_m: f64,
    pub max_x_m: f64,
    pub min_y_m: f64,
    pub max_y_m: f64,
}

#[derive(Debug, Deserialize)]
pub struct Lane {
    pub id: String,
    pub bounds: Bounds,
}

#[derive(Debug, Deserialize)]
pub struct Aisle {
    pub definition: AisleDefinition,
    pub bounds: Bounds,
    pub lanes: [Lane; 2],
}

#[derive(Debug, Deserialize)]
pub struct Junction {
    pub id: String,
    pub aisle_ids: [String; 2],
    pub bounds: Bounds,
}

#[derive(Debug, Deserialize)]
pub struct AisleNetwork {
    pub schema_version: SchemaVersion,
    pub site_id: String,
    pub aisles: Vec<Aisle>,
    pub junctions: Vec<Junction>,
}
