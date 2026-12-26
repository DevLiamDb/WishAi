"""
Sécurité des serveurs HTTP locaux de WishAI (dashboard, monitor, chat).

Les serveurs n'écoutent que sur localhost, mais un navigateur peut quand même
leur envoyer des requêtes depuis n'importe quel site (CSRF, DNS rebinding, CORS
ouvert). Ce module fournit trois protections, sans dépendance :

  1. requete_locale_ok()   → refuse un Host ou un Origin qui n'est pas local
  2. chemin_statique_ok()  → liste blanche de fichiers servis (jamais system/,
                             config, tokens, code source, checkpoints...)
  3. nom_modele_valide()   → un nom de modèle ne peut pas sortir de model/

Aucune réponse n'envoie plus « Access-Control-Allow-Origin: * » : les pages de
WishAI sont servies par le même serveur que leur API (même origine), le CORS
n'est donc pas nécessaire.
"""

import os
import re
import posixpath
from urllib.parse import unquote, urlparse

HOTES_LOCAUX = ("localhost", "127.0.0.1", "[::1]", "::1")

# Fichiers exacts servis par le dashboard (chemins URL, sans paramètres)
_STATIQUE_EXACT = {
    "/src/datasets.json",        # catalogue affiché par la bibliothèque
    "/src/catalogue.json",       # les sources trouvées en plus
    "/system/session.json",      # détecté par le dashboard (nouvelle session)
    "/model/active.json",
}
# Préfixes autorisés (interfaces web)
_STATIQUE_PREFIXES = ("/ui/",)
# Fichiers de données par modèle lus par les interfaces
_MODELE_FICHIERS = re.compile(
    r"^/model/[\w\-][\w.\- ]{0,63}/"
    r"(log_active|insights)\.json$"
)
_EXT_STATIQUES = {
    ".html", ".css", ".js", ".json", ".png", ".jpg", ".jpeg", ".svg",
    ".ico", ".gif", ".webp", ".woff", ".woff2", ".map",
}

_NOM_MODELE = re.compile(r"[\w\-][\w.\- ]{0,63}")
# Windows réserve ces noms, même suivis d'une extension
_NOM_RESERVE = re.compile(r"(con|prn|aux|nul|com\d|lpt\d)(\..*)?", re.IGNORECASE)

# Aucun script intégré aux pages, et des connexions limitées à ce serveur et aux trois
# services interrogés par la bibliothèque : un texte piégé ne peut rien exécuter ni envoyer.
_CSP = "; ".join((
    "default-src 'self'",
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data: blob:",
    "media-src 'self' blob:",
    "connect-src 'self' https://huggingface.co https://datasets-server.huggingface.co https://api.github.com",
    "object-src 'none'",
    "base-uri 'none'",
    "form-action 'none'",
    "frame-ancestors 'none'",
))


def entetes_securite(handler):
    """En-têtes communs à toutes les réponses du tableau de bord et du chat."""
    handler.send_header("Content-Security-Policy", _CSP)
    handler.send_header("X-Content-Type-Options", "nosniff")
    handler.send_header("X-Frame-Options", "DENY")
    handler.send_header("Referrer-Policy", "no-referrer")
    handler.send_header("Cache-Control", "no-cache")   # pas d'interface périmée après une mise à jour


def est_json(headers):
    """Un formulaire d'un autre site ne peut pas envoyer ce type : seules nos pages le peuvent."""
    return headers.get("Content-Type", "").split(";")[0].strip().lower() == "application/json"


def _host_sans_port(host):
    host = (host or "").strip().lower()
    if host.startswith("["):                 # IPv6 : [::1]:8000
        fin = host.find("]")
        return host[:fin + 1] if fin != -1 else host
    return host.rsplit(":", 1)[0] if ":" in host else host


def origine_locale(origin):
    """True si l'en-tête Origin désigne une page servie par localhost."""
    if not origin:
        return True                          # requête sans Origin (même origine, curl...)
    try:
        u = urlparse(origin)
    except Exception:
        return False
    return u.scheme in ("http", "https") and _host_sans_port(u.netloc) in HOTES_LOCAUX


def _port(netloc):
    netloc = (netloc or "").strip()
    reste = netloc[len(_host_sans_port(netloc)):]
    return reste[1:] if reste.startswith(":") else "80"


def requete_locale_ok(headers, lecture_libre=False):
    """
    Vérifie les en-têtes d'une requête entrante.

    - Host doit être localhost/127.0.0.1 (bloque le DNS rebinding).
    - Origin, s'il est présent, doit être local et sur le même port que Host
      (bloque le CSRF depuis un site tiers ou un autre serveur de cette machine).
      lecture_libre=True dispense de la vérification d'Origin (ex. /api/ping,
      appelé en no-cors depuis une page file://).
    """
    if _host_sans_port(headers.get("Host", "")) not in HOTES_LOCAUX:
        return False
    if lecture_libre:
        return True
    # Une page d'un autre site (image, script...) n'envoie pas toujours d'Origin
    if (headers.get("Sec-Fetch-Site") == "cross-site"
            and headers.get("Sec-Fetch-Mode") != "navigate"):
        return False
    origin = headers.get("Origin")
    if not origin:
        return True
    return (origin != "null" and origine_locale(origin)
            and _port(urlparse(origin).netloc) == _port(headers.get("Host", "")))


def chemin_normalise(chemin_url):
    """
    Le chemin que SimpleHTTPRequestHandler.translate_path ouvrira vraiment, ou None.

    Même découpage et même décodage que lui : valider un autre chemin (urlparse retire
    par exemple les « ;paramètres ») laisserait servir un fichier jamais vérifié.
    """
    chemin = unquote(chemin_url.split("?", 1)[0].split("#", 1)[0])
    # « ; » et « : » (flux NTFS, lettre de lecteur) n'ont rien à faire dans nos adresses
    if any(c in chemin for c in ("\x00", "\\", ";", ":")):
        return None
    norm = posixpath.normpath(chemin)
    return norm if norm.startswith("/") else None


def chemin_statique_ok(chemin_url):
    """
    True si ce chemin URL peut être servi comme fichier statique.

    Le chemin est décodé et normalisé avant comparaison : « /ui/../system/x »
    ne passe pas.
    """
    norm = chemin_normalise(chemin_url)
    if norm is None:
        return False
    if norm in _STATIQUE_EXACT or _MODELE_FICHIERS.match(norm):
        return True
    if any(norm.startswith(p) for p in _STATIQUE_PREFIXES):
        segments = [s for s in norm.split("/") if s]
        if any(s.startswith(".") for s in segments):
            return False
        return os.path.splitext(norm)[1].lower() in _EXT_STATIQUES
    return False


def nom_modele_valide(nom):
    """True si nom est un nom de dossier simple (pas de séparateur, pas de « .. »)."""
    return (isinstance(nom, str) and bool(_NOM_MODELE.fullmatch(nom)) and not _NOM_RESERVE.fullmatch(nom)
            and ".." not in nom and nom != "." and not nom.endswith((" ", ".")))


def chemin_dans(base, *parties):
    """Joint base + parties et vérifie que le résultat reste dans base. None sinon."""
    base_abs = os.path.realpath(base)
    cible = os.path.realpath(os.path.join(base_abs, *parties))
    if cible == base_abs or cible.startswith(base_abs + os.sep):
        return cible
    return None
