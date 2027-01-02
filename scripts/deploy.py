"""wishai install utilisateur@machine : installe WishAI sur un Raspberry Pi, un Linux ou un Mac par SSH,
avec les fichiers de ce PC. Un seul script pour tous : installer/install.sh reconnaît la machine."""

import hashlib
import io
import os
import shlex
import shutil
import subprocess
import sys
import tarfile

# Mêmes fichiers que l'installeur (installer/build_installer.py, qui n'est pas livré) : jamais model/, data/ ni system/
FICHIERS = ("LICENSE", "NOTICE", "THIRD-PARTY-LICENSES.txt", "requirements.txt", "go.py", "wish", "wishai",
            "installer/install.sh", "installer/versions.txt")
DOSSIERS = ("src", "ui", "scripts", "examples")
EXECUTABLES = ("wish", "wishai", "installer/install.sh")
FINS_DE_LIGNE_UNIX = EXECUTABLES + ("scripts/wishai-chat.service",)
FICHIERS_MODELE = ("tokenizer.json", "log_active.json")

# Exécuté sur la machine distante ; l'archive arrive sur l'entrée standard
SCRIPT_DISTANT = r'''
set -e
case "$(uname -s)-$(uname -m)" in
    Linux-x86_64|Linux-aarch64|Darwin-arm64) ;;
    *) echo "Unsupported machine: $(uname -s) $(uname -m)" >&2; exit 5 ;;
esac
[ "$(getconf LONG_BIT)" = 64 ] || { echo "A 64-bit system is required." >&2; exit 5; }
dest="$HOME/WishAI"
lien="$HOME/.local/bin/wishai"
if [ -L "$lien" ] && [ -f "$(dirname "$(readlink "$lien")")/installer/install.sh" ]; then
    dest="$(dirname "$(readlink "$lien")")"
fi
[ ! -e "$dest/.git" ] || { echo "$dest is a git clone: update it with git." >&2; exit 5; }
if [ -x "$dest/.venv/bin/python" ]; then
    code=0
    (cd "$dest" && .venv/bin/python -B -c \
        "import sys; sys.path.insert(0, 'src'); from core.locks import entrainement_en_cours as e; sys.exit(3 if e() else 0)") || code=$?
    # 3 : verrou pris. Une installation abîmée donne un autre code et doit pouvoir être réparée
    [ "$code" != 3 ] || { echo "A training is running: wait or stop it first." >&2; exit 5; }
fi
# Un modèle du même nom déjà là avec d'autres poids n'est jamais remplacé
while IFS='|' read -r nom poids somme; do
    [ -n "$nom" ] && [ -d "$dest/model/$nom" ] || continue
    f="$dest/model/$nom/$poids"
    ici="$( (sha256sum "$f" || shasum -a 256 "$f") 2>/dev/null | cut -d' ' -f1)"
    [ "$ici" = "$somme" ] || { echo "A different model \"$nom\" already exists on the machine: rename yours." >&2; exit 5; }
done <<FIN
$MODELES
FIN
mkdir -p "$dest"
sources="$dest/src/custom_sources.json"
[ ! -f "$sources" ] || [ -f "$sources.garde" ] || cp "$sources" "$sources.garde"
tar -xzf - -C "$dest"
[ ! -f "$sources.garde" ] || mv "$sources.garde" "$sources"
bash "$dest/installer/install.sh" --cli-only
systemctl --user try-restart wishai-chat >/dev/null 2>&1 || true
if [ -n "$CLE_SUIVI" ]; then
    # Cette clé ne peut appeler que « wishai agent » : ni terminal, ni autre commande, ni tunnel
    autorisees="$HOME/.ssh/authorized_keys"
    mkdir -p "$HOME/.ssh" && chmod 700 "$HOME/.ssh" && touch "$autorisees" && chmod 600 "$autorisees"
    # Une ancienne ligne de la même clé est remplacée, les autres clés ne sont pas touchées
    code=0
    grep -vF "$(echo "$CLE_SUIVI" | cut -d' ' -f2)" "$autorisees" > "$autorisees.nouveau" || code=$?
    [ "$code" -le 1 ] || { echo "Cannot rewrite $autorisees: nothing changed." >&2; exit 5; }
    [ -z "$(tail -c1 "$autorisees.nouveau")" ] || echo >> "$autorisees.nouveau"
    printf 'restrict,command="$HOME/.local/bin/wishai agent" %s\n' "$CLE_SUIVI" >> "$autorisees.nouveau"
    chmod 600 "$autorisees.nouveau"
    if [ -L "$autorisees" ]; then
        cat "$autorisees.nouveau" > "$autorisees" && rm -f "$autorisees.nouveau"
    else
        mv "$autorisees.nouveau" "$autorisees"          # d'un coup : les autres clés ne sont jamais perdues
    fi
fi
echo "Folder: $dest"
'''


def fichiers(racine):
    """Les fichiers à envoyer, chemins relatifs avec des « / »."""
    if os.path.isdir(os.path.join(racine, ".git")):            # dépôt : Git écarte jetons et caches
        noms = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=racine,
                              capture_output=True, check=True).stdout.decode("utf-8").split("\0")
    else:
        noms = list(FICHIERS)
        for dossier in DOSSIERS:
            for parent, sous, presents in os.walk(os.path.join(racine, dossier)):
                sous[:] = [d for d in sous if d != "__pycache__"]
                noms += [os.path.relpath(os.path.join(parent, n), racine).replace(os.sep, "/") for n in presents]
    return sorted(n for n in set(noms)
                  if (n in FICHIERS or n.split("/")[0] in DOSSIERS)
                  and not n.endswith((".bat", ".pyc"))
                  and os.path.isfile(os.path.join(racine, n)))


def fichiers_modele(dossier_modeles, nom):
    """Ce qu'il faut pour discuter avec un modèle (pas l'état de l'optimiseur)."""
    dossier = os.path.join(dossier_modeles, nom)
    if os.path.basename(nom) != nom or not os.path.isdir(dossier):
        raise ValueError(f"Modèle introuvable : {nom}. Voir : wishai list")
    poids = next((p for p in ("modele.safetensors", "modele.pt") if os.path.isfile(os.path.join(dossier, p))), None)
    if not poids:
        raise ValueError(f"Modèle introuvable : {nom}. Voir : wishai list")
    return [(os.path.join(dossier, f), f"model/{nom}/{f}") for f in (poids, *FICHIERS_MODELE)
            if os.path.isfile(os.path.join(dossier, f))]


def archive(racine, modeles=()):
    """Le tar.gz en mémoire : droits d'exécution et fins de ligne Unix, même depuis Windows."""
    sortie = io.BytesIO()
    entrees = [(os.path.join(racine, n), n) for n in fichiers(racine)] + list(modeles)
    with tarfile.open(fileobj=sortie, mode="w:gz", compresslevel=6) as tf:
        for chemin, nom in entrees:
            info = tf.gettarinfo(chemin, arcname=nom)
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            info.mode = 0o755 if nom in EXECUTABLES else 0o644
            with open(chemin, "rb") as f:
                if nom in FINS_DE_LIGNE_UNIX:
                    brut = f.read().replace(b"\r\n", b"\n")
                    info.size = len(brut)
                    tf.addfile(info, io.BytesIO(brut))
                else:
                    tf.addfile(info, f)
    return sortie.getvalue()


def cle_de_suivi(dossier=None):
    """La clé de ce PC qui sert à lire l'état des autres machines ; créée à la première demande."""
    chemin = os.path.join(dossier or os.path.join(os.path.expanduser("~"), ".ssh"), "wishai_suivi")
    if not os.path.isfile(chemin):
        os.makedirs(os.path.dirname(chemin), exist_ok=True)
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "wishai-suivi", "-f", chemin], check=True)
    return chemin


def installer(racine, cible, cle=None, modeles=(), dossier_modeles=None, en_json=False, suivi=None):
    """Code de sortie de l'installation distante. Le mot de passe est demandé par ssh lui-même."""
    if cible.startswith("-"):
        raise ValueError("Destination attendue : utilisateur@machine")
    ssh = shutil.which("ssh")
    if not ssh:
        raise ValueError("La commande ssh est introuvable : installe le client OpenSSH.")
    envoi = [paire for nom in modeles for paire in fichiers_modele(dossier_modeles, nom)]
    donnees = archive(racine, envoi)
    commande = [ssh, "-o", "ConnectTimeout=15"] + (["-i", cle] if cle else [])
    publique = ""
    if suivi:
        with open(suivi + ".pub", encoding="ascii") as f:
            publique = f.read().strip()
    poids = []
    for nom in modeles:
        chemin = next(c for c, _ in fichiers_modele(dossier_modeles, nom))       # le premier : les poids
        somme = hashlib.sha256()
        with open(chemin, "rb") as f:
            while bloc := f.read(1 << 20):
                somme.update(bloc)
        poids.append(f"{nom}|{os.path.basename(chemin)}|{somme.hexdigest()}")
    entete = f"CLE_SUIVI={shlex.quote(publique)}\nMODELES={shlex.quote(chr(10).join(poids))}\n"
    script = entete + SCRIPT_DISTANT.replace("\r\n", "\n")
    commande += [cible, "bash -c " + shlex.quote(script)]
    print(f"Envoi de {len(donnees) / 1e6:.1f} Mo vers {cible}…", file=sys.stderr, flush=True)
    return subprocess.run(commande, input=donnees, stdout=sys.__stderr__ if en_json else None).returncode


# Ne touche qu'à la connexion Wi-Fi active : ni coupure, ni mot de passe Wi-Fi lu ou envoyé
SCRIPT_WIFI = """command -v nmcli >/dev/null || exit 3
reseau=$(nmcli -t -f UUID,TYPE connection show --active | sed -n "s/:802-11-wireless$//p" | head -n 1)
[ -n "$reseau" ] || exit 4
nmcli connection modify "$reseau" connection.autoconnect yes connection.autoconnect-retries 0 802-11-wireless.powersave 2
"""

ERREURS_WIFI = {3: "Cette machine n'utilise pas NetworkManager : rien n'est changé.",
                4: "Cette machine n'est pas connectée en Wi-Fi : rien n'est changé.",
                255: "Appareil éteint ou hors ligne."}


def wifi(cible):
    """Règle la machine pour qu'elle revienne seule sur le Wi-Fi. Le mot de passe administrateur est demandé par elle."""
    from core import distant

    if not distant.cible_valide(cible):
        raise ValueError("Destination attendue : utilisateur@machine")
    ssh = shutil.which("ssh")
    if not ssh:
        raise ValueError("La commande ssh est introuvable : installe le client OpenSSH.")
    # -t : sudo peut demander le mot de passe dans cette fenêtre
    code = subprocess.run([ssh, "-t", "-o", "ConnectTimeout=15", cible, "sudo sh -c " + shlex.quote(SCRIPT_WIFI)],
                          stdout=sys.__stderr__).returncode
    if code:
        raise ValueError(ERREURS_WIFI.get(code, "Le réglage du Wi-Fi a échoué : rien n'est sûr d'être changé."))
