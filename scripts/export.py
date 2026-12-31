"""./wish export <modele> [format ...] : GGUF et ONNX. Le travail est dans src/exporter.py."""

import os
import sys

if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from exporter import FORMATS, exporter


def main():
    if len(sys.argv) < 2:
        print("Usage: ./wish export <nom_du_modele> [format ...]")
        print("Formats : " + ", ".join(FORMATS))
        sys.exit(1)
    nom = sys.argv[1]
    echec = False
    for format_ in sys.argv[2:] or ("gguf-f32", "onnx-fp32"):
        try:
            r = exporter(nom, format_)
            print(f"  [OK] {os.path.join(r['dossier'], r['fichier'])} ({r['mo']} Mo)")
        except (ValueError, OSError, RuntimeError) as e:
            print(f"  [ERREUR] {format_} : {e}")
            echec = True
    sys.exit(1 if echec else 0)


if __name__ == "__main__":
    main()
