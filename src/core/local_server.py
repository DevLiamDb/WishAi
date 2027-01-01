"""
Serveur HTTP local réservé à l'utilisateur qui l'a lancé.

Écouter sur localhost ne suffit pas : un autre compte Windows du même PC peut s'y
connecter. Sous Windows, chaque connexion est donc comparée au compte du serveur,
et le port est pris en exclusivité pour qu'aucun autre programme ne le partage.
Ailleurs, ce module se comporte comme ThreadingHTTPServer.
"""

import ctypes
import os
import socket
import subprocess
import sys
import time
from http.server import ThreadingHTTPServer

_WINDOWS = os.name == "nt"
_LINUX = sys.platform.startswith("linux")
_MACOS = sys.platform == "darwin"

if _WINDOWS:
    from ctypes import wintypes

    _iphlpapi = ctypes.WinDLL("iphlpapi")
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    _kernel32.OpenProcess.restype = wintypes.HANDLE
    _kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    _kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    _advapi32.OpenProcessToken.argtypes = (wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE))
    _advapi32.GetTokenInformation.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p,
                                              wintypes.DWORD, ctypes.POINTER(wintypes.DWORD))
    _advapi32.GetLengthSid.argtypes = (ctypes.c_void_p,)


def pid_du_client(port_client, port_serveur):
    """Processus qui tient le bout client d'une connexion locale IPv4. None si introuvable."""
    taille = wintypes.DWORD(0)
    table = None
    for _ in range(5):                       # la table peut grandir entre deux appels
        tampon = ctypes.create_string_buffer(taille.value) if taille.value else None
        # AF_INET = 2, TCP_TABLE_OWNER_PID_CONNECTIONS = 4
        code = _iphlpapi.GetExtendedTcpTable(tampon, ctypes.byref(taille), False, 2, 4, 0)
        if code == 0 and tampon is not None:
            table = tampon
            break
    if table is None:
        return None
    nombre = ctypes.cast(table, ctypes.POINTER(wintypes.DWORD))[0]
    lignes = ctypes.cast(ctypes.byref(table, 4), ctypes.POINTER(wintypes.DWORD * 6))
    for i in range(nombre):
        _etat, adr, port_local, adr2, port_distant, pid = lignes[i]
        if (adr == 0x0100007F and adr2 == 0x0100007F
                and socket.ntohs(port_local & 0xFFFF) == port_client
                and socket.ntohs(port_distant & 0xFFFF) == port_serveur):
            return pid
    return None


def compte_du_processus(pid):
    """Identifiant (SID) du compte d'un processus, ou None s'il est inaccessible."""
    processus = _kernel32.OpenProcess(0x1000, False, pid)        # QUERY_LIMITED_INFORMATION
    if not processus:
        return None
    jeton = wintypes.HANDLE()
    try:
        if not _advapi32.OpenProcessToken(processus, 0x0008, ctypes.byref(jeton)):    # TOKEN_QUERY
            return None
        try:
            tampon = ctypes.create_string_buffer(256)
            taille = wintypes.DWORD()
            if not _advapi32.GetTokenInformation(jeton, 1, tampon, len(tampon), ctypes.byref(taille)):
                return None
            sid = ctypes.cast(tampon, ctypes.POINTER(ctypes.c_void_p))[0]
            return ctypes.string_at(sid, _advapi32.GetLengthSid(sid))
        finally:
            _kernel32.CloseHandle(jeton)
    finally:
        _kernel32.CloseHandle(processus)


def _uid_client_linux(port_client, port_serveur):
    """Lit /proc/net/tcp pour trouver l'UID propriétaire de la connexion loopback établie."""
    cible_loc = f"0100007F:{port_client:04X}"
    cible_dst = f"0100007F:{port_serveur:04X}"
    try:
        with open("/proc/net/tcp", encoding="ascii", errors="ignore") as f:
            next(f, None)
            for ligne in f:
                cols = ligne.split()
                if len(cols) >= 8 and cols[1] == cible_loc and cols[2] == cible_dst and cols[3] == "01":
                    return int(cols[7])
    except OSError:
        return None
    return None


def _client_meme_utilisateur_macos(port_client, port_serveur):
    """Vérifie via lsof (natif) qu'un processus de l'utilisateur courant (autre que ce serveur)
    détient bien le bout client 127.0.0.1:port_client->127.0.0.1:port_serveur."""
    cible = f"n127.0.0.1:{port_client}->127.0.0.1:{port_serveur}"
    mon_pid = str(os.getpid())
    try:
        r = subprocess.run(
            ["lsof", "-nP", "-a", "-u", str(os.getuid()),
             f"-iTCP@127.0.0.1:{port_client}", "-F", "pn"],
            capture_output=True, text=True, timeout=1,
        )
    except (OSError, subprocess.SubprocessError):
        return True  # lsof indisponible ou lent : repli ouvert
    if r.returncode != 0 and not r.stdout:
        return False
    pid_courant = None
    for ligne in r.stdout.splitlines():
        if ligne.startswith("p"):
            pid_courant = ligne[1:]
        elif ligne == cible and pid_courant and pid_courant != mon_pid:
            return True
    return False


def meme_compte(port_client, port_serveur):
    """True seulement si le client et le serveur appartiennent au même compte utilisateur.

    • Windows : compare les SID via GetExtendedTcpTable.
    • Linux   : compare les UID via /proc/net/tcp (repli ouvert si /proc est masqué en conteneur).
    • macOS   : compare les UID via lsof.
    """
    if _WINDOWS:
        pid = None
        for essai in range(5):
            pid = pid_du_client(port_client, port_serveur)
            if pid:
                break
            if essai < 4:
                time.sleep(0.05)
        if not pid:
            return False
        moi = compte_du_processus(os.getpid())
        lui = compte_du_processus(pid)
        return moi is not None and lui is not None and lui == moi

    if _LINUX and hasattr(os, "getuid") and os.path.isfile("/proc/net/tcp"):
        uid = None
        for essai in range(3):
            uid = _uid_client_linux(port_client, port_serveur)
            if uid is not None:
                break
            if essai < 2:
                time.sleep(0.02)
        return uid is None or uid == os.getuid()

    if _MACOS and hasattr(os, "getuid"):
        return _client_meme_utilisateur_macos(port_client, port_serveur)

    return True


class ServeurLocal(ThreadingHTTPServer):
    allow_reuse_address = not _WINDOWS      # sous Windows, SO_REUSEADDR laisse voler le port

    def server_bind(self):
        if not _WINDOWS:
            return super().server_bind()
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        for essai in range(20):             # un serveur qui vient de fermer libère vite le port
            try:
                return super().server_bind()
            except OSError:
                if essai == 19:
                    raise
                time.sleep(0.25)

    def verify_request(self, request, client_address):
        return meme_compte(client_address[1], self.server_address[1])
