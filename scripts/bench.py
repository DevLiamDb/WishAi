"""Mini benchmark : un modèle d'environ 10 M de paramètres, vitesse et mots traités.

    python scripts/bench.py            # résultat lisible
    python scripts/bench.py --json     # pour un script ou une IA

Rien n'est écrit dans model/ : le modèle est jeté à la fin.
"""

import argparse
import contextlib
import json
import os
import sys
import time

import torch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from core import data_pipeline
from model import ConfigModele, WishAI_BPE

FORME = dict(n_embd=320, n_head=5, n_layer=6, block_size=256, dropout=0.15)
BATCH, ACCUMULATION = 4, 2


def echantillon():
    """(tokenizer, taille du vocabulaire, tokens, mots par token) tirés de tes données."""
    with contextlib.redirect_stdout(sys.stderr):
        tok, vocab = data_pipeline.charger_tokenizer()
    for chemin in ("data/data.txt", "data/en/data.txt", "data/fr/data.txt"):
        chemin = os.path.join(ROOT, chemin)
        if os.path.isfile(chemin) and os.path.getsize(chemin) > 100_000:
            with open(chemin, encoding="utf-8", errors="replace") as f:
                texte = f.read(1_000_000)
            with contextlib.redirect_stdout(sys.stderr):
                ids = tok.encoder_dataset(texte)
            return tok, vocab, torch.tensor(ids, dtype=torch.long), len(texte.split()) / len(ids)
    raise ValueError("Pas de données dans data/ : lance d'abord un premier modèle.")


def mesurer(pas=100, generation=200):
    torch.manual_seed(0)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    _, vocab, data, mots_par_token = echantillon()
    modele = WishAI_BPE(ConfigModele(vocab_size=vocab, **FORME)).to(device)
    optimiseur = torch.optim.AdamW(modele.parameters(), lr=3e-4)
    amp, scaler = contextlib.nullcontext(), torch.amp.GradScaler("cuda", enabled=False)
    if device == "cuda":
        dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
        amp = torch.amp.autocast(device_type="cuda", dtype=dtype)
        scaler = torch.amp.GradScaler("cuda", enabled=dtype == torch.float16)

    def etape():
        optimiseur.zero_grad(set_to_none=True)
        for _ in range(ACCUMULATION):
            x, y = data_pipeline.get_batch(data, data, FORME["block_size"], BATCH, device, "train")
            with amp:
                perte = modele(x, y)[1] / ACCUMULATION
            scaler.scale(perte).backward()
        scaler.unscale_(optimiseur)
        torch.nn.utils.clip_grad_norm_(modele.parameters(), 1.0)
        scaler.step(optimiseur)
        scaler.update()

    def attendre():
        if device == "cuda":
            torch.cuda.synchronize()

    for _ in range(5):                      # chauffe, non mesurée
        etape()
    attendre()
    if device == "cuda":
        torch.cuda.reset_peak_memory_stats()
    debut = time.perf_counter()
    for _ in range(pas):
        etape()
    attendre()
    duree = time.perf_counter() - debut
    vram = torch.cuda.max_memory_allocated() / 1e6 if device == "cuda" else None

    modele.eval()
    invite = data[:32].unsqueeze(0).to(device)
    with torch.no_grad(), amp:
        modele.generer(invite, 5)
        attendre()
        t0 = time.perf_counter()
        modele.generer(invite, generation)
        attendre()
        duree_gen = time.perf_counter() - t0

    tokens_s = pas * BATCH * ACCUMULATION * FORME["block_size"] / duree
    return {
        "appareil": torch.cuda.get_device_name(0) if device == "cuda" else "CPU",
        "parametres": sum(p.numel() for p in modele.parameters()),
        "etapes_par_s": round(pas / duree, 2),
        "tokens_appris_par_s": round(tokens_s),
        "mots_appris_par_s": round(tokens_s * mots_par_token),
        "mots_appris_en_30_min": round(tokens_s * mots_par_token * 1800),
        "tokens_generes_par_s": round(generation / duree_gen, 1),
        "vram_max_mo": None if vram is None else round(vram),
    }


def afficher(r):
    print(f"\n  {r['appareil']} · {r['parametres'] / 1e6:.1f} M paramètres")
    print(f"  Entraînement  : {r['etapes_par_s']} étapes/s, {r['mots_appris_par_s']:,} mots/s".replace(",", " "))
    print(f"  En 30 minutes : environ {r['mots_appris_en_30_min'] / 1e6:.0f} millions de mots lus")
    print(f"  Génération    : {r['tokens_generes_par_s']} tokens/s")
    if r["vram_max_mo"]:
        print(f"  Mémoire GPU   : {r['vram_max_mo']} Mo au maximum")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Mini benchmark WishAI (~10 M de paramètres)")
    ap.add_argument("--pas", type=int, default=100, help="étapes mesurées")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    resultat = mesurer(max(1, args.pas))
    if args.json:
        print(json.dumps(resultat, ensure_ascii=False))
    else:
        afficher(resultat)
