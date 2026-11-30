use intracore_desktop::desktop::{DesktopState, Source};
use intracore_desktop::domain::{SchemaVersion, WarehouseSnapshot};

#[test]
fn starts_with_demo_and_selects_sites() {
    let mut state = DesktopState::demo().expect("embedded demo");
    assert_eq!(state.source(), Source::Demo);
    assert_eq!(state.site().expect("first site").id, "site-demo");
    assert_eq!(state.vehicles().count(), 2);
    assert_eq!(
        state.vehicle().expect("first vehicle").id,
        "chariot-1b-demo"
    );

    state.select_vehicle("chariot-5-demo");
    assert_eq!(
        state.vehicle().expect("selected vehicle").id,
        "chariot-5-demo"
    );

    state.select_site("site-reserve");
    assert_eq!(state.site().expect("reserve site").id, "site-reserve");
    assert_eq!(state.vehicles().count(), 0);
    assert!(state.vehicle().is_none());
}

#[test]
fn empty_backend_preserves_access_to_demo() {
    let mut state = DesktopState::demo().expect("embedded demo");
    state.receive_snapshot(WarehouseSnapshot {
        schema_version: SchemaVersion::V1,
        sites: vec![],
        vehicles: vec![],
    });
    assert_eq!(state.site().expect("demo remains selected").id, "site-demo");

    state.select_source(Source::Backend);
    assert!(state.site().is_none());
    state.select_source(Source::Demo);
    assert_eq!(state.site().expect("demo selected again").id, "site-demo");
}

#[test]
fn backend_changes_update_the_selected_demo_without_switching_sources() {
    let mut state = DesktopState::demo().expect("embedded demo");
    let mut saved = state.site().expect("demo site").clone();
    saved.name = "Mon entrepôt".to_owned();
    saved.dimensions.length_m = 52.0;
    state.receive_snapshot(WarehouseSnapshot {
        schema_version: SchemaVersion::V1,
        sites: vec![saved],
        vehicles: vec![],
    });
    assert_eq!(state.source(), Source::Demo);
    let site = state.site().expect("same selected site");
    assert_eq!(site.id, "site-demo");
    assert_eq!(site.name, "Mon entrepôt");
    assert_eq!(site.dimensions.length_m, 52.0);
}
