"""
Chargement sûr des checkpoints PyTorch (.pt) — WishAI.

torch.load(weights_only=False) exécute du code Python arbitraire contenu dans
le fichier (pickle). Un .pt téléchargé ou partagé peut donc prendre le contrôle
de ta machine. Toutes les lectures de checkpoints passent par
charger_checkpoint(), qui refuse ce mode par défaut.

Si un ancien checkpoint (créé avant que WishAI n'utilise que des types simples)
ne se charge pas, tu peux, en connaissance de cause et uniquement pour un fichier
que TU as créé, définir la variable d'environnement WISHAI_UNSAFE_LOAD avec le
chemin de CE fichier.
"""

import os

import torch


class ChargementRefuse(RuntimeError):
    """Le checkpoint contient des objets non autorisés en mode sûr."""


def _unsafe_autorise(chemin):
    """Un seul fichier à la fois : un « =1 » oublié n'ouvre pas tous les .pt."""
    voulu = os.environ.get("WISHAI_UNSAFE_LOAD", "").strip().strip('"')
    if not voulu:
        return False
    normaliser = lambda p: os.path.normcase(os.path.realpath(p))
    return normaliser(voulu) == normaliser(chemin)


def _resume(exc):
    """Première ligne utile de l'erreur PyTorch (le message complet fait 10 lignes)."""
    lignes = [l.strip() for l in str(exc).splitlines() if l.strip()]
    return (lignes[0] if lignes else type(exc).__name__)[:200]


def charger_checkpoint(chemin, map_location="cpu"):
    """
    Charge un checkpoint en mode sûr (weights_only=True).

    Lève ChargementRefuse (message clair) si le fichier contient autre chose que
    des tenseurs et des types simples, au lieu d'exécuter son contenu.
    """
    try:
        return torch.load(chemin, map_location=map_location, weights_only=True)
    except FileNotFoundError:
        raise
    except Exception as e:
        if _unsafe_autorise(chemin):
            print("  ⚠️  WISHAI_UNSAFE_LOAD : chargement NON sécurisé de "
                  f"{chemin} — n'utilise ça que pour un fichier que tu as créé.")
            return torch.load(chemin, map_location=map_location, weights_only=False)
        raise ChargementRefuse(
            f"Impossible de charger '{chemin}' en mode sûr ({type(e).__name__}: {_resume(e)}).\n"
            "  Le fichier contient des objets Python non autorisés : il est peut-être "
            "corrompu, ou créé par une ancienne version, ou malveillant.\n"
            "  Si c'est TON checkpoint (jamais un fichier reçu d'un tiers), relance avec "
            f"la variable d'environnement WISHAI_UNSAFE_LOAD={chemin}"
        ) from e
