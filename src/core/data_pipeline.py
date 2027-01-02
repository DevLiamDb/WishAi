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


def charger_tokenizer(fichier=TOKENIZER_FILE):
    """Charge le tokenizer BPE entraîné. Quitte le programme s'il est introuvable."""
    print("\n" + "="*62)
    print("  🔤  TOKENIZER BPE")
    print("="*62)

    if not os.path.exists(fichier):
        print("❌ tokenizer.json introuvable !")
        print("   Lance d'abord : python tokenizer.py")
        raise SystemExit(1)

    tok          = TokenizerBPE()
    tok.charger(fichier)
    taille_vocab = tok.taille_vocab
    print(f"  ✅ Vocab BPE : {taille_vocab} tokens chargés")
    print("     (vs ~100 tokens en char-level — contexte 3× plus riche !)")
    return tok, taille_vocab


def meme_tokenizer(tok, fichier):
    """Vrai si ce fichier de tokenizer donne les mêmes numéros que `tok`."""
    try:
        autre = TokenizerBPE()
        autre.charger(fichier)
        return autre.token_vers_id == tok.token_vers_id and autre.merges == tok.merges
    except Exception:
        return False


def choisir_donnees(quick_mode):
    """Détecte et propose les données via tokenizer.py. Quitte si rien n'est trouvé."""
    print("\n" + "="*62)
    print("  📚  DONNÉES D'ENTRAÎNEMENT")
    print("="*62)

    data_source = choisir_source_donnees(auto_select=quick_mode)
    if not data_source:
        print("\n❌ Aucun fichier de données trouvé dans data/")
        print("   Lance d'abord : python downloader.py ou ajoute des fichiers .txt")
        raise SystemExit(1)

    data_lang = data_source["langue"] if data_source["type"] == "manifest" else "custom"
    print(f"  → Source sélectionnée : {data_source['chemin']}")
    return data_source, data_lang


def noms_appris(data_source):
    """Noms des fichiers de textes appris, pour la fiche de l'IA."""
    if data_source["type"] != "manifest":
        return [os.path.basename(f) for f in data_source.get("fichiers") or []]
    try:
        with open(data_source["chemin"], "r", encoding="utf-8") as f:
            return [s["fichier"] for s in json.load(f).get("sources", [])]
    except Exception:
        return []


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
            return False
    else:
        for fp in data_source["fichiers"]:
            if os.path.exists(fp) and os.path.getmtime(fp) > os.path.getmtime(cache_file):
                return False
    return True


_TAILLE_MORCEAU = 20_000_000   # caracteres encodes d'un coup (borne la RAM)


def _morceaux(texte, taille=_TAILLE_MORCEAU):
    """Découpe le texte en morceaux d'environ `taille` caractères, toujours à une
    frontière d'espace/retour à la ligne (jamais au milieu d'un mot : l'encodage
    par morceaux donne exactement les mêmes tokens que l'encodage d'un bloc)."""
    n, debut = len(texte), 0
    while debut < n:
        fin = min(debut + taille, n)
        if fin < n:
            # recule/avance jusqu'a un espace pour ne pas couper un mot
            coupe = texte.find(" ", fin)
            coupe_nl = texte.find("\n", fin)
            candidats = [c for c in (coupe, coupe_nl) if c != -1]
            fin = min(candidats) if candidats else min(n, debut + taille)
        yield texte[debut:fin]
        debut = fin


def caracteres_inconnus(tok, texte, max_affiches=15, echantillon=50_000_000):
    """
    Caractères du texte que le tokenizer ne connaît pas (ils sont encodés par l'id 0
    et bruitent l'entraînement), mesurés sur les `echantillon` premiers caractères.

    Retourne ([(caractere, occurrences), ...] trié, total inconnu, taille mesurée).
    """
    texte = texte[:echantillon]
    connus = {t for t in tok.token_vers_id if len(t) == 1}
    inconnus = [c for c in set(texte) if c not in connus and not c.isspace()]
    comptes = sorted(((c, texte.count(c)) for c in inconnus), key=lambda x: -x[1])
    return comptes[:max_affiches], sum(n for _, n in comptes), len(texte)


def _encoder(tok, data_source):
    texte = lire_source_donnees(data_source)

    inconnus, total_inconnu, mesure = caracteres_inconnus(tok, texte)
    if inconnus:
        pct = 100 * total_inconnu / max(mesure, 1)
        exemples = " ".join(repr(c) for c, _ in inconnus[:8])
        print(f"  ⚠️  {total_inconnu:,} caractères inconnus du tokenizer ({pct:.2f}% du texte) : {exemples}")
        print("     Ils sont encodés par l'id 0. Si ça dépasse ~1%, réentraîne le tokenizer "
              "(python src/tokenizer.py) sur ces données.")

    # Encodage par morceaux : la liste Python d'ids (36 octets par token) n'est
    # jamais construite pour tout le corpus, seulement pour un morceau à la fois.
    # int16 (2 octets/token) tant que le vocabulaire tient sous 32 767 → 2× moins de RAM/disque.
    import numpy as np
    dtype_np = np.int16 if tok.taille_vocab <= 32_767 else np.int32
    parts = []
    for morceau in _morceaux(texte):
        parts.append(np.asarray(tok.encoder_dataset(morceau), dtype=dtype_np))
    del texte
    gc.collect()
    if not parts:
        return torch.zeros(0, dtype=torch.int16 if dtype_np == np.int16 else torch.int32)
    data = torch.from_numpy(np.concatenate(parts))
    del parts
    gc.collect()
    return data


class VueBlocs:
    """Vue zéro-copie sur un tenseur (y compris mmap) découpé en blocs entrelacés.
    Permet à get_batch() de piocher train/val sans jamais copier le dataset en RAM."""

    def __init__(self, data, taille_morceau, pas, est_val):
        self.data = data
        self.taille_morceau = taille_morceau
        self.pas = pas
        self.est_val = est_val
        n = len(data)
        nb = n // taille_morceau
        self.blocs = [i for i in range(nb) if ((i % pas) == (pas - 1)) == est_val]
        self._blocs_t = torch.tensor(self.blocs, dtype=torch.long)
        self.debut_reste = nb * taille_morceau
        self.reste = (n - self.debut_reste) if not est_val else 0
        self._longueur = len(self.blocs) * taille_morceau + self.reste

    def __len__(self):
        return self._longueur

    def element_size(self):
        return self.data.element_size()

    def nelement(self):
        return self._longueur

    def tolist(self):
        out = []
        tm = self.taille_morceau
        for b in self.blocs:
            out.extend(self.data[b * tm:(b + 1) * tm].tolist())
        if self.reste:
            out.extend(self.data[self.debut_reste:self.debut_reste + self.reste].tolist())
        return out


def decouper_train_val(data, block_size, ratio_val=0.1, taille_morceau=None, sans_copie=False):
    """
    Sépare `data` en (train, val) par MORCEAUX entrelacés (1 morceau sur 10 -> val).

    Contrairement à data[:90%] / data[90%:], ajouter des données à la fin du corpus
    (rechargement à chaud) ne déplace pas les morceaux existants : ce qui était en
    validation y reste, aucune fuite vers l'entraînement.

    sans_copie=True : retourne des VueBlocs (0 octet copié en RAM, préserve le mmap).
    Trop petit pour être découpé en morceaux -> découpage contigu 90/10 classique.
    """
    n = len(data)
    if taille_morceau is None:
        taille_morceau = max(4096, block_size * 8)
    pas = max(2, round(1 / ratio_val))
    nb = n // taille_morceau
    if nb < pas * 2:                       # au moins 2 morceaux de validation
        coupe = int((1 - ratio_val) * n)
        return data[:coupe], data[coupe:]

    if sans_copie:
        return (
            VueBlocs(data, taille_morceau, pas, est_val=False),
            VueBlocs(data, taille_morceau, pas, est_val=True),
        )

    corps = data[:nb * taille_morceau].view(nb, taille_morceau)
    masque_val = (torch.arange(nb) % pas) == (pas - 1)
    val = corps[masque_val].reshape(-1)
    train = corps[~masque_val].reshape(-1)
    reste = data[nb * taille_morceau:]
    if len(reste):
        train = torch.cat([train, reste])
    return train, val


def recharger_donnees(tok, data_source, cache_file):
    """Re-tokenise depuis la source (appelé en hot-reload)."""
    print("\n  ♻️  Rechargement des données...")
    new_data = _encoder(tok, data_source)
    torch.save(new_data, cache_file)
    print(f"  ✅ {len(new_data):,} tokens — cache mis à jour")
    return new_data


_SEUIL_MMAP_OCTETS = 16_000_000   # >= 16 Mo : ouverture mmap pour économiser la RAM


def charger_ou_encoder(tok, data_source, cache_file, root, temp_dir):
    """Charge les tokens depuis le cache, ou encode + met en cache si besoin."""
    if cache_valide(cache_file, root, data_source):
        print("  ✅ Cache BPE trouvé — chargement instantané...")
        try:
            utiliser_mmap = os.path.getsize(cache_file) >= _SEUIL_MMAP_OCTETS
            if utiliser_mmap:
                try:
                    data = torch.load(cache_file, weights_only=True, mmap=True)
                except Exception:
                    data = torch.load(cache_file, weights_only=True)
            else:
                data = torch.load(cache_file, weights_only=True)
            print(f"     {len(data):,} tokens chargés")
            return data
        except Exception as e:
            print(f"  ⚠️  Cache illisible ({type(e).__name__}) — réencodage...")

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


_OFFSETS_CACHE = {}


def get_batch(train_data, val_data, block_size, batch_size, device, split):
    """
    Extrait un mini-batch aléatoire du dataset.

    x : séquences d'entrée    [token_0, token_1, ..., token_T-1]
    y : séquences cibles      [token_1, token_2, ..., token_T  ]

    y est décalé d'un pas par rapport à x : l'IA doit prédire
    le token suivant à partir des tokens précédents.
    """
    d  = train_data if split == 'train' else val_data
    if len(d) <= block_size:
        raise ValueError(f"Pas assez de tokens ({len(d)}) pour block_size={block_size}.")
    offsets = _OFFSETS_CACHE.get(block_size)
    if offsets is None:
        offsets = torch.arange(block_size + 1, dtype=torch.long)
        _OFFSETS_CACHE[block_size] = offsets
    if isinstance(d, VueBlocs):
        if d.taille_morceau <= block_size:
            raise ValueError(f"taille_morceau ({d.taille_morceau}) doit dépasser block_size ({block_size}).")
        # Piochage direct dans les blocs autorisés (et le reste final si > block_size) sur mmap
        span_bloc = d.taille_morceau - block_size
        span_reste = max(0, d.reste - block_size)
        if span_reste > 0:
            total_pos = len(d.blocs) * span_bloc + span_reste
            pos = torch.randint(total_pos, (batch_size,))
            en_bloc = pos < (len(d.blocs) * span_bloc)
            b_idx = d._blocs_t[(pos // span_bloc).clamp(max=len(d.blocs) - 1)]
            ix_bloc = b_idx * d.taille_morceau + (pos % span_bloc)
            ix_reste = d.debut_reste + (pos - len(d.blocs) * span_bloc).clamp(min=0)
            ix = torch.where(en_bloc, ix_bloc, ix_reste)
        else:
            b_idx = d._blocs_t[torch.randint(len(d.blocs), (batch_size,))]
            dans_bloc = torch.randint(span_bloc, (batch_size,))
            ix = b_idx * d.taille_morceau + dans_bloc
        source = d.data
    else:
        ix = torch.randint(len(d) - block_size, (batch_size,))
        source = d
    # Un seul gather [B, T+1] dans le dtype compact (int16/int32), puis conversion .long() sur GPU
    # → 4× moins de bande passante PCIe et zéro cudaHostAlloc par micro-batch.
    buf = source[ix.unsqueeze(1) + offsets.unsqueeze(0)]
    if device != "cpu":
        buf = buf.to(device, non_blocking=True)
    return buf[:, :-1].long().contiguous(), buf[:, 1:].long().contiguous()
