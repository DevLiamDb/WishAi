// WishAI : fenêtre de bureau autour du serveur Python local (dashboard, modèles, SFT, chat).
//
// Fermer la fenêtre pendant un entraînement ne l'arrête pas : la page et le chat sont détruits,
// il reste ce petit programme (icône près de l'horloge), le serveur et l'entraînement.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

#[cfg_attr(windows, path = "windows.rs")]
#[cfg_attr(not(windows), path = "other.rs")]
mod systeme;
mod language;

use std::io::{Read, Write};
use std::net::{TcpListener, TcpStream};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::atomic::{AtomicBool, AtomicU16, Ordering::SeqCst};
use std::sync::Mutex;
use std::time::{Duration, Instant};

use serde_json::Value;
use tauri::menu::{CheckMenuItem, Menu, MenuItem, PredefinedMenuItem};
#[cfg(target_os = "macos")]
use tauri::menu::Submenu;
use tauri::tray::{MouseButton, MouseButtonState, TrayIcon, TrayIconBuilder, TrayIconEvent};
use language::{tr, trf};
use tauri::{AppHandle, Manager, RunEvent, Url, WebviewUrl, WebviewWindowBuilder, Wry};

#[derive(Default)]
struct Etat {
    serveur: Mutex<Option<Child>>,
    port: AtomicU16,
    fond: AtomicBool,    // la fenêtre est fermée, l'entraînement continue
    quitte: AtomicBool,  // « Arrêter et quitter » a été choisi
    ouverture: Mutex<()>,
    pret: AtomicBool,    // le serveur a répondu : avant cela, rien ne peut s'entraîner
    eveille: AtomicBool, // « Garder le PC éveillé » est coché
    finie: Mutex<String>, // IA terminée pendant que la fenêtre était fermée
    lignes: Mutex<Option<Lignes>>,
}

/// Les lignes du menu de l'icône qui changent pendant l'entraînement.
#[derive(Clone)]
struct Lignes {
    titre: MenuItem<Wry>,
    pause: MenuItem<Wry>,
    arreter: MenuItem<Wry>,
}

/// Dossier WishAI : variable WISHAI_DIR, sinon on remonte depuis l'exécutable.
fn racine() -> Option<PathBuf> {
    let depuis_env = std::env::var_os("WISHAI_DIR").map(PathBuf::from);
    let exe = std::env::current_exe().ok()?;
    depuis_env
        .into_iter()
        .chain(exe.ancestors().map(PathBuf::from))
        .find(|d| d.join("src").join("dashboard.py").is_file())
}

/// Le Python de WishAI (installateur ou premier lancement), sinon celui de l'ordinateur.
fn python(dossier: &Path) -> PathBuf {
    let local = dossier.join(if cfg!(windows) { ".venv/Scripts/python.exe" } else { ".venv/bin/python" });
    match std::env::var_os("WISHAI_PYTHON") {
        Some(choisi) => choisi.into(),
        None if local.is_file() => local,
        None => if cfg!(windows) { "python" } else { "python3" }.into(),
    }
}

fn port_libre() -> u16 {
    // Port fixe de préférence : le navigateur intégré garde ainsi ses brouillons.
    essayer_port(8763)
        .or_else(|_| essayer_port(0))
        .unwrap_or(8763)
}

/// Le port doit être libre en IPv4 et sur ::1, que « localhost » essaie en premier.
fn essayer_port(voulu: u16) -> std::io::Result<u16> {
    let v4 = TcpListener::bind(("127.0.0.1", voulu))?;
    let port = v4.local_addr()?.port();
    // Un programme qui répond déjà sur ::1 se ferait passer pour WishAI : autre port.
    let v6 = std::net::SocketAddr::from((std::net::Ipv6Addr::LOCALHOST, port));
    if TcpStream::connect_timeout(&v6, Duration::from_millis(200)).is_ok() {
        return Err(std::io::ErrorKind::AddrInUse.into());
    }
    Ok(port)
}

fn sans_fenetre(cmd: &mut Command) -> &mut Command {
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        cmd.creation_flags(0x0800_0000); // CREATE_NO_WINDOW
    }
    cmd
}

/// Démarre le serveur s'il ne tourne pas déjà.
fn lancer_serveur(etat: &Etat) -> Result<(), String> {
    let mut serveur = etat.serveur.lock().unwrap();
    if serveur.as_mut().is_some_and(|s| matches!(s.try_wait(), Ok(None))) {
        return Ok(());
    }
    let dossier = racine().ok_or_else(|| tr("Dossier WishAI introuvable. Garde l'application dans le dossier WishAI."))?;
    let port = port_libre();
    // Les erreurs de Python restent lisibles : sans ça, un serveur qui plante ne laisse aucune trace.
    let journal = std::fs::create_dir_all(dossier.join("system"))
        .and_then(|_| std::fs::File::create(dossier.join("system").join("serveur.log")))
        .map_or_else(|_| Stdio::null(), Stdio::from);
    let mut cmd = Command::new(python(&dossier));
    cmd.args(["-u", "src/dashboard.py"])
        .current_dir(dossier)
        .env("WISHAI_APP", "1")
        .env("WISHAI_PORT", port.to_string())
        .env("PYTHONUTF8", "1")
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(journal);
    let enfant = sans_fenetre(&mut cmd).spawn().map_err(|e| trf("Python est introuvable : {0}", &[&e.to_string()]))?;
    systeme::lier(&enfant);
    *serveur = Some(enfant);
    etat.port.store(port, SeqCst);
    etat.pret.store(false, SeqCst);
    Ok(())
}

fn serveur_arrete(etat: &Etat) -> bool {
    etat.serveur.lock().unwrap().as_mut().is_some_and(|s| !matches!(s.try_wait(), Ok(None)))
}

/// Attend que le serveur réponde ; renonce s'il s'est arrêté ou au bout d'une minute.
fn attendre_serveur(etat: &Etat) -> bool {
    let port = etat.port.load(SeqCst);
    let debut = Instant::now();
    while TcpStream::connect(("127.0.0.1", port)).is_err() {
        if serveur_arrete(etat) || debut.elapsed() > Duration::from_secs(60) {
            systeme::erreur(&tr("Le serveur de WishAI n'a pas démarré. Vérifie que Python et ses modules sont installés."));
            return false;
        }
        std::thread::sleep(Duration::from_millis(200));
    }
    etat.pret.store(true, SeqCst);
    true
}

/// Fenêtre ouverte et serveur tombé : on le relance, sinon la page reste « localhost a refusé de se connecter ».
fn veiller(app: AppHandle) {
    let mut essais = 0;
    while essais < 3 {
        std::thread::sleep(Duration::from_secs(2));
        let etat = app.state::<Etat>();
        let _une_a_la_fois = etat.ouverture.lock().unwrap();
        let Some(fenetre) = app.get_webview_window("main") else { continue };
        if etat.quitte.load(SeqCst) || !etat.pret.load(SeqCst) || !serveur_arrete(&etat) {
            continue;
        }
        essais += 1;
        if lancer_serveur(&etat).is_ok() && attendre_serveur(&etat) {
            let _ = fenetre.navigate(accueil(etat.port.load(SeqCst), ""));
        }
    }
}

fn arreter_serveur(etat: &Etat) {
    let Some(mut enfant) = etat.serveur.lock().unwrap().take() else { return };
    // Tout l'arbre : serveur, moniteur, chat, entraînement.
    #[cfg(windows)]
    let _ = sans_fenetre(Command::new("taskkill").args(["/T", "/F", "/PID", &enfant.id().to_string()])).status();
    #[cfg(unix)]
    {
        // SIGTERM d'abord pour que dashboard.py exécute atexit (app_api.fermer()) et coupe chat/train.
        let _ = Command::new("kill").args(["-TERM", &enfant.id().to_string()]).status();
        let debut = Instant::now();
        while debut.elapsed() < Duration::from_secs(3) {
            if matches!(enfant.try_wait(), Ok(Some(_))) {
                return;
            }
            std::thread::sleep(Duration::from_millis(100));
        }
    }
    let _ = enfant.kill();
    let _ = enfant.wait();
}

/// Appelle le serveur ; None s'il ne répond pas à temps.
fn appeler(port: u16, methode: &str, chemin: &str, delai: u64) -> Option<Value> {
    let mut flux = TcpStream::connect(("127.0.0.1", port)).ok()?;
    flux.set_read_timeout(Some(Duration::from_secs(delai))).ok()?;
    let requete = format!(
        "{methode} {chemin} HTTP/1.0\r\nHost: localhost:{port}\r\nContent-Type: application/json\r\nContent-Length: 2\r\n\r\n{{}}"
    );
    flux.write_all(requete.as_bytes()).ok()?;
    let mut reponse = String::new();
    flux.read_to_string(&mut reponse).ok()?;
    serde_json::from_str(reponse.split_once("\r\n\r\n")?.1).ok()
}

fn statut(etat: &Etat, delai: u64) -> Option<Value> {
    appeler(etat.port.load(SeqCst), "GET", "/api/app/status", delai)
}

/// Dans le doute (serveur lent, PC saturé), on considère que oui : se tromper perdrait l'IA.
fn entrainement_en_cours(etat: &Etat) -> bool {
    let vivant = etat.serveur.lock().unwrap().as_mut().is_some_and(|s| matches!(s.try_wait(), Ok(None)));
    vivant && etat.pret.load(SeqCst) && statut(etat, 5).is_none_or(|s| s["en_cours"] == true)
}

/// Export ou téléchargement en cours : arrêter le serveur maintenant le couperait.
fn tache_en_cours(etat: &Etat) -> Option<String> {
    if !etat.pret.load(SeqCst) || serveur_arrete(etat) {
        return None;
    }
    statut(etat, 5)?["tache"].as_str().map(Into::into)
}

/// Attend la fin de l'export ou du téléchargement. Faux si WishAI est rouvert ou quitté entre-temps.
fn attendre_tache(etat: &Etat) -> bool {
    while tache_en_cours(etat).is_some() {
        std::thread::sleep(Duration::from_secs(3));
        if !etat.fond.load(SeqCst) || etat.quitte.load(SeqCst) {
            return false;
        }
        if etat.eveille.load(SeqCst) {
            systeme::rester_eveille();
        }
    }
    true
}

/// La fenêtre est fermée sans entraînement, mais un export ou un téléchargement n'est pas fini.
fn finir_la_tache(app: &AppHandle, tache: &str) {
    let etat = app.state::<Etat>();
    if etat.fond.swap(true, SeqCst) {
        return;
    }
    let titre = tr(if tache == "export" { "export en cours" } else { "téléchargement en cours" });
    if let Err(e) = icone(app).and_then(|_| menu_fini(app, &titre, false)) {
        eprintln!("icône : {e}");
    }
    let app = app.clone();
    std::thread::spawn(move || {
        annoncer(&app, &titre, &tr("WishAI reste près de l'horloge le temps de finir."));
        let etat = app.state::<Etat>();
        appeler(etat.port.load(SeqCst), "POST", "/api/app/background", 10);
        if !attendre_tache(&etat) {
            return;
        }
        let _une_a_la_fois = etat.ouverture.lock().unwrap();
        if !etat.fond.load(SeqCst) {
            return;
        }
        arreter_serveur(&etat);
        let _ = menu_fini(&app, &tr("Terminé"), false);
        annoncer(&app, &tr("Terminé"), &tr("Rouvre WishAI pour voir le résultat."));
    });
}

fn nom_ia(statut: &Value) -> String {
    match statut["nom"].as_str() {
        Some(nom) if !nom.is_empty() => trf("« {0} »", &[nom]),
        _ => tr("Ton IA"),
    }
}

/// Montre la fenêtre, ou la recrée si elle a été fermée. À appeler hors du fil principal :
/// Windows se bloque si une fenêtre web est créée pendant le traitement d'un événement.
fn ouvrir(app: &AppHandle, page: Option<&str>) {
    let etat = app.state::<Etat>();
    let _une_a_la_fois = etat.ouverture.lock().unwrap();
    if etat.quitte.load(SeqCst) {
        return;
    }
    if let Some(fenetre) = app.get_webview_window("main") {
        let _ = fenetre.unminimize();
        let _ = fenetre.set_focus();
        return;
    }
    if let Err(e) = lancer_serveur(&etat) {
        systeme::erreur(&e);
        if !etat.fond.load(SeqCst) {
            app.exit(1);
        }
        return;
    }
    let creer = || -> tauri::Result<_> {
        let bouton = MenuItem::with_id(app, "accueil", tr("Accueil"), true, None::<&str>)?;
        #[cfg(target_os = "macos")]
        let barre = {
            let menu_app = Submenu::with_items(
                app,
                "WishAI",
                true,
                &[&bouton, &PredefinedMenuItem::separator(app)?, &PredefinedMenuItem::quit(app, None)?],
            )?;
            let menu_edit = Submenu::with_items(
                app,
                "Edit",
                true,
                &[
                    &PredefinedMenuItem::undo(app, None)?,
                    &PredefinedMenuItem::redo(app, None)?,
                    &PredefinedMenuItem::separator(app)?,
                    &PredefinedMenuItem::cut(app, None)?,
                    &PredefinedMenuItem::copy(app, None)?,
                    &PredefinedMenuItem::paste(app, None)?,
                    &PredefinedMenuItem::select_all(app, None)?,
                ],
            )?;
            Menu::with_items(app, &[&menu_app, &menu_edit])?
        };
        #[cfg(not(target_os = "macos"))]
        let barre = Menu::with_items(app, &[&bouton])?;
        WebviewWindowBuilder::new(app, "main", WebviewUrl::App(format!("index.html#{}", language::courante()).into()))
            .title("WishAI")
            .inner_size(1200.0, 820.0)
            .min_inner_size(420.0, 560.0)
            .menu(barre)
            // La langue se change dans la page, qui se recharge ensuite
            .on_page_load(move |_, _| {
                let _ = bouton.set_text(tr("Accueil"));
            })
            .build()
    };
    let fenetre = match creer() {
        Ok(f) => f,
        Err(e) => {
            systeme::erreur(&trf("Impossible d'ouvrir la fenêtre : {0}", &[&e.to_string()]));
            if !etat.fond.load(SeqCst) {
                app.exit(1); // sinon il resterait un programme invisible
            }
            return;
        }
    };
    etat.fond.store(false, SeqCst);
    let finie = std::mem::take(&mut *etat.finie.lock().unwrap());
    if let Some(icone) = app.tray_by_id("wishai") {
        let _ = icone.set_visible(false);
    }
    let _ = fenetre.set_focus();

    if !attendre_serveur(&etat) {
        return;
    }
    let port = etat.port.load(SeqCst);
    // Une IA vient de finir : on montre son bilan, sauf si une autre page est demandée.
    let fragment = if finie.is_empty() { String::new() } else { format!("{}={finie}", page.unwrap_or("bilan")) };
    let _ = fenetre.navigate(accueil(port, &fragment));
}

fn accueil(port: u16, fragment: &str) -> Url {
    let mut url: Url = format!("http://localhost:{port}/ui/index.html").parse().expect("adresse valide");
    url.set_fragment(Some(fragment).filter(|f| !f.is_empty()));
    url
}

fn ouvrir_a_part(app: &AppHandle, page: Option<&'static str>) {
    let app = app.clone();
    std::thread::spawn(move || ouvrir(&app, page));
}

fn ligne(app: &AppHandle, id: &str, texte: &str) -> tauri::Result<MenuItem<Wry>> {
    MenuItem::with_id(app, id, texte, true, None::<&str>)
}

fn menu_en_cours(app: &AppHandle) -> tauri::Result<Menu<Wry>> {
    let etat = app.state::<Etat>();
    let lignes = Lignes {
        titre: MenuItem::with_id(app, "titre", tr("Entraînement en cours"), false, None::<&str>)?,
        pause: MenuItem::with_id(app, "pause", tr("Mettre en pause"), false, None::<&str>)?,
        arreter: ligne(app, "arreter", &tr("Arrêter l'entraînement"))?,
    };
    let trait_ = PredefinedMenuItem::separator(app)?;
    let menu = Menu::with_items(
        app,
        &[
            &lignes.titre,
            &trait_,
            &ligne(app, "ouvrir", &tr("Ouvrir WishAI"))?,
            &lignes.pause,
            &lignes.arreter,
            &CheckMenuItem::with_id(app, "eveille", tr("Garder le PC éveillé"), true, etat.eveille.load(SeqCst), None::<&str>)?,
            &PredefinedMenuItem::separator(app)?,
            &ligne(app, "quitter", &tr("Arrêter et quitter"))?,
        ],
    )?;
    *etat.lignes.lock().unwrap() = Some(lignes);
    Ok(menu)
}

/// Plus rien ne tourne : le menu propose la suite.
fn menu_fini(app: &AppHandle, titre: &str, prete: bool) -> tauri::Result<()> {
    let Some(icone) = app.tray_by_id("wishai") else { return Ok(()) };
    let menu = Menu::with_items(
        app,
        &[
            &MenuItem::with_id(app, "titre", titre, false, None::<&str>)?,
            &PredefinedMenuItem::separator(app)?,
        ],
    )?;
    if prete {
        menu.append(&ligne(app, "bilan", &tr("Voir le bilan"))?)?;
        menu.append(&ligne(app, "discuter", &tr("Discuter avec elle"))?)?;
    }
    menu.append_items(&[
        &ligne(app, "ouvrir", &tr("Ouvrir WishAI"))?,
        &PredefinedMenuItem::separator(app)?,
        &ligne(app, "quitter", &tr("Quitter"))?,
    ])?;
    icone.set_menu(Some(menu))
}

/// Met à jour le menu et la bulle de l'icône.
fn afficher(app: &AppHandle, s: &Value) {
    let etat = app.state::<Etat>();
    let Some(lignes) = etat.lignes.lock().unwrap().clone() else { return };
    let voulue = s["pause_voulue"] == true;
    let suite = if s["arret"] == true {
        tr("enregistrement…")
    } else if voulue {
        tr("en pause")
    } else if s["pause"] == true {
        tr("en pause, le PC manque de mémoire ou chauffe")
    } else {
        s["progression"].as_f64().map_or_else(|| tr("préparation…"), |p| format!("{} %", p.floor()))
    };
    let titre = trf("{0} : {1}", &[&nom_ia(s), &suite]);
    if lignes.titre.text().is_ok_and(|t| t != titre) {
        let _ = lignes.titre.set_text(&titre);
        if let Some(icone) = app.tray_by_id("wishai") {
            let _ = icone.set_tooltip(Some(format!("WishAI, {titre}")));
        }
    }
    let _ = lignes.pause.set_text(tr(if voulue { "Reprendre" } else { "Mettre en pause" }));
    let _ = lignes.pause.set_enabled(voulue || s["peut_pauser"] == true);
    let _ = lignes.arreter.set_enabled(s["arret"] != true);
}

/// Un clic du menu : l'ordre part au serveur, puis le menu se met à jour.
fn ordonner(app: &AppHandle, ordre: &'static str) {
    let app = app.clone();
    std::thread::spawn(move || {
        let etat = app.state::<Etat>();
        let chemin = match ordre {
            "pause" if statut(&etat, 10).is_some_and(|s| s["pause_voulue"] == true) => "/api/app/resume",
            "pause" => "/api/app/pause",
            _ => "/api/app/stop",
        };
        appeler(etat.port.load(SeqCst), "POST", chemin, 30);
        if let Some(s) = statut(&etat, 10) {
            afficher(&app, &s);
        }
    });
}

/// L'icône près de l'horloge, créée une seule fois puis cachée ou montrée.
fn icone(app: &AppHandle) -> tauri::Result<TrayIcon> {
    let menu = menu_en_cours(app)?;
    if let Some(icone) = app.tray_by_id("wishai") {
        icone.set_menu(Some(menu))?;
        icone.set_visible(true)?;
        return Ok(icone);
    }
    let mut icone = TrayIconBuilder::with_id("wishai")
        .menu(&menu)
        .show_menu_on_left_click(false)
        .on_tray_icon_event(|icone, evenement| {
            if let TrayIconEvent::Click { button: MouseButton::Left, button_state: MouseButtonState::Up, .. } = evenement {
                ouvrir_a_part(icone.app_handle(), None);
            }
        });
    if let Some(image) = app.default_window_icon() {
        icone = icone.icon(image.clone());
    }
    icone.build(app)
}

fn annoncer(app: &AppHandle, titre: &str, texte: &str) {
    let Some(icone) = app.tray_by_id("wishai") else { return };
    let _ = icone.set_tooltip(Some(trf("{0} : {1}", &["WishAI", titre])));
    let _ = icone.set_visible(true);
    systeme::notifier(&icone, titre, texte);
}

/// La fenêtre vient de se fermer pendant un entraînement : on garde le strict minimum, et on prévient à la fin.
fn passer_en_fond(app: &AppHandle) {
    let etat = app.state::<Etat>();
    if etat.fond.swap(true, SeqCst) {
        return;
    }
    if let Err(e) = icone(app) {
        eprintln!("icône : {e}"); // sans icône, relancer WishAI rouvre quand même la fenêtre
    }
    let app = app.clone();
    std::thread::spawn(move || {
        annoncer(&app, &tr("l'entraînement continue"), &tr("Tu peux laisser WishAI fermé. Clique sur son icône près de l'horloge pour revenir."));
        let etat = app.state::<Etat>();
        appeler(etat.port.load(SeqCst), "POST", "/api/app/background", 10);
        surveiller(&app, &etat);
    });
}

fn surveiller(app: &AppHandle, etat: &Etat) {
    if let Some(s) = statut(etat, 10) {
        afficher(app, &s);
    }
    loop {
        std::thread::sleep(Duration::from_secs(3));
        if !etat.fond.load(SeqCst) || etat.quitte.load(SeqCst) {
            return;
        }
        let s = statut(etat, 10);
        if entrainement_vivant(etat, &s) {
            if let Some(s) = &s {
                afficher(app, s);
            }
            if etat.eveille.load(SeqCst) {
                systeme::rester_eveille();
            }
            continue;
        }
        if !attendre_tache(etat) {
            return; // un téléchargement lancé pendant l'entraînement doit finir avant l'arrêt
        }
        let _une_a_la_fois = etat.ouverture.lock().unwrap();
        if !etat.fond.load(SeqCst) {
            return; // rouverte entre-temps : la page montre elle-même la fin
        }
        arreter_serveur(etat); // plus rien à faire : on rend toute la mémoire
        let s = s.unwrap_or_default();
        let nom = nom_ia(&s);
        let code = s["code"].as_i64();
        if code == Some(0) {
            *etat.finie.lock().unwrap() = s["nom"].as_str().unwrap_or_default().into();
        }
        let titre = match code {
            Some(0) => trf("{0} est prête", &[&nom]),
            Some(4) => trf("{0} est arrêtée", &[&nom]),
            _ => tr("L'entraînement n'a pas abouti"),
        };
        let _ = menu_fini(app, &titre, code == Some(0));
        match code {
            Some(0) => annoncer(app, &titre, &tr("Clique sur l'icône pour voir son bilan.")),
            Some(4) => annoncer(app, &titre, &tr("Ce qu'elle a appris est enregistré.")),
            _ => annoncer(app, &titre, s["derniere_ligne"].as_str().unwrap_or(&tr("Le serveur s'est arrêté."))),
        }
        return;
    }
}

fn entrainement_vivant(etat: &Etat, s: &Option<Value>) -> bool {
    match s {
        Some(s) => s["en_cours"] == true,
        None => etat.serveur.lock().unwrap().as_mut().is_some_and(|p| matches!(p.try_wait(), Ok(None))),
    }
}

/// Laisse l'IA enregistrer ce qu'elle a appris avant de tout fermer.
fn arreter_et_quitter(app: &AppHandle) {
    let etat = app.state::<Etat>();
    if etat.quitte.swap(true, SeqCst) {
        return;
    }
    if entrainement_en_cours(&etat) {
        if let Some(icone) = app.tray_by_id("wishai") {
            let _ = icone.set_tooltip(Some(tr("WishAI : enregistrement de ton IA…")));
        }
        appeler(etat.port.load(SeqCst), "POST", "/api/app/stop", 30);
        let debut = Instant::now(); // le serveur force lui-même l'arrêt au bout de 90 s
        while entrainement_en_cours(&etat) && debut.elapsed() < Duration::from_secs(110) {
            std::thread::sleep(Duration::from_millis(500));
        }
    }
    app.exit(0);
}

fn main() {
    systeme::preparer_environnement();
    // Une seule application : la relancer montre la fenêtre de celle qui tourne déjà.
    let Some(appel) = systeme::premiere_instance() else { return };

    tauri::Builder::default()
        .manage(Etat::default())
        .setup(move |app| {
            let app = app.handle().clone();
            ouvrir_a_part(&app, None);
            let veilleur = app.clone();
            std::thread::spawn(move || veiller(veilleur));
            std::thread::spawn(move || {
                while appel.attendre() {
                    ouvrir(&app, None);
                }
            });
            Ok(())
        })
        .on_menu_event(|app, event| match event.id().as_ref() {
            "accueil" => {
                if let Some(fenetre) = app.get_webview_window("main") {
                    let _ = fenetre.navigate(accueil(app.state::<Etat>().port.load(SeqCst), "accueil"));
                }
            }
            "ouvrir" => ouvrir_a_part(app, None),
            "bilan" => ouvrir_a_part(app, Some("bilan")),
            "discuter" => ouvrir_a_part(app, Some("discuter")),
            "pause" => ordonner(app, "pause"),
            "arreter" => ordonner(app, "stop"),
            "eveille" => {
                app.state::<Etat>().eveille.fetch_xor(true, SeqCst);
            }
            "quitter" => {
                let app = app.clone();
                std::thread::spawn(move || arreter_et_quitter(&app));
            }
            _ => {}
        })
        .build(tauri::generate_context!())
        .expect("impossible de démarrer WishAI")
        .run(|app, event| match event {
            // Dernière fenêtre fermée. `code` est rempli quand c'est nous qui quittons.
            RunEvent::ExitRequested { code: None, api, .. } => {
                if entrainement_en_cours(&app.state::<Etat>()) {
                    api.prevent_exit();
                    passer_en_fond(app);
                } else if let Some(tache) = tache_en_cours(&app.state::<Etat>()) {
                    api.prevent_exit();
                    finir_la_tache(app, &tache);
                }
            }
            RunEvent::Exit => arreter_serveur(&app.state::<Etat>()),
            _ => {}
        });
}
