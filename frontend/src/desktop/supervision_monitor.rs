use std::time::{Duration, Instant};

use crate::fleet_telemetry::FleetTelemetry;

const REFRESH_INTERVAL: Duration = Duration::from_millis(350);
const STEP_INTERVAL: Duration = Duration::from_millis(250);

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum SupervisionAction {
    StartAutopilot,
    TogglePlay,
    StepOnce,
    StopSession,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum SupervisionOperation {
    Poll,
    StartAutopilot,
    StepAutopilot(String),
    StopSession(String),
}

pub struct SupervisionRequest {
    pub sequence: u64,
    pub site_id: String,
    pub operation: SupervisionOperation,
}

#[derive(Default)]
pub struct SupervisionMonitor {
    enabled: bool,
    site_id: Option<String>,
    sequence: u64,
    pending: Option<u64>,
    next_poll: Option<Instant>,
    next_step: Option<Instant>,
    playing: bool,
    owned_session: Option<String>,
    report: Option<FleetTelemetry>,
    pub error: Option<String>,
}

impl SupervisionMonitor {
    pub fn enabled(&self) -> bool {
        self.enabled
    }

    pub fn playing(&self) -> bool {
        self.playing
    }

    pub fn busy(&self) -> bool {
        self.pending.is_some()
    }

    pub fn is_owned_session(&self, site_id: &str) -> bool {
        self.report(site_id)
            .and_then(|report| report.session_id.as_deref())
            .is_some_and(|session| self.owned_session.as_deref() == Some(session))
    }

    pub fn has_external_session(&self, site_id: &str) -> bool {
        self.report(site_id)
            .and_then(|report| report.session_id.as_deref())
            .is_some_and(|session| self.owned_session.as_deref() != Some(session))
    }

    fn reset_request(&mut self) {
        self.pending = None;
        self.next_poll = None;
        self.next_step = None;
        self.playing = false;
        self.owned_session = None;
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

    fn issue(&mut self, operation: SupervisionOperation) -> Option<SupervisionRequest> {
        let site_id = self.site_id.clone()?;
        self.sequence += 1;
        self.pending = Some(self.sequence);
        Some(SupervisionRequest {
            sequence: self.sequence,
            site_id,
            operation,
        })
    }

    pub fn apply(&mut self, action: SupervisionAction) -> Option<SupervisionRequest> {
        if !self.enabled {
            return None;
        }
        match action {
            SupervisionAction::StartAutopilot => {
                if self.pending.is_some() {
                    return None;
                }
                self.error = None;
                self.issue(SupervisionOperation::StartAutopilot)
            }
            SupervisionAction::TogglePlay => {
                if self.owned_session.is_some() {
                    self.playing = !self.playing;
                    if self.playing {
                        self.next_step = None;
                    }
                }
                None
            }
            SupervisionAction::StepOnce => {
                let session_id = self.owned_session.clone()?;
                self.playing = false;
                if self.pending.is_some() {
                    return None;
                }
                self.issue(SupervisionOperation::StepAutopilot(session_id))
            }
            SupervisionAction::StopSession => {
                let session_id = self
                    .report
                    .as_ref()
                    .and_then(|report| report.session_id.clone())
                    .or_else(|| self.owned_session.clone())?;
                self.playing = false;
                self.issue(SupervisionOperation::StopSession(session_id))
            }
        }
    }

    pub fn poll(&mut self) -> Option<SupervisionRequest> {
        if !self.enabled || self.pending.is_some() {
            return None;
        }
        if self.playing
            && let Some(session_id) = self.owned_session.clone()
            && self.next_step.is_none_or(|next| Instant::now() >= next)
        {
            return self.issue(SupervisionOperation::StepAutopilot(session_id));
        }
        if self.next_poll.is_some_and(|next| Instant::now() < next) {
            return None;
        }
        self.issue(SupervisionOperation::Poll)
    }

    pub fn receive(
        &mut self,
        sequence: u64,
        operation: &SupervisionOperation,
        result: Result<Option<FleetTelemetry>, String>,
    ) {
        if self.pending != Some(sequence) {
            return;
        }
        self.pending = None;
        let now = Instant::now();
        self.next_poll = Some(now + REFRESH_INTERVAL);
        match (operation, result) {
            (SupervisionOperation::StopSession(_), Ok(_)) => {
                self.owned_session = None;
                self.playing = false;
                self.report = None;
                self.error = None;
                self.next_poll = None;
            }
            (SupervisionOperation::StartAutopilot, Ok(Some(report)))
                if self.site_id.as_deref() == Some(report.site_id.as_str()) =>
            {
                self.owned_session = report.session_id.clone();
                self.playing = self.owned_session.is_some();
                self.next_step = Some(now + STEP_INTERVAL);
                self.report = Some(report);
                self.error = None;
            }
            (SupervisionOperation::StepAutopilot(_), Ok(Some(report)))
                if self.site_id.as_deref() == Some(report.site_id.as_str()) =>
            {
                self.next_step = Some(now + STEP_INTERVAL);
                self.report = Some(report);
                self.error = None;
            }
            (SupervisionOperation::Poll, Ok(Some(report)))
                if self.site_id.as_deref() == Some(report.site_id.as_str()) =>
            {
                if report.frame.is_none() {
                    self.owned_session = None;
                    self.playing = false;
                }
                self.report = Some(report);
                self.error = None;
            }
            (_, Ok(Some(_))) => {
                self.playing = false;
                self.error = Some("La réponse concerne un autre site.".to_owned());
            }
            (_, Ok(None)) => {}
            (_, Err(error)) => {
                self.playing = false;
                self.error = Some(error);
            }
        }
    }

    pub fn report(&self, site_id: &str) -> Option<&FleetTelemetry> {
        self.report
            .as_ref()
            .filter(|report| report.site_id == site_id)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn telemetry(site_id: &str, session_id: &str, tick: u64) -> FleetTelemetry {
        serde_json::from_value(serde_json::json!({
            "schema_version": "1",
            "site_id": site_id,
            "traffic_enabled": true,
            "session_id": session_id,
            "frame": {
                "tick": tick,
                "elapsed_ms": tick * 250,
                "snapshot": {"schema_version": "1", "sites": [], "vehicles": []}
            },
            "reservations": [],
            "paths": [{"vehicle_id": "truck", "points": [[1.0, 2.0], [3.0, 4.0]], "accepted": false}],
            "alerts": [{"vehicle_id": "truck", "other_id": "zone:barriere", "message": "Contact."}],
            "radii_m": {"truck": 2.5}
        }))
        .unwrap()
    }

    #[test]
    fn reads_metric_telemetry() {
        let report = telemetry("site-a", "session-a", 2);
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
        monitor.receive(
            old.sequence,
            &old.operation,
            Ok(Some(telemetry("site-a", "s-a", 1))),
        );
        assert!(monitor.report("site-b").is_none());
        monitor.receive(
            current.sequence,
            &current.operation,
            Ok(Some(telemetry("site-b", "s-b", 1))),
        );
        assert!(monitor.report("site-b").is_some());
        assert!(monitor.report("site-a").is_none());
    }

    #[test]
    fn autopilot_lifecycle_start_play_pause_step_and_stop() {
        let mut monitor = SupervisionMonitor::default();
        monitor.select_site(Some("test-mini"));
        monitor.toggle();

        let start = monitor.apply(SupervisionAction::StartAutopilot).unwrap();
        assert_eq!(start.operation, SupervisionOperation::StartAutopilot);
        monitor.receive(
            start.sequence,
            &start.operation,
            Ok(Some(telemetry("test-mini", "sess-1", 0))),
        );
        assert!(monitor.is_owned_session("test-mini"));
        assert!(!monitor.has_external_session("test-mini"));
        assert!(monitor.playing());

        // Pause puis pas manuel
        assert!(monitor.apply(SupervisionAction::TogglePlay).is_none());
        assert!(!monitor.playing());

        let step = monitor.apply(SupervisionAction::StepOnce).unwrap();
        assert_eq!(
            step.operation,
            SupervisionOperation::StepAutopilot("sess-1".into())
        );
        monitor.receive(
            step.sequence,
            &step.operation,
            Ok(Some(telemetry("test-mini", "sess-1", 1))),
        );
        assert_eq!(
            monitor
                .report("test-mini")
                .unwrap()
                .frame
                .as_ref()
                .unwrap()
                .tick,
            1
        );

        // Arrêt de session
        let stop = monitor.apply(SupervisionAction::StopSession).unwrap();
        assert_eq!(
            stop.operation,
            SupervisionOperation::StopSession("sess-1".into())
        );
        monitor.receive(stop.sequence, &stop.operation, Ok(None));
        assert!(monitor.report("test-mini").is_none());
        assert!(!monitor.is_owned_session("test-mini"));
        assert!(!monitor.playing());
    }

    #[test]
    fn external_session_stays_read_only_until_explicit_stop() {
        let mut monitor = SupervisionMonitor::default();
        monitor.select_site(Some("test-standard"));
        monitor.toggle();

        let poll = monitor.poll().unwrap();
        monitor.receive(
            poll.sequence,
            &poll.operation,
            Ok(Some(telemetry("test-standard", "ext-99", 4))),
        );
        assert!(monitor.has_external_session("test-standard"));
        assert!(!monitor.is_owned_session("test-standard"));
        assert!(!monitor.playing());
        // Pas de commande de pas tant que la session appartient à un outil externe
        assert!(monitor.apply(SupervisionAction::StepOnce).is_none());
        // Arrêt explicite autorisé
        let stop = monitor.apply(SupervisionAction::StopSession).unwrap();
        assert_eq!(
            stop.operation,
            SupervisionOperation::StopSession("ext-99".into())
        );
    }
}
