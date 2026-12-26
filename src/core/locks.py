"""
Verrous entre processus, rendus par le système si le programme meurt.

Un seul entraînement à la fois (application, wishai, wish) : ils partagent
system/control.json, model/active.json et system/tokenizer.json.
"""

import contextlib
import os
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ENTRAINEMENT = os.path.join(ROOT, "system", "training.lock")
_HERITE = "WISHAI_TRAINING_LOCK"     # posé par quick.py : ses sous-programmes font partie de lui
_garde = []


def _prendre(chemin):
    """Le fichier verrouillé (à garder ouvert), ou None s'il est pris."""
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    fichier = open(chemin, "a+b")
    try:
        fichier.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(fichier.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fichier.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        fichier.close()
        return None
    return fichier


def entrainement_en_cours(chemin=ENTRAINEMENT):
    fichier = _prendre(chemin)
    if fichier:
        fichier.close()
    return fichier is None


def reserver_entrainement(chemin=ENTRAINEMENT):
    """Réserve l'entraînement jusqu'à la fin de ce processus. Sort si un autre tourne."""
    # La marque héritée ne vaut que tant que le parent tient encore le verrou
    if os.environ.get(_HERITE) and entrainement_en_cours(chemin):
        return
    fichier = _prendre(chemin)
    if not fichier:
        raise SystemExit("Un entraînement est déjà en cours. Attends la fin ou arrête-le.")
    _garde.append(fichier)
    os.environ[_HERITE] = "1"


@contextlib.contextmanager
def exclusif(chemin):
    """Attend son tour pour écrire un fichier partagé."""
    while not (fichier := _prendre(chemin)):
        time.sleep(0.2)
    try:
        yield
    finally:
        fichier.close()
