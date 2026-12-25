// Hors Windows : pas d'instance unique ni de notification, l'icône suffit.
use tauri::tray::TrayIcon;

pub fn lier(_enfant: &std::process::Child) {}

pub struct Appel;

impl Appel {
    pub fn attendre(&self) -> bool {
        false
    }
}

pub fn premiere_instance() -> Option<Appel> {
    Some(Appel)
}

pub fn en_francais() -> bool {
    std::env::var("LANG").is_ok_and(|l| l.starts_with("fr"))
}

pub fn erreur(texte: &str) {
    eprintln!("{texte}");
}

pub fn notifier(_icone: &TrayIcon, titre: &str, texte: &str) {
    eprintln!("{titre} : {texte}");
}

pub fn rester_eveille() -> bool {
    false
}
