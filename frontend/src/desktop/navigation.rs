use super::Source;

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Hash)]
pub enum Page {
    #[default]
    Overview,
    CreateSite,
    EditSite,
    Layout,
    Racks,
    Aisles,
    Validation,
    Supervision,
    Simulation,
}

impl Page {
    pub const ACTIONS: [Self; 9] = [
        Self::Overview,
        Self::CreateSite,
        Self::EditSite,
        Self::Layout,
        Self::Racks,
        Self::Aisles,
        Self::Validation,
        Self::Supervision,
        Self::Simulation,
    ];

    pub fn label(self) -> &'static str {
        match self {
            Self::Overview => "Vue d’ensemble",
            Self::CreateSite => "Créer un site",
            Self::EditSite => "Modifier le site",
            Self::Layout => "Modifier le plan",
            Self::Racks => "Configurer les racks",
            Self::Aisles => "Configurer les allées",
            Self::Validation => "Vérifier le plan",
            Self::Supervision => "Superviser la simulation",
            Self::Simulation => "Simuler une commande",
        }
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Destination {
    Page(Page),
    Site(String),
    Source(Source),
}

#[derive(Default)]
pub struct Navigation {
    pub page: Page,
    pub pending: Option<Destination>,
}

impl Navigation {
    pub fn request(&mut self, destination: Destination, dirty: bool) -> Option<Destination> {
        if dirty {
            self.pending = Some(destination);
            None
        } else {
            Some(destination)
        }
    }

    pub fn stay(&mut self) {
        self.pending = None;
    }

    pub fn take_destination(&mut self) -> Option<Destination> {
        self.pending.take()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn clean_navigation_does_not_wait_for_confirmation() {
        let mut navigation = Navigation::default();
        let target = Destination::Page(Page::Validation);
        assert_eq!(navigation.request(target.clone(), false), Some(target));
        assert!(navigation.pending.is_none());
    }

    #[test]
    fn leaving_a_draft_waits_for_a_decision_or_a_successful_save() {
        let mut navigation = Navigation::default();
        let target = Destination::Site("reserve".into());
        assert_eq!(navigation.request(target.clone(), true), None);
        assert_eq!(navigation.pending.as_ref(), Some(&target));
        navigation.stay();
        assert_eq!(navigation.take_destination(), None);
        assert_eq!(navigation.request(target.clone(), true), None);
        assert_eq!(navigation.take_destination(), Some(target));
    }

    #[test]
    fn changing_source_is_also_a_guarded_transition() {
        let mut navigation = Navigation::default();
        let target = Destination::Source(Source::Backend);
        assert_eq!(navigation.request(target.clone(), true), None);
        assert_eq!(navigation.take_destination(), Some(target));
    }
}
