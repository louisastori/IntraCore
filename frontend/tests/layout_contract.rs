use intracore_desktop::layout::{LayoutKind, SiteLayout};

#[test]
fn reads_metric_layout_with_version_and_zone_kind() {
    let json = r#"{
        "schema_version": "1",
        "site_id": "site-demo",
        "elements": [
            {"id":"reception","kind":"receiving","x_m":2.0,"y_m":3.0,"length_m":5.0,"width_m":4.0}
        ]
    }"#;
    let layout: SiteLayout = serde_json::from_str(json).expect("v1 layout");
    let zone = &layout.elements[0];
    assert_eq!(zone.kind, LayoutKind::Receiving);
    assert_eq!((zone.x_m, zone.width_m), (2.0, 4.0));
    let encoded = serde_json::to_string(&layout).expect("encoded layout");
    assert_eq!(
        serde_json::from_str::<SiteLayout>(&encoded).expect("decoded layout"),
        layout
    );
}
