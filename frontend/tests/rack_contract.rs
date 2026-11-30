use intracore_desktop::racks::{RackOrientation, RackRole, SiteRacks};

#[test]
fn reads_metric_racks_with_picking_and_reserve_levels() {
    let response: SiteRacks = serde_json::from_str(
        r#"{
            "schema_version": "1",
            "site_id": "site-demo",
            "patterns": [{
                "site_id": "site-demo", "zone_id": "stock",
                "parameters": {
                    "orientation": "y", "rows": 1, "bays_per_row": 1,
                    "bay_length_m": 2.0, "bay_depth_m": 1.0,
                    "bay_gap_m": 0.0, "row_gap_m": 0.0,
                    "offset_x_m": 1.0, "offset_y_m": 0.0,
                    "level_heights_m": [0.0, 1.4]
                },
                "bays": [{
                    "id": "stock-row-1-bay-1",
                    "x_m": 11.0, "y_m": 10.0, "length_m": 1.0, "width_m": 2.0,
                    "levels": [
                        {"id": "N0", "height_m": 0.0, "role": "picking"},
                        {"id": "N1", "height_m": 1.4, "role": "reserve"}
                    ]
                }]
            }]
        }"#,
    )
    .unwrap();
    let pattern = &response.patterns[0];
    assert_eq!(pattern.parameters.orientation, RackOrientation::Y);
    assert_eq!(pattern.bays[0].length_m, 1.0);
    assert_eq!(pattern.bays[0].levels[0].role, RackRole::Picking);
    assert_eq!(pattern.bays[0].levels[1].role, RackRole::Reserve);
}
