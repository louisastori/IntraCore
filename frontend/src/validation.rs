use serde::Deserialize;

use crate::domain::SchemaVersion;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Severity {
    Error,
    Warning,
}

#[derive(Debug, Clone, Copy, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ReferenceKind {
    Aisle,
    Bay,
    Zone,
}

impl ReferenceKind {
    pub fn label(self) -> &'static str {
        match self {
            Self::Aisle => "Allée",
            Self::Bay => "Travée",
            Self::Zone => "Zone",
        }
    }
}

#[derive(Debug, Deserialize)]
pub struct GeometryReference {
    pub kind: ReferenceKind,
    pub id: String,
}

#[derive(Debug, Deserialize)]
pub struct Diagnostic {
    pub code: String,
    pub severity: Severity,
    pub message: String,
    pub references: Vec<GeometryReference>,
}

#[derive(Debug, Deserialize)]
pub struct ValidationReport {
    pub schema_version: SchemaVersion,
    pub site_id: String,
    pub diagnostics: Vec<Diagnostic>,
}
