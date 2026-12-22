// WishAI : fenêtre de bureau autour du serveur Python local (dashboard, modèles, SFT, chat).
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::io::{Read, Write};
use std::net::{TcpListener, TcpStream};
use std::path::PathBuf;
use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
use std::time::{Duration, Instant};

use tauri::menu::{Menu, MenuItem};
use tauri::{Manager, RunEvent, Url, WebviewUrl, WebviewWindowBuilder, WindowEvent};

struct Serveur(Mutex<Option<Child>>);

/// Dossier WishAI : variable WISHAI_DIR, sinon on remonte depuis l'exécutable.
fn racine() -> Option<PathBuf> {
    let depuis_env = std::env::var_os("WISHAI_DIR").map(PathBuf::from);
    let exe = std::env::current_exe().ok()?;
    depuis_env
        .into_iter()
        .chain(exe.ancestors().map(PathBuf::from))
        .find(|d| d.join("src").join("dashboard.py").is_file())
}

fn port_libre() -> u16 {
    // Port fixe de préférence : le navigateur intégré garde ainsi ses brouillons.
    TcpListener::bind(("127.0.0.1", 8763))
        .or_else(|_| TcpListener::bind(("127.0.0.1", 0)))
        .and_then(|s| s.local_addr())
        .map(|a| a.port())
        .unwrap_or(8763)
}

fn sans_fenetre(cmd: &mut Command) -> &mut Command {
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        cmd.creation_flags(0x0800_0000); // CREATE_NO_WINDOW
    }
    cmd
}

fn lancer_serveur(port: u16) -> Result<Child, String> {
    let dossier = racine().ok_or("Dossier WishAI introuvable. Garde l'application dans le dossier WishAI.")?;
    let python = std::env::var("WISHAI_PYTHON").unwrap_or_else(|_| "python".into());
    let mut cmd = Command::new(python);
    cmd.args(["-u", "src/dashboard.py"])
        .current_dir(dossier)
        .env("WISHAI_APP", "1")
        .env("WISHAI_PORT", port.to_string())
        .env("PYTHONUTF8", "1")
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null());
    sans_fenetre(&mut cmd)
        .spawn()
        .map_err(|e| format!("Python est introuvable : {e}"))
}

fn entrainement_en_cours(port: u16) -> bool {
    let Ok(mut flux) = TcpStream::connect(("127.0.0.1", port)) else { return false };
    let _ = flux.set_read_timeout(Some(Duration::from_secs(2)));
    let requete = format!("GET /api/app/status HTTP/1.0\r\nHost: localhost:{port}\r\n\r\n");
    let mut reponse = String::new();
    if flux.write_all(requete.as_bytes()).is_err() || flux.read_to_string(&mut reponse).is_err() {
        return false;
    }
    reponse.contains("\"en_cours\": true")
}

/// Boîte de dialogue Windows ; vrai si la personne répond « Oui ».
#[cfg(windows)]
fn message(texte: &str, question: bool) -> bool {
    #[link(name = "user32")]
    extern "system" {
        fn MessageBoxW(hwnd: isize, text: *const u16, caption: *const u16, kind: u32) -> i32;
    }
    let large = |s: &str| s.encode_utf16().chain(Some(0)).collect::<Vec<u16>>();
    let genre = if question { 0x4 | 0x30 | 0x100 } else { 0x10 }; // Oui/Non (Non par défaut), sinon erreur
    unsafe { MessageBoxW(0, large(texte).as_ptr(), large("WishAI").as_ptr(), genre) == 6 }
}

#[cfg(not(windows))]
fn message(texte: &str, _question: bool) -> bool {
    eprintln!("{texte}");
    true
}

fn arreter(serveur: &Serveur) {
    let Some(mut enfant) = serveur.0.lock().unwrap().take() else { return };
    // Tout l'arbre : serveur, moniteur, chat, entraînement.
    #[cfg(windows)]
    let _ = sans_fenetre(Command::new("taskkill").args(["/T", "/F", "/PID", &enfant.id().to_string()])).status();
    let _ = enfant.kill();
    let _ = enfant.wait();
}

fn main() {
    let port = port_libre();
    let serveur = match lancer_serveur(port) {
        Ok(enfant) => enfant,
        Err(e) => {
            message(&e, false);
            return;
        }
    };
    let accueil: Url = format!("http://localhost:{port}/dashboard.html").parse().expect("adresse valide");
    let mut retour = accueil.clone();
    retour.set_fragment(Some("accueil"));

    tauri::Builder::default()
        .manage(Serveur(Mutex::new(Some(serveur))))
        .setup(move |app| {
            let bouton = MenuItem::with_id(app, "accueil", "Accueil", true, None::<&str>)?;
            let menu = Menu::with_items(app, &[&bouton])?;
            let fenetre = WebviewWindowBuilder::new(app, "main", WebviewUrl::App("index.html".into()))
                .title("WishAI")
                .inner_size(1200.0, 820.0)
                .min_inner_size(420.0, 560.0)
                .menu(menu)
                .build()?;
            std::thread::spawn(move || {
                let debut = Instant::now();
                while TcpStream::connect(("127.0.0.1", port)).is_err() {
                    if debut.elapsed() > Duration::from_secs(60) {
                        message("Le serveur de WishAI n'a pas démarré. Vérifie que Python et ses modules sont installés.", false);
                        return;
                    }
                    std::thread::sleep(Duration::from_millis(200));
                }
                let _ = fenetre.navigate(accueil);
            });
            Ok(())
        })
        .on_menu_event(move |app, event| {
            if event.id() == "accueil" {
                if let Some(fenetre) = app.get_webview_window("main") {
                    let _ = fenetre.navigate(retour.clone());
                }
            }
        })
        .on_window_event(move |_, event| {
            if let WindowEvent::CloseRequested { api, .. } = event {
                if entrainement_en_cours(port)
                    && !message("Un entraînement est en cours. Fermer WishAI va l'arrêter. Fermer quand même ?", true)
                {
                    api.prevent_close();
                }
            }
        })
        .build(tauri::generate_context!())
        .expect("impossible de démarrer WishAI")
        .run(|app, event| {
            if let RunEvent::Exit = event {
                arreter(&app.state::<Serveur>());
            }
        });
}
