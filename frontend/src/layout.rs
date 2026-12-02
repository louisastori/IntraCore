use serde::{Deserialize, Serialize};

use crate::domain::SchemaVersion;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum LayoutKind {
    Receiving,
    Dispatch,
    RackArea,
    Obstacle,
    Wrapping,
}

impl LayoutKind {
    pub fn label(self) -> &'static str {
        match self {
            Self::Receiving => "Réception",
            Self::Dispatch => "Expédition",
            Self::RackArea => "Zone de stockage",
            Self::Obstacle => "Obstacle",
            Self::Wrapping => "Filmage",
        }
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct LayoutElement {
    pub id: String,
    pub kind: LayoutKind,
    pub x_m: f64,
    pub y_m: f64,
    pub length_m: f64,
    pub width_m: f64,
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SiteLayout {
    pub schema_version: SchemaVersion,
    pub site_id: String,
    pub elements: Vec<LayoutElement>,
}
