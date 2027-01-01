// Linux & macOS : intégration système sans dépendance externe.
use std::process::{Command, Stdio};
use tauri::tray::TrayIcon;

pub fn preparer_environnement() {
    // Sur Linux + GPU NVIDIA (ou WSLg via /dev/dxg), WebKitGTK souffre parfois d'écrans blancs avec DMABUF.
    #[cfg(target_os = "linux")]
    {
        if std::env::var_os("WEBKIT_DISABLE_DMABUF_RENDERER").is_none()
            && (std::path::Path::new("/dev/nvidia0").exists()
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
            .args(["--error", "--title=WishAI", &format!("--text={texte}")])
            .status()
            .is_ok_and(|s| s.success());
        if !ok {
            let _ = Command::new("kdialog").args(["--error", texte, "--title", "WishAI"]).status();
        }
    }
}

pub fn notifier(_icone: &TrayIcon, titre: &str, texte: &str) {
    eprintln!("{titre} : {texte}");
    #[cfg(target_os = "macos")]
    {
        let script = format!(
            "display notification \"{}\" with title \"{}\"",
            echapper_applescript(texte),
            echapper_applescript(titre)
        );
        let _ = Command::new("osascript")
            .args(["-e", &script])
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn();
    }
    #[cfg(target_os = "linux")]
    {
        let _ = Command::new("notify-send")
            .args(["-a", "WishAI", titre, texte])
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn();
    }
}

/// Repousse la mise en veille automatique (~30 s ; rappelé régulièrement par veiller()).
pub fn rester_eveille() -> bool {
    #[cfg(target_os = "macos")]
    {
        return Command::new("caffeinate")
            .args(["-i", "-t", "30"])
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn()
            .is_ok();
    }
    #[cfg(target_os = "linux")]
    {
        return Command::new("systemd-inhibit")
            .args(["--what=idle", "--who=WishAI", "--why=Entrainement", "sleep", "30"])
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn()
            .is_ok();
    }
    #[cfg(not(any(target_os = "macos", target_os = "linux")))]
    {
        false
    }
}
