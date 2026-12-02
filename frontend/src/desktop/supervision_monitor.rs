#[cfg(test)]
mod tests {
    use super::*;

    fn telemetry(site_id: &str) -> FleetTelemetry {
        serde_json::from_value(serde_json::json!({
            "schema_version": "1", "site_id": site_id, "traffic_enabled": true,
            "session_id": "session-a",
            "frame": {"tick": 2, "elapsed_ms": 500,
                "snapshot": {"schema_version": "1", "sites": [], "vehicles": []}},
            "reservations": [], "paths": [{"vehicle_id": "truck", "points": [[1.0, 2.0], [3.0, 4.0]], "accepted": false}],
            "alerts": [{"vehicle_id": "truck", "other_id": "zone:barriere", "message": "Contact."}],
            "radii_m": {"truck": 2.5}
        })).unwrap()
    }

    #[test]
    fn reads_metric_telemetry() {
        let report = telemetry("site-a");
        assert_eq!(report.frame.unwrap().tick, 2);
        assert_eq!(report.paths[0].points[1], [3.0, 4.0]);
        assert_eq!(report.radii_m["truck"], 2.5);
    }

    #[test]
    fn response_from_an_old_site_cannot_reappear() {
        let mut monitor = SupervisionMonitor::default();
        monitor.select_site(Some("site-a"));
        monitor.toggle();
        let old = monitor.poll().unwrap();
        monitor.select_site(Some("site-b"));
        let current = monitor.poll().unwrap();
        monitor.receive(old.sequence, Ok(telemetry("site-a")));
        assert!(monitor.report("site-b").is_none());
        monitor.receive(current.sequence, Ok(telemetry("site-b")));
        assert!(monitor.report("site-b").is_some());
        assert!(monitor.report("site-a").is_none());
    }
}
use std::time::{Duration, Instant};

use crate::fleet_telemetry::FleetTelemetry;

const REFRESH_INTERVAL: Duration = Duration::from_millis(350);

pub struct SupervisionRequest {
    pub sequence: u64,
    pub site_id: String,
}

#[derive(Default)]
pub struct SupervisionMonitor {
    enabled: bool,
    site_id: Option<String>,
    sequence: u64,
    pending: Option<u64>,
    next_poll: Option<Instant>,
    report: Option<FleetTelemetry>,
    pub error: Option<String>,
}

impl SupervisionMonitor {
    pub fn enabled(&self) -> bool {
        self.enabled
    }

    fn reset_request(&mut self) {
        self.pending = None;
        self.next_poll = None;
        self.report = None;
        self.error = None;
    }

    pub fn toggle(&mut self) {
        self.enabled = !self.enabled;
        self.reset_request();
    }

    pub fn select_site(&mut self, site_id: Option<&str>) {
        if self.site_id.as_deref() != site_id {
            self.site_id = site_id.map(str::to_owned);
            self.reset_request();
        }
    }

    pub fn poll(&mut self) -> Option<SupervisionRequest> {
        if !self.enabled
            || self.pending.is_some()
            || self.next_poll.is_some_and(|next| Instant::now() < next)
        {
            return None;
        }
        let site_id = self.site_id.clone()?;
        self.sequence += 1;
        self.pending = Some(self.sequence);
        Some(SupervisionRequest {
            sequence: self.sequence,
            site_id,
        })
    }

    pub fn receive(&mut self, sequence: u64, result: Result<FleetTelemetry, String>) {
        if self.pending != Some(sequence) {
            return;
        }
        self.pending = None;
        self.next_poll = Some(Instant::now() + REFRESH_INTERVAL);
        match result {
            Ok(report) if self.site_id.as_deref() == Some(&report.site_id) => {
                self.report = Some(report);
                self.error = None;
            }
            Ok(_) => self.error = Some("La réponse concerne un autre site.".to_owned()),
            Err(error) => self.error = Some(error),
        }
    }

    pub fn report(&self, site_id: &str) -> Option<&FleetTelemetry> {
        self.report
            .as_ref()
            .filter(|report| report.site_id == site_id)
    }
}
