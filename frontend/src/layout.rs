use serde::{Deserialize, Serialize};

use crate::domain::SchemaVersion;

const BOUNDARY_TOLERANCE_M: f64 = 1e-9;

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

impl LayoutElement {
    pub fn fits_in(&self, [length, width]: [f64; 2]) -> bool {
        self.x_m >= 0.0
            && self.y_m >= 0.0
            && self.length_m > 0.0
            && self.width_m > 0.0
            && self.x_m + self.length_m - length <= BOUNDARY_TOLERANCE_M
            && self.y_m + self.width_m - width <= BOUNDARY_TOLERANCE_M
    }

    fn contains(&self, other: &Self) -> bool {
        self.x_m - other.x_m <= BOUNDARY_TOLERANCE_M
            && self.y_m - other.y_m <= BOUNDARY_TOLERANCE_M
            && other.x_m + other.length_m - (self.x_m + self.length_m) <= BOUNDARY_TOLERANCE_M
            && other.y_m + other.width_m - (self.y_m + self.width_m) <= BOUNDARY_TOLERANCE_M
    }

    pub fn conflicts_with(&self, other: &Self) -> bool {
        let overlap_x =
            (self.x_m + self.length_m).min(other.x_m + other.length_m) - self.x_m.max(other.x_m);
        let overlap_y =
            (self.y_m + self.width_m).min(other.y_m + other.width_m) - self.y_m.max(other.y_m);
        let wrapping_in_dispatch = (self.kind == LayoutKind::Dispatch
            && other.kind == LayoutKind::Wrapping
            && self.contains(other))
            || (other.kind == LayoutKind::Dispatch
                && self.kind == LayoutKind::Wrapping
                && other.contains(self));
        overlap_x > BOUNDARY_TOLERANCE_M
            && overlap_y > BOUNDARY_TOLERANCE_M
            && !wrapping_in_dispatch
    }
}

#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SiteLayout {
    pub schema_version: SchemaVersion,
    pub site_id: String,
    pub elements: Vec<LayoutElement>,
}
