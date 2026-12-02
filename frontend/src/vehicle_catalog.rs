use serde::Deserialize;

use crate::domain::{SchemaVersion, VehicleCategory};

#[derive(Debug, Deserialize)]
pub struct SpecSource {
    pub id: String,
    pub title: String,
    pub revision: String,
    pub url: String,
    pub pages: Vec<u32>,
    pub configuration: String,
}

#[derive(Debug, Deserialize)]
pub struct Measurement {
    pub value: f64,
    pub source_id: String,
}

#[derive(Debug, Deserialize)]
pub struct NominalSpecification {
    pub length_m: Option<Measurement>,
    pub width_m: Option<Measurement>,
    pub wheelbase_m: Option<Measurement>,
    pub turning_radius_m: Option<Measurement>,
    pub front_overhang_m: Option<Measurement>,
    pub rear_overhang_m: Option<Measurement>,
    pub lift_height_m: Option<Measurement>,
    pub capacity_kg: Option<Measurement>,
    pub mass_kg: Option<Measurement>,
}

#[derive(Debug, Deserialize)]
pub struct DrivingLimits {
    pub speed_m_s: Option<Measurement>,
    pub turning_radius_m: Option<Measurement>,
}

#[derive(Debug, Deserialize)]
pub struct VehicleProfile {
    pub id: String,
    pub aliases: Vec<String>,
    pub manufacturer: String,
    pub designation: String,
    pub variant: String,
    pub role: VehicleCategory,
    pub provisional: bool,
    pub sources: Vec<SpecSource>,
    pub nominal: NominalSpecification,
    pub laden: DrivingLimits,
    pub unladen: DrivingLimits,
}

#[derive(Debug, Deserialize)]
pub struct VehicleCatalog {
    pub schema_version: SchemaVersion,
    pub profiles: Vec<VehicleProfile>,
}
