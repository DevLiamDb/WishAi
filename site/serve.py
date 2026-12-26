"""Montre site/dist sur http://127.0.0.1:8790.

« python -m http.server » ne sait pas envoyer un morceau de fichier : on ne peut alors pas
avancer ni reculer dans le trailer. Ce petit serveur ajoute seulement cela.
"""
import functools
import io
import re
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class Serveur(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")   # recharger montre toujours la dernière construction
        super().end_headers()

    def send_head(self):
        del self.headers["If-Modified-Since"]   # jamais de « 304 » : le navigateur garderait sa vieille copie
        plage = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
        chemin = Path(self.translate_path(self.path))
        if not plage or not chemin.is_file():
            return super().send_head()
        taille = chemin.stat().st_size
        debut = int(plage[1])
        fin = min(int(plage[2]) if plage[2] else taille - 1, taille - 1)
        if debut > fin:
            self.send_error(416)
            return None
        with chemin.open("rb") as f:
            f.seek(debut)
            morceau = f.read(fin - debut + 1)
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(str(chemin)))
        self.send_header("Content-Range", f"bytes {debut}-{fin}/{taille}")
        self.send_header("Content-Length", str(len(morceau)))
        self.send_header("Accept-Ranges", "bytes")
        self.end_headers()
        return io.BytesIO(morceau)


if __name__ == "__main__":
    dossier = str(Path(__file__).resolve().parent / "dist")
    print("Site sur http://127.0.0.1:8790")
    ThreadingHTTPServer.request_queue_size = 64   # une page demande beaucoup de fichiers d'un coup
    ThreadingHTTPServer(("127.0.0.1", 8790), functools.partial(Serveur, directory=dossier)).serve_forever()
