"""
Serveur HTTP local réservé à l'utilisateur qui l'a lancé.

Écouter sur localhost ne suffit pas : un autre compte Windows du même PC peut s'y
connecter. Sous Windows, chaque connexion est donc comparée au compte du serveur,
et le port est pris en exclusivité pour qu'aucun autre programme ne le partage.
Ailleurs, ce module se comporte comme ThreadingHTTPServer.
"""

import ctypes
import errno
import os
import socket
import subprocess
import sys
import threading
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


def pid_du_client_v6(port_client, port_serveur):
    """Comme pid_du_client, pour une connexion entre ::1 et ::1."""
    taille = wintypes.DWORD(0)
    table = None
    for _ in range(5):
        tampon = ctypes.create_string_buffer(taille.value) if taille.value else None
        # AF_INET6 = 23
        code = _iphlpapi.GetExtendedTcpTable(tampon, ctypes.byref(taille), False, 23, 4, 0)
        if code == 0 and tampon is not None:
            table = tampon
            break
    if table is None:
        return None
    boucle = bytes(15) + b"\x01"
    for i in range(ctypes.cast(table, ctypes.POINTER(wintypes.DWORD))[0]):
        # adresse, portée, port, adresse distante, portée, port distant, état, PID : 56 octets
        ligne = table.raw[4 + i * 56: 4 + (i + 1) * 56]
        port_local, port_distant = (int.from_bytes(ligne[p:p + 2], "big") for p in (20, 44))
        if (ligne[:16] == boucle and ligne[24:40] == boucle
                and port_local == port_client and port_distant == port_serveur):
            return int.from_bytes(ligne[52:56], "little")
    return None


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
    """UID propriétaire du bout client, d'après /proc/net/tcp et tcp6. None si introuvable.

    Un client peut joindre un serveur IPv4 par « ::ffff:127.0.0.1 » : il n'est alors que dans tcp6.
    Tous les états comptent (un client qui a fini d'écrire n'est plus « établi »), mais une ligne
    sans inode n'appartient plus à personne et afficherait l'UID 0."""
    for chemin, boucle in (("/proc/net/tcp", "0100007F"),
                           ("/proc/net/tcp6", "0000000000000000FFFF00000100007F")):
        cible_loc = f"{boucle}:{port_client:04X}"
        cible_dst = f"{boucle}:{port_serveur:04X}"
        try:
            with open(chemin, encoding="ascii", errors="ignore") as f:
                next(f, None)
                for ligne in f:
                    cols = ligne.split()
                    if len(cols) >= 10 and cols[1] == cible_loc and cols[2] == cible_dst and cols[9] != "0":
                        return int(cols[7])
        except OSError:
            continue
    return None


def _client_meme_utilisateur_macos(port_client, port_serveur):
    """Vérifie via lsof (natif) qu'un processus de l'utilisateur courant détient bien
    le bout client sortant 127.0.0.1:port_client->127.0.0.1:port_serveur
    (le socket accepté du serveur est en sens inverse : port_serveur->port_client)."""
    cible = f"n127.0.0.1:{port_client}->127.0.0.1:{port_serveur}"
    lsof = "/usr/sbin/lsof" if os.path.isfile("/usr/sbin/lsof") else "lsof"
    try:
        r = subprocess.run(
            [lsof, "-nP", "-a", "-u", str(os.getuid()),
             f"-iTCP@127.0.0.1:{port_client}", "-F", "n"],
            capture_output=True, text=True, timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return False  # sans réponse, rien ne prouve que c'est le même compte
    if r.returncode != 0 and not r.stdout:
        return False
    return cible in r.stdout.splitlines()


def meme_compte(port_client, port_serveur, ipv6=False):
    """True seulement si le client et le serveur appartiennent au même compte utilisateur.

    • Windows : compare les SID via GetExtendedTcpTable.
    • Linux   : compare les UID via /proc/net/tcp et tcp6 ; refusé si introuvable
      (contrôle absent seulement si /proc est masqué en conteneur).
    • macOS   : compare les UID via lsof.
    """
    if _WINDOWS:
        pid = None
        for essai in range(5):
            pid = (pid_du_client_v6 if ipv6 else pid_du_client)(port_client, port_serveur)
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
        return uid is not None and uid == os.getuid()

    if _MACOS and hasattr(os, "getuid"):
        return _client_meme_utilisateur_macos(port_client, port_serveur)

    return True


def reserver_ipv6(port):
    """Garde [::1]:port pour ce serveur, qui n'écoute qu'en IPv4.

    « localhost » essaie ::1 en premier : sans cela, un autre compte du PC pourrait y écouter
    et se faire passer pour WishAI. Sous Linux et macOS, réservé sans écouter, le port refuse la
    connexion et le navigateur passe à 127.0.0.1. Sous Windows, cela ne suffit pas (une écoute
    sur [::] recevrait la connexion) : ServeurLocal y écoute aussi. OSError si quelqu'un tient
    déjà le port ; None sans IPv6."""
    try:
        s = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
    except OSError:
        return None
    try:
        if _WINDOWS:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        s.bind(("::1", port))
    except OSError as e:
        s.close()
        if e.errno in (errno.EADDRINUSE, errno.EACCES):
            raise
        return None
    return s


def port_libre(*preferes):
    """Premier port libre en IPv4 comme sur ::1 : les préférés d'abord, sinon au hasard."""
    for port in (*preferes, *[0] * 20):
        with socket.socket() as s:
            try:
                s.bind(("localhost", port))
                port = s.getsockname()[1]
                v6 = reserver_ipv6(port)
            except OSError:
                continue
            if v6:
                v6.close()
            return port
    raise OSError("Aucun port libre sur ce PC.")


class ServeurLocal(ThreadingHTTPServer):
    allow_reuse_address = not _WINDOWS      # sous Windows, SO_REUSEADDR laisse voler le port

    _ipv6 = None

    def server_bind(self):
        if _WINDOWS:
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        for essai in range(20):             # un serveur qui vient de fermer libère vite le port
            try:
                super().server_bind()
                break
            except OSError:
                if essai == 19 or not _WINDOWS:
                    raise
                time.sleep(0.25)
        for essai in range(20):             # même attente pour ::1, par où passent les navigateurs sous Windows
            try:
                self._ipv6 = reserver_ipv6(self.server_address[1])
                break
            except OSError:
                if essai == 19 or not _WINDOWS:
                    self.socket.close()
                    raise
                time.sleep(0.25)

    def server_activate(self):
        super().server_activate()
        if _WINDOWS and self._ipv6:
            self._ipv6.listen(self.request_queue_size)
            threading.Thread(target=self._servir_ipv6, args=(self._ipv6,), daemon=True).start()

    def _servir_ipv6(self, ecoute):
        while True:
            try:
                requete, adresse = ecoute.accept()
            except OSError:
                if ecoute.fileno() < 0:             # server_close
                    return
                time.sleep(0.05)
                continue
            try:
                if self.verify_request(requete, adresse):
                    self.process_request(requete, adresse)
                    continue
            except Exception:
                self.handle_error(requete, adresse)
            self.shutdown_request(requete)

    def server_close(self):
        if self._ipv6:
            self._ipv6.close()
        super().server_close()

    def verify_request(self, request, client_address):
        return meme_compte(client_address[1], self.server_address[1], len(client_address) == 4)
