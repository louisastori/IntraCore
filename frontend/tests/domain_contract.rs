use intracore_desktop::domain::{SchemaVersion, VehicleCategory, WarehouseSnapshot};

const EXAMPLE: &str = include_str!("../../contracts/examples/warehouse-snapshot-v1.json");

#[test]
fn reads_the_same_site_and_fleet_fixture_as_python() {
    let snapshot: WarehouseSnapshot = serde_json::from_str(EXAMPLE).expect("valid v1 snapshot");

    assert_eq!(snapshot.schema_version, SchemaVersion::V1);
    assert_eq!(snapshot.sites.len(), 2);
    assert_eq!(snapshot.sites[0].name, "Entrepôt de démonstration");
    assert_eq!(snapshot.sites[0].dimensions.length_m, 40.0);
    assert_eq!(snapshot.vehicles[0].category, VehicleCategory::Category1B);
    assert_eq!(snapshot.vehicles[1].category, VehicleCategory::Category5);
    assert_eq!(snapshot.vehicles[1].pose.x_m, 10.0);
    let json = serde_json::to_string(&snapshot).expect("serialize v1 snapshot");
    let decoded: WarehouseSnapshot = serde_json::from_str(&json).expect("decode v1 snapshot");
    assert_eq!(decoded, snapshot);
}

#[test]
fn accepts_an_empty_snapshot() {
    let snapshot: WarehouseSnapshot =
        serde_json::from_str(r#"{"schema_version":"1","sites":[],"vehicles":[]}"#)
            .expect("valid empty v1 snapshot");
    assert!(snapshot.sites.is_empty());
    assert!(snapshot.vehicles.is_empty());
}

#[test]
fn rejects_incompatible_or_missing_versions() {
    for json in [
        r#"{"schema_version":"2","sites":[],"vehicles":[]}"#,
        r#"{"schema_version":1,"sites":[],"vehicles":[]}"#,
        r#"{"sites":[],"vehicles":[]}"#,
    ] {
        assert!(serde_json::from_str::<WarehouseSnapshot>(json).is_err());
    }
}
