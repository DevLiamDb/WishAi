"""Température du processeur sur les cartes ARM (Raspberry Pi), sans PyTorch."""

import platform
import sys

ZONE = "/sys/class/thermal/thermal_zone0/temp"


def lire_temp_cpu(zone=ZONE):
    """Température en °C, ou 0 si illisible. Limité à Linux ARM : ailleurs, cette zone n'est pas forcément le processeur."""
    if not sys.platform.startswith("linux") or platform.machine().lower() not in ("aarch64", "arm64", "armv7l"):
        return 0
    try:
        with open(zone, encoding="ascii") as f:
            valeur = int(f.read().strip())
    except (OSError, ValueError):
        return 0
    degres = round(valeur / 1000)
    return degres if 0 < degres < 150 else 0


def carte():
    """« cuda », « rocm », « mps » ou « cpu », sans charger PyTorch."""
    import os
    import shutil

    if shutil.which("nvidia-smi"):
        return "cuda"
    if sys.platform == "darwin" and platform.machine() == "arm64":
        return "mps"
    return "rocm" if os.path.exists("/dev/kfd") else "cpu"


def fiche(racine):
    """Ce qu'est cette machine, sans charger PyTorch."""
    import os
    import shutil
    import subprocess

    def sortie(*commande):
        try:
            return subprocess.run(commande, capture_output=True, text=True, timeout=5).stdout.strip()
        except (OSError, subprocess.TimeoutExpired):
            return ""

    def fichier(chemin):
        try:
            with open(chemin, encoding="utf-8", errors="replace") as f:
                return f.read().strip("\x00\n ")
        except OSError:
            return ""

    disque = shutil.disk_usage(racine)
    d = {"systeme": f"{platform.system()} {platform.machine()}", "coeurs": os.cpu_count(),
         "disque_libre_go": round(disque.free / 1e9, 1), "disque_go": round(disque.total / 1e9, 1),
         "python": platform.python_version(), "carte": carte()}
    try:
        import psutil

        d["ram_go"] = round(psutil.virtual_memory().total / 1024 ** 3, 1)
    except ImportError:
        pass
    if sys.platform == "darwin":
        d["modele"] = sortie("sysctl", "-n", "hw.model")
        d["processeur"] = sortie("sysctl", "-n", "machdep.cpu.brand_string")
        d["systeme"] = f"macOS {platform.mac_ver()[0]} {platform.machine()}"
    else:
        d["modele"] = fichier("/proc/device-tree/model")
        for ligne in sortie("lscpu").splitlines():
            if ligne.startswith("Model name:"):
                d["processeur"] = ligne.split(":", 1)[1].strip()
        for ligne in fichier("/etc/os-release").splitlines():
            if ligne.startswith("PRETTY_NAME="):
                d["systeme"] = f"{ligne.split('=', 1)[1].strip(chr(34))} {platform.machine()}"
        # Raspberry Pi : bits 0 et 16 = alimentation trop faible, 2, 3, 18 et 19 = bridé par la chaleur
        etat = sortie("vcgencmd", "get_throttled")
        if etat.startswith("throttled=0x"):
            bits = int(etat.split("=")[1], 16)
            d["sous_tension"] = bool(bits & 0x10001)
            d["chauffe"] = bool(bits & 0xC000C)
    return {k: v for k, v in d.items() if v not in ("", None)}
