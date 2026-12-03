use serde::{Deserialize, Serialize};

use crate::aisles::AisleNetwork;
use crate::domain::{SiteDefinition, SiteDimensions, WarehouseSnapshot};
use crate::layout::SiteLayout;
use crate::racks::RackPattern;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum SiteTemplate {
    Warehouse,
    Blank,
}

#[derive(Debug, Serialize)]
pub struct GuidedSiteRequest {
    pub creation_key: String,
    pub name: String,
    pub dimensions: SiteDimensions,
    pub template: SiteTemplate,
}

#[derive(Debug, Deserialize)]
pub struct GuidedSitePreview {
    pub site: SiteDefinition,
    pub layout: SiteLayout,
    pub racks: Vec<RackPattern>,
    pub aisles: AisleNetwork,
}

#[derive(Debug, Deserialize)]
pub struct GuidedSiteResult {
    pub site_id: String,
    pub snapshot: WarehouseSnapshot,
}
