// Ce que Windows seul sait faire : instance unique, notification, boîte d'erreur.
use std::os::windows::io::AsRawHandle;
use std::ptr::null;
use std::sync::OnceLock;

use tauri::tray::TrayIcon;
use windows_sys::Win32::Foundation::{GetLastError, ERROR_ALREADY_EXISTS, HANDLE, WAIT_OBJECT_0};
use windows_sys::Win32::Globalization::GetUserDefaultUILanguage;
use windows_sys::Win32::System::JobObjects::{
    AssignProcessToJobObject, CreateJobObjectW, JobObjectExtendedLimitInformation, SetInformationJobObject,
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION, JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE,
};
use windows_sys::Win32::System::Power::{SetThreadExecutionState, ES_SYSTEM_REQUIRED};
use windows_sys::Win32::System::Threading::{CreateEventW, SetEvent, WaitForSingleObject, INFINITE};
use windows_sys::Win32::UI::Shell::{
    Shell_NotifyIconW, NIF_INFO, NIIF_LARGE_ICON, NIIF_USER, NIM_MODIFY, NOTIFYICONDATAW,
};
use windows_sys::Win32::UI::WindowsAndMessaging::{
    AllowSetForegroundWindow, MessageBoxW, ASFW_ANY, MB_ICONERROR,
};

fn large(s: &str) -> Vec<u16> {
    s.encode_utf16().chain(Some(0)).collect()
}

pub fn preparer_environnement() {}

/// Le serveur et ce qu'il lance s'arrêtent avec WishAI, même si WishAI est tué.
pub fn lier(enfant: &std::process::Child) {
    static GROUPE: OnceLock<usize> = OnceLock::new();
    unsafe {
        let groupe = *GROUPE.get_or_init(|| {
            let groupe = CreateJobObjectW(null(), null());
            let mut limites: JOBOBJECT_EXTENDED_LIMIT_INFORMATION = std::mem::zeroed();
            limites.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
            SetInformationJobObject(
                groupe,
                JobObjectExtendedLimitInformation,
                (&limites as *const JOBOBJECT_EXTENDED_LIMIT_INFORMATION).cast(),
                size_of_val(&limites) as u32,
            );
            groupe as usize
        });
        AssignProcessToJobObject(groupe as HANDLE, enfant.as_raw_handle() as HANDLE);
    }
}

pub struct Appel(HANDLE);
unsafe impl Send for Appel {}

impl Appel {
    /// Attend que WishAI soit relancé.
    pub fn attendre(&self) -> bool {
        unsafe { WaitForSingleObject(self.0, INFINITE) == WAIT_OBJECT_0 }
    }
}

/// None si WishAI tourne déjà : il est alors prévenu et montre sa fenêtre.
pub fn premiere_instance() -> Option<Appel> {
    unsafe {
        let evenement = CreateEventW(null(), 0, 0, large("Local\\WishAI-ouvrir").as_ptr());
        if GetLastError() == ERROR_ALREADY_EXISTS {
            AllowSetForegroundWindow(ASFW_ANY);
            SetEvent(evenement);
            return None;
        }
        Some(Appel(evenement))
    }
}

pub fn en_francais() -> bool {
    unsafe { GetUserDefaultUILanguage() & 0x3ff == 0x0c }
}

pub fn erreur(texte: &str) {
    unsafe { MessageBoxW(std::ptr::null_mut(), large(texte).as_ptr(), large("WishAI").as_ptr(), MB_ICONERROR) };
}

/// Repousse la mise en veille automatique. À rappeler régulièrement ; l'écran peut s'éteindre.
pub fn rester_eveille() -> bool {
    unsafe { SetThreadExecutionState(ES_SYSTEM_REQUIRED) != 0 }
}

fn copier(cible: &mut [u16], texte: &str) {
    let max = cible.len() - 1;
    for (c, u) in cible[..max].iter_mut().zip(texte.encode_utf16()) {
        *c = u;
    }
}

pub fn notifier(icone: &TrayIcon, titre: &str, texte: &str) {
    let mut titre = titre.to_string();
    if let Some(c) = titre.get_mut(..1) {
        c.make_ascii_uppercase();
    }
    let texte = texte.to_string();
    let _ = icone.with_inner_tray_icon(move |i| unsafe {
        let mut n: NOTIFYICONDATAW = std::mem::zeroed();
        n.cbSize = size_of::<NOTIFYICONDATAW>() as u32;
        n.hWnd = i.window_handle() as _;
        n.uFlags = NIF_INFO;
        n.dwInfoFlags = NIIF_USER | NIIF_LARGE_ICON;
        copier(&mut n.szInfoTitle, &titre);
        copier(&mut n.szInfo, &texte);
        // tray-icon garde le numéro de l'icône pour lui ; Windows refuse simplement les mauvais.
        let acceptee = (1..=8).any(|id| {
            n.uID = id;
            Shell_NotifyIconW(NIM_MODIFY, &n) != 0
        });
        if !acceptee {
            eprintln!("notification refusée");
        }
    });
}
