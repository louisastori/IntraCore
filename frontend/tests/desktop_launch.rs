use intracore_desktop::WINDOW_TITLE;

#[test]
fn initial_window_title_is_intracore() {
    assert_eq!(WINDOW_TITLE, "IntraCore");
}
