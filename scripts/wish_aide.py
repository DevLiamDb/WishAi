"""Aide et lanceur des raccourcis wish, en français ou en anglais."""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
import console

COMMANDES = {
    "go": ("go.py", []),
    "chat": (os.path.join("scripts", "chat.py"), []),
    "quick": (os.path.join("scripts", "quick.py"), []),
    "config": (os.path.join("scripts", "config.py"), []),
    "serve": (os.path.join("scripts", "serve.py"), []),
    "visual": (os.path.join("scripts", "serve.py"), ["visual"]),
    "token": (os.path.join("scripts", "reset_token.py"), []),
    "repair": (os.path.join("src", "bot_logger.py"), []),
    "logs": (os.path.join("scripts", "logs.py"), []),
    "export": (os.path.join("scripts", "export.py"), []),
    "sft": (os.path.join("src", "sft_train.py"), []),
}


def afficher_aide():
    print()
    print("  WishAI — Raccourcis")
    print("  -------------------")
    print("  ./wish go        Lance le menu principal")
    print("  ./wish chat      Interface de chat")
    print("  ./wish quick     Entrainement rapide (zero config)")
    print("  ./wish config    Gestion des modeles et donnees")
    print("  ./wish export    Exporter un modele (GGUF / ONNX)")
    print("  ./wish serve     Serveur local (dashboard / library)")
    print("  ./wish visual    Carte des mots d'une IA")
    print("  ./wish token     Reinitialise et reentrainer le tokenizer BPE")
    print("  ./wish repair    Verifie et repare les dependances cassees")
    print("  ./wish logs      Affiche les derniers logs du bot")
    print("  ./wish sft       Fine-tuning d'un modele deja entraine (instructions)")
    print()


def main(argv=None):
    console.brancher()
    args = sys.argv[1:] if argv is None else list(argv)
    if args[:1] != ["--run"]:
        afficher_aide()
        return 0
    rest = args[1:]
    if not rest:
        afficher_aide()
        return 0
    cmd, suite = rest[0], rest[1:]
    cible = COMMANDES.get(cmd)
    if not cible:
        print(f"  Commande inconnue : {cmd}")
        afficher_aide()
        return 1
    script, prefixe = cible
    try:
        return subprocess.run([sys.executable, os.path.join(ROOT, script), *prefixe, *suite], cwd=ROOT).returncode
    except KeyboardInterrupt:
        return 1


if __name__ == "__main__":
    sys.exit(main())
