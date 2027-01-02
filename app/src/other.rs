// Linux & macOS : intégration système sans dépendance externe.
use std::io::Write;
use std::os::unix::fs::PermissionsExt;
use std::os::unix::net::{UnixListener, UnixStream};
use std::path::PathBuf;
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
use tauri::tray::TrayIcon;

static INHIBITEUR: Mutex<Option<Child>> = Mutex::new(None);

pub fn preparer_environnement() {
    // Sur Linux + GPU NVIDIA (ou Optimus /dev/nvidiactl, ou WSLg /dev/dxg),
    // WebKitGTK souffre parfois d'écrans blancs avec DMABUF.
    #[cfg(target_os = "linux")]
    {
        if std::env::var_os("WEBKIT_DISABLE_DMABUF_RENDERER").is_none()
            && (std::path::Path::new("/dev/nvidia0").exists()
                || std::path::Path::new("/dev/nvidiactl").exists()
                || std::path::Path::new("/dev/dxg").exists())
        {
            // Safety : appelé tout au début de main(), avant le lancement de tout thread.
            unsafe {
                std::env::set_var("WEBKIT_DISABLE_DMABUF_RENDERER", "1");
            }
        }
    }
}

pub fn lier(_enfant: &std::process::Child) {}

fn chemin_socket() -> PathBuf {
    if let Some(dir) = std::env::var_os("XDG_RUNTIME_DIR") {
        let p = PathBuf::from(dir);
        if p.is_dir() {
            return p.join("wishai.sock");
        }
    }
    // Dossier personnel d'abord : dans /tmp, un autre compte pourrait créer la socket avant nous.
    if let Some(maison) = std::env::var_os("HOME") {
        return PathBuf::from(maison).join(".wishai.sock");
    }
    let user = std::env::var("USER").unwrap_or_else(|_| "user".into());
    std::env::temp_dir().join(format!("wishai-{user}.sock"))
}

pub struct Appel {
    listener: Option<UnixListener>,
    chemin: PathBuf,
}

impl Appel {
    pub fn attendre(&self) -> bool {
        let Some(ref listener) = self.listener else {
            return false;
        };
        listener.accept().is_ok()
    }
}

impl Drop for Appel {
    fn drop(&mut self) {
        if self.listener.is_some() {
            let _ = std::fs::remove_file(&self.chemin);
        }
    }
}

/// Instance unique via socket Unix locale : une seconde ouverture réveille la première fenêtre.
pub fn premiere_instance() -> Option<Appel> {
    let chemin = chemin_socket();
    if let Ok(mut flux) = UnixStream::connect(&chemin) {
        let _ = flux.write_all(b"open");
        return None;
    }
    // Socket orpheline d'un crash précédent : on la retire avant de ré-écouter.
    let _ = std::fs::remove_file(&chemin);
    match UnixListener::bind(&chemin) {
        Ok(listener) => {
            let _ = std::fs::set_permissions(&chemin, std::fs::Permissions::from_mode(0o600));
            Some(Appel { listener: Some(listener), chemin })
        }
        Err(_) => Some(Appel { listener: None, chemin }),
    }
}

pub fn en_francais() -> bool {
    for var in ["LC_ALL", "LC_MESSAGES", "LANG"] {
        if let Ok(val) = std::env::var(var) {
            if !val.is_empty() {
                return val.to_ascii_lowercase().starts_with("fr");
            }
        }
    }
    #[cfg(target_os = "macos")]
    {
        if let Ok(out) = Command::new("defaults").args(["read", "-g", "AppleLocale"]).output() {
            if let Ok(s) = String::from_utf8(out.stdout) {
                return s.trim().to_ascii_lowercase().starts_with("fr");
            }
        }
    }
    false
}

#[cfg(target_os = "macos")]
fn echapper_applescript(s: &str) -> String {
    s.replace('\\', "\\\\").replace('"', "\\\"").replace('\n', " ")
}

pub fn erreur(texte: &str) {
    eprintln!("{texte}");
    #[cfg(target_os = "macos")]
    {
        let script = format!("display alert \"WishAI\" message \"{}\" as critical", echapper_applescript(texte));
        let _ = Command::new("osascript").args(["-e", &script]).status();
    }
    #[cfg(target_os = "linux")]
    {
        let ok = Command::new("zenity")
            .args(["--error", "--no-markup", "--title=WishAI", &format!("--text={texte}")])
            .status()
            .is_ok_and(|s| s.success());
        if !ok {
            let _ = Command::new("kdialog").args(["--error", texte, "--title", "WishAI"]).status();
        }
    }
}

pub fn notifier(_icone: &TrayIcon, titre: &str, texte: &str) {
    eprintln!("{titre} : {texte}");
    let titre = titre.to_string();
    let texte = texte.to_string();
    // Un thread léger appelle .status() pour récolter l'enfant (zéro processus zombie <defunct>).
    std::thread::spawn(move || {
        #[cfg(target_os = "macos")]
        {
            let script = format!(
                "display notification \"{}\" with title \"{}\"",
                echapper_applescript(&texte),
                echapper_applescript(&titre)
            );
            let _ = Command::new("osascript")
                .args(["-e", &script])
                .stdin(Stdio::null())
                .stdout(Stdio::null())
                .stderr(Stdio::null())
                .status();
        }
        #[cfg(target_os = "linux")]
        {
            let _ = Command::new("notify-send")
                .args(["-a", "WishAI", "--", &titre, &texte])
                .stdin(Stdio::null())
                .stdout(Stdio::null())
                .stderr(Stdio::null())
                .status();
        }
    });
}

/// Repousse la mise en veille automatique (~30 s ; rappelé régulièrement par veiller()).
/// Réutilise l'inhibiteur actif et récolte les processus terminés (aucune fuite de zombies).
pub fn rester_eveille() -> bool {
    let Ok(mut garde) = INHIBITEUR.lock() else {
        return false;
    };
    if let Some(enfant) = garde.as_mut() {
        match enfant.try_wait() {
            Ok(None) => return true, // inhibiteur déjà actif
            Ok(Some(_)) | Err(_) => {
                *garde = None;
            }
        }
    }

    #[cfg(target_os = "macos")]
    let lance = Command::new("caffeinate")
        .args(["-i", "-t", "30"])
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .spawn();

    #[cfg(target_os = "linux")]
    let lance = Command::new("systemd-inhibit")
        .args(["--what=idle", "--who=WishAI", "--why=Entrainement", "sleep", "30"])
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .spawn();

    #[cfg(not(any(target_os = "macos", target_os = "linux")))]
    let lance: std::io::Result<Child> = Err(std::io::Error::new(std::io::ErrorKind::Unsupported, ""));

    match lance {
        Ok(enfant) => {
            *garde = Some(enfant);
            true
        }
        Err(_) => false,
    }
}
