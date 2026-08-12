"""
Chargement du tokenizer et pipeline de données (BPE + cache) — WishAI.
"""

import os
import gc
import json
import datetime

import torch

from tokenizer import (
    TokenizerBPE, TOKENIZER_FILE, choisir_source_donnees, lire_source_donnees
)


def charger_tokenizer():
    """Charge le tokenizer BPE entraîné. Quitte le programme s'il est introuvable."""
    print("\n" + "="*62)
    print("  🔤  TOKENIZER BPE")
    print("="*62)

    if not os.path.exists(TOKENIZER_FILE):
        print("❌ tokenizer.json introuvable !")
        print("   Lance d'abord : python tokenizer.py")
        raise SystemExit(1)

    tok          = TokenizerBPE()
    tok.charger(TOKENIZER_FILE)
    taille_vocab = tok.taille_vocab
    print(f"  ✅ Vocab BPE : {taille_vocab} tokens chargés")
    print("     (vs ~100 tokens en char-level — contexte 3× plus riche !)")
    return tok, taille_vocab


def choisir_donnees(quick_mode):
    """Détecte et propose les données via tokenizer.py. Quitte si rien n'est trouvé."""
    print("\n" + "="*62)
    print("  📚  DONNÉES D'ENTRAÎNEMENT")
    print("="*62)

    data_source = choisir_source_donnees(auto_select=quick_mode)
    if not data_source:
        print("\n❌ Aucun fichier de données trouvé dans data/")
        print("   Lance d'abord : python telecharger.py ou ajoute des fichiers .txt")
        raise SystemExit(1)

    data_lang = data_source["langue"] if data_source["type"] == "manifest" else "custom"
    print(f"  → Source sélectionnée : {data_source['chemin']}")
    return data_source, data_lang


def cache_valide(cache_file, root, data_source):
    """Cache valide ssi il existe ET est plus récent que tokenizer.json et les sources."""
    if not os.path.exists(cache_file):
        return False
    tok_file = os.path.join(root, "system", "tokenizer.json")
    if os.path.exists(tok_file) and os.path.getmtime(tok_file) > os.path.getmtime(cache_file):
        return False

    if data_source["type"] == "manifest":
        try:
            with open(data_source["chemin"], 'r', encoding='utf-8') as f:
                m = json.load(f)
            sources_dir = os.path.join(root, "data", m["langue"], "sources")
            for src in m.get("sources", []):
                fp = os.path.join(sources_dir, src["fichier"])
                if os.path.exists(fp) and os.path.getmtime(fp) > os.path.getmtime(cache_file):
                    return False
        except Exception:
            pass
    else:
        for fp in data_source["fichiers"]:
            if os.path.exists(fp) and os.path.getmtime(fp) > os.path.getmtime(cache_file):
                return False
    return True


def _encoder(tok, data_source):
    texte     = lire_source_donnees(data_source)
    ids_liste = tok.encoder_dataset(texte)
    del texte
    gc.collect()
    data = torch.tensor(ids_liste, dtype=torch.int32)
    del ids_liste
    gc.collect()
    return data


def recharger_donnees(tok, data_source, cache_file):
    """Re-tokenise depuis la source (appelé en hot-reload)."""
    print("\n  ♻️  Rechargement des données...")
    new_data = _encoder(tok, data_source)
    torch.save(new_data, cache_file)
    print(f"  ✅ {len(new_data):,} tokens — cache mis à jour")
    return new_data


def charger_ou_encoder(tok, data_source, cache_file, root, temp_dir):
    """Charge les tokens depuis le cache, ou encode + met en cache si besoin."""
    if cache_valide(cache_file, root, data_source):
        print("  ✅ Cache BPE trouvé — chargement instantané...")
        data = torch.load(cache_file, weights_only=True)
        print(f"     {len(data):,} tokens chargés")
        return data

    if os.path.exists(cache_file):
        print("  ↻ Données mises à jour — réencodage...")
        try: os.remove(cache_file)
        except Exception: pass
    print("  ⏳ Encodage BPE en cours...")
    print("     (première fois uniquement — résultat mis en cache)")

    hist_file = os.path.join(temp_dir, "historique_entrainements.log")
    try:
        data = _encoder(tok, data_source)
        torch.save(data, cache_file)
        print(f"  ✅ {len(data):,} tokens encodés et mis en cache → {cache_file}")

        with open(hist_file, "a", encoding="utf-8") as f:
            f.write(f"[{datetime.datetime.now().strftime('%d/%m/%Y %H:%M:%S')}] ENCODAGE BPE RÉUSSI\n")
            f.write(f"  Fichier/Dossier : {data_source}\n")
            f.write(f"  Résultat        : {len(data):,} tokens générés\n\n")

    except Exception as e:
        with open(hist_file, "a", encoding="utf-8") as f:
            f.write(f"[{datetime.datetime.now().strftime('%d/%m/%Y %H:%M:%S')}] ERREUR ENCODAGE BPE\n")
            f.write(f"  Fichier/Dossier : {data_source}\n")
            f.write(f"  Détail erreur   : {e}\n\n")
        raise e

    # libère le cache interne du tokenizer — inutile pendant l'entraînement
    tok._cache.clear()
    gc.collect()
    return data


def get_batch(train_data, val_data, block_size, batch_size, device, split):
    """
    Extrait un mini-batch aléatoire du dataset.

    x : séquences d'entrée    [token_0, token_1, ..., token_T-1]
    y : séquences cibles      [token_1, token_2, ..., token_T  ]

    y est décalé d'un pas par rapport à x : l'IA doit prédire
    le token suivant à partir des tokens précédents.
    """
    d  = train_data if split == 'train' else val_data
    ix = torch.randint(len(d) - block_size, (batch_size,))
    x  = torch.stack([d[i:i+block_size]     for i in ix]).long()
    y  = torch.stack([d[i+1:i+block_size+1] for i in ix]).long()
    return x.to(device), y.to(device)
