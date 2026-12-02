use intracore_desktop::aisles::{AisleKind, AisleNetwork, AislePlan};
use intracore_desktop::layout::{LayoutKind, SiteLayout};

#[test]
fn reads_aisles_with_two_virtual_lanes_and_a_terminal_junction() {
    let response: AisleNetwork = serde_json::from_str(
        r#"{
          "schema_version":"1", "site_id":"site-demo",
          "aisles":[{"definition":{"id":"axe-est","kind":"main",
            "start":{"x_m":13.0,"y_m":2.0},"end":{"x_m":13.0,"y_m":20.0},"width_m":2.0},
            "bounds":{"min_x_m":12.0,"max_x_m":14.0,"min_y_m":2.0,"max_y_m":20.0},
            "lanes":[
              {"id":"axe-est-low","bounds":{"min_x_m":12.0,"max_x_m":13.0,"min_y_m":2.0,"max_y_m":20.0}},
              {"id":"axe-est-high","bounds":{"min_x_m":13.0,"max_x_m":14.0,"min_y_m":2.0,"max_y_m":20.0}}
            ]}],
          "junctions":[{"id":"axe-est:interne","aisle_ids":["axe-est","interne"],
            "bounds":{"min_x_m":12.0,"max_x_m":12.0,"min_y_m":6.0,"max_y_m":9.0}}]
        }"#,
    )
    .unwrap();
    assert_eq!(response.aisles[0].definition.kind, AisleKind::Main);
    assert_eq!(response.aisles[0].lanes[0].bounds.max_x_m, 13.0);
    assert_eq!(response.junctions[0].aisle_ids, ["axe-est", "interne"]);
    assert_eq!(
        response.junctions[0].bounds.min_x_m,
        response.junctions[0].bounds.max_x_m
    );
    let draft = AislePlan {
        schema_version: response.schema_version,
        site_id: response.site_id,
        aisles: vec![response.aisles[0].definition.clone()],
    };
    assert_eq!(
        serde_json::to_value(draft).unwrap()["aisles"][0]["kind"],
        "main"
    );
}

#[test]
fn reads_the_new_wrapping_marker_in_a_v1_layout() {
    let layout: SiteLayout = serde_json::from_str(
        r#"{"schema_version":"1","site_id":"site-demo","elements":[{
            "id":"filmage","kind":"wrapping","x_m":16.0,"y_m":7.0,"length_m":1.0,"width_m":1.0
        }]}"#,
    )
    .unwrap();
    assert_eq!(layout.elements[0].kind, LayoutKind::Wrapping);
}
