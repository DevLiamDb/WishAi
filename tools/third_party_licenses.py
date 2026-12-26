"""Écrit THIRD-PARTY-LICENSES.txt : les licences du code tiers que contient l'installateur.

    python tools/third_party_licenses.py               écrit le fichier
    python tools/third_party_licenses.py --verifier    échoue s'il n'est plus à jour

À relancer après chaque changement de app/Cargo.lock ou de la version de uv. Cargo est nécessaire.
"""

import argparse
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SORTIE = os.path.join(ROOT, "THIRD-PARTY-LICENSES.txt")
CIBLE = "x86_64-pc-windows-msvc"
NOM_LICENCE = re.compile(r"(un)?licen[cs]e|copying|copyright|notice", re.I)

MIT = """MIT License

Copyright (c) {}

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE."""

# Licence du paquet NuGet Microsoft.Web.WebView2, d'où vient WebView2LoaderStatic.lib
WEBVIEW2 = """Copyright (C) Microsoft Corporation. All rights reserved.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are
met:

   * Redistributions of source code must retain the above copyright
notice, this list of conditions and the following disclaimer.
   * Redistributions in binary form must reproduce the above
copyright notice, this list of conditions and the following disclaimer
in the documentation and/or other materials provided with the
distribution.
   * The name of Microsoft Corporation, or the names of its contributors
may not be used to endorse or promote products derived from this
software without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS
"AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT
LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR
A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT
OWNER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL,
SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT
LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE,
DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY
THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT
(INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE."""

# Paquets publiés sans fichier de licence : (auteurs, texte, ou paquet qui contient le même texte)
SANS_FICHIER = {
    "alloc-stdlib": ("Dropbox, Inc.", None, "alloc-no-stdlib"),
    "selectors": ("The Servo Project Developers", None, "cssparser"),
    "webview2-com": ("Bill Avery", MIT.format("2021 Bill Avery"), None),
    "webview2-com-macros": ("Bill Avery", MIT.format("2021 Bill Avery"), None),
    "webview2-com-sys": ("Bill Avery", MIT.format("2021 Bill Avery"), None),
}

ENTETE = """THIRD-PARTY LICENSES

WishAI-Setup contains the software listed below: the Rust packages used to build
wishai.exe, and uv. Each keeps its own license, and its authors do not endorse WishAI.
The numbers in brackets refer to the license texts at the end of this file.
Packages under MPL-2.0 are used unmodified. Their source code is at the "Source" address.

Written by tools/third_party_licenses.py. Do not edit by hand.
"""


def lire(chemin):
    with open(chemin, encoding="utf-8-sig") as f:
        return f.read()


def paquets():
    """Les paquets Rust dont dépend wishai.exe sous Windows, sans les outils de build.rs.

    Les macros restent : le code qu'elles génèrent finit dans l'exécutable.
    """
    sortie = subprocess.run(["cargo", "metadata", "--locked", "--format-version", "1", "--filter-platform", CIBLE],
                            cwd=os.path.join(ROOT, "app"), stdout=subprocess.PIPE, check=True).stdout
    meta = json.loads(sortie.decode("utf-8"))
    noeuds = {n["id"]: n for n in meta["resolve"]["nodes"]}
    racine = meta["resolve"]["root"]
    vus, a_voir = set(), [racine]
    while a_voir:
        i = a_voir.pop()
        if i not in vus:
            vus.add(i)
            a_voir += [d["pkg"] for d in noeuds[i]["deps"] if any(k["kind"] is None for k in d["dep_kinds"])]
    return sorted((p for p in meta["packages"] if p["id"] in vus and p["id"] != racine),
                  key=lambda p: (p["name"], p["version"]))


def textes_du_paquet(paquet):
    dossier = os.path.dirname(paquet["manifest_path"])
    trouves = []
    for d, _, noms in os.walk(dossier):
        for nom in noms:
            if NOM_LICENCE.match(nom) and not nom.endswith((".rs", ".toml")):
                chemin = os.path.join(d, nom)
                trouves.append((os.path.relpath(chemin, dossier).replace("\\", "/"), lire(chemin)))
    # Certains LICENSE ne contiennent que « MIT OR Apache-2.0 », sans aucun texte
    return [t for _, t in sorted(trouves) if len(t.strip()) > 100]


def version_uv():
    return re.search(r"UV_VERSION: (\S+)", lire(os.path.join(ROOT, ".github", "workflows", "release.yml")))[1]


def rediger():
    rust = paquets()
    fichiers = {(p["name"], p["version"]): textes_du_paquet(p) for p in rust}
    numeros, fiches = {}, []

    def ajouter(nom, licence, source, textes, auteurs=None):
        refs = []
        for texte in textes:
            texte = "\n".join(l.rstrip() for l in texte.splitlines()).strip("\n")
            n = numeros.setdefault(texte, len(numeros) + 1)
            if n not in refs:
                refs.append(n)
        fiches.append("\n".join([nom, f"  License: {licence}"] + [f"  Authors: {auteurs}"] * bool(auteurs)
                                + [f"  Source: {source}", "  Texts: " + " ".join(f"[{n}]" for n in refs)]))

    ajouter(f"uv {version_uv()}", "MIT OR Apache-2.0", "https://github.com/astral-sh/uv",
            [MIT.format("2025 Astral Software Inc."), lire(os.path.join(ROOT, "LICENSE"))])
    ajouter("Microsoft Edge WebView2 Loader", "BSD-3-Clause",
            "https://www.nuget.org/packages/Microsoft.Web.WebView2", [WEBVIEW2])
    ajouter("Rust standard library", "MIT OR Apache-2.0", "https://github.com/rust-lang/rust",
            [MIT.format("The Rust Project Contributors")])
    for p in rust:
        nom, auteurs = p["name"], None
        textes = fichiers[nom, p["version"]]
        if not textes and nom in SANS_FICHIER:
            auteurs, texte, voisin = SANS_FICHIER[nom]
            textes = [texte] if texte else next((t for (n, _), t in fichiers.items() if n == voisin), None)
        # Moins de 500 caractères : un renvoi vers une licence, pas une licence
        if not textes or not p["license"] or max(map(len, textes)) < 500:
            raise SystemExit(f"{nom} {p['version']} n'a pas de licence lisible : complète SANS_FICHIER.")
        source = p["repository"] or f"https://crates.io/crates/{nom}"
        if "MPL" in p["license"]:
            source += f" (this version: https://crates.io/crates/{nom}/{p['version']})"
        ajouter(f"{nom} {p['version']}", p["license"], source, textes, auteurs)

    blocs = [ENTETE.rstrip()] + fiches
    blocs += [f"{'=' * 80}\n[{n}]\n{'=' * 80}\n\n{texte}" for texte, n in numeros.items()]
    return "\n\n".join(blocs) + "\n", len(rust)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--verifier", action="store_true")
    a = p.parse_args()
    texte, nombre = rediger()
    nom = os.path.basename(SORTIE)
    if a.verifier:
        if not os.path.isfile(SORTIE) or lire(SORTIE) != texte:
            raise SystemExit(f"{nom} n'est plus à jour : lance python tools/third_party_licenses.py")
        print(f"{nom} est à jour ({nombre} paquets Rust).")
    else:
        with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
            f.write(texte)
        print(f"{nom} : {nombre} paquets Rust, {os.path.getsize(SORTIE) / 1000:.0f} Ko.")


if __name__ == "__main__":
    sys.exit(main())
