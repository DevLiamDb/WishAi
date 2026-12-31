"""
=================================================================
  MODELE WishAI — Architecture moderne (2024)
=================================================================
Inspiré de LLaMA / Mistral :
  • RMSNorm        au lieu de LayerNorm  (plus stable, plus rapide)
  • Pre-norm       (inchangé par rapport à GPT-2)
  • RoPE           au lieu d'embeddings de position appris
                   (meilleure généralisation sur les séquences longues)
  • SwiGLU         au lieu de ReLU/GeLU dans le FFN
                   (meilleure loss à paramètres égaux)
  • Sans biais     sur les couches linéaires (comme LLaMA)

Nombre de paramètres MINI (n_embd=384, n_head=6, n_layer=10) : ~21M
=================================================================
"""
from dataclasses import dataclass

import torch
import torch.nn as nn
from torch.nn import functional as F


@dataclass
class ConfigModele:
    """Hyperparamètres d'architecture du modèle."""
    vocab_size: int
    n_embd:     int
    n_head:     int
    n_layer:    int
    block_size: int
    dropout:    float = 0.0


# ================================================================
#  RMSN ORM
#  Remplace LayerNorm : pas de biais, calcul plus simple.
#  x_norm = weight * x / sqrt(mean(x²) + eps)
# ================================================================

class RMSNorm(nn.Module):
    """RMSNorm : normalisation par la racine de la moyenne des carrés."""

    def __init__(self, dim, eps=1e-6):
        super().__init__()
        self.eps    = eps
        self.weight = nn.Parameter(torch.ones(dim))

    def forward(self, x):
        # rsqrt = 1 / sqrt
        norme = x.pow(2).mean(-1, keepdim=True).add(self.eps).rsqrt()
        return self.weight * x * norme


# ================================================================
#  ROPE — ROTARY POSITION EMBEDDING
#  Applique une rotation aux vecteurs Q et K selon leur position.
#  Avantage vs embeddings appris : généralise mieux à des longueurs
#  non vues à l'entraînement, et encode la distance relative.
# ================================================================

def precomputer_rope(taille_tete, block_size, device="cpu"):
    """
    Précalcule les fréquences cos/sin pour RoPE.

    Retourne deux tenseurs de forme [block_size, taille_tete // 2].
    """
    assert taille_tete % 2 == 0, "taille_tete doit etre paire pour RoPE"
    # Fréquences : theta_i = 1 / 10000^(2i / d)
    theta     = 1.0 / (10000 ** (
        torch.arange(0, taille_tete, 2, device=device).float() / taille_tete
    ))
    positions = torch.arange(block_size, device=device).float()
    freqs     = torch.outer(positions, theta)   # [T, d//2]
    return freqs.cos(), freqs.sin()


def appliquer_rope(x, cos, sin):
    """
    Applique RoPE au tenseur x de forme [B, n_head, T, taille_tete].

    Paires de dimensions (0,1), (2,3), ... → rotation par (cos, sin).
    """
    T   = x.shape[2]
    cos = cos[:T].unsqueeze(0).unsqueeze(0)   # [1, 1, T, d//2]
    sin = sin[:T].unsqueeze(0).unsqueeze(0)
    x1  = x[..., ::2]    # dimensions paires
    x2  = x[..., 1::2]   # dimensions impaires
    # Rotation dans le plan complexe :
    # x_new[2i]   = x[2i]   * cos - x[2i+1] * sin
    # x_new[2i+1] = x[2i]   * sin + x[2i+1] * cos
    x_rot = torch.stack([x1 * cos - x2 * sin,
                         x1 * sin + x2 * cos], dim=-1)
    return x_rot.flatten(-2)   # [B, n_head, T, taille_tete]


# ================================================================
#  ATTENTION MULTI-TETES (avec RoPE)
#  Implémentation fusionnée (toutes les têtes en un seul tenseur).
# ================================================================

class AttentionMultiTetes(nn.Module):
    """
    Multi-Head Attention avec RoPE.

    Différences vs GPT-2 :
      - Projections Q/K/V sans biais
      - RoPE appliqué sur Q et K avant le produit scalaire
      - Projection de sortie sans biais
    """

    def __init__(self, cfg):
        super().__init__()
        assert cfg.n_embd % cfg.n_head == 0, "n_embd doit etre divisible par n_head"
        self.n_head      = cfg.n_head
        self.taille_tete = cfg.n_embd // cfg.n_head

        # Projections sans biais (comme LLaMA)
        self.wq          = nn.Linear(cfg.n_embd, cfg.n_embd, bias=False)
        self.wk          = nn.Linear(cfg.n_embd, cfg.n_embd, bias=False)
        self.wv          = nn.Linear(cfg.n_embd, cfg.n_embd, bias=False)
        self.proj_sortie = nn.Linear(cfg.n_embd, cfg.n_embd, bias=False)

        self.dropout_att = nn.Dropout(cfg.dropout)
        self.dropout_res = nn.Dropout(cfg.dropout)

        # Masque causal : plus utilisé par le calcul, gardé pour que les modèles
        # déjà enregistrés (qui le contiennent) se chargent sans erreur.
        self.register_buffer(
            'masque_causal',
            torch.tril(torch.ones(cfg.block_size, cfg.block_size))
        )

    def forward(self, x, cos, sin, cache=None, couche=0):
        B, T, C = x.shape
        H = self.n_head
        D = self.taille_tete

        # Projections Q, K, V → forme [B, H, T, D]
        q = self.wq(x).view(B, T, H, D).transpose(1, 2)
        k = self.wk(x).view(B, T, H, D).transpose(1, 2)
        v = self.wv(x).view(B, T, H, D).transpose(1, 2)

        # RoPE sur Q et K
        q = appliquer_rope(q, cos, sin)
        k = appliquer_rope(k, cos, sin)

        # Cache KV (génération) : on ajoute les nouveaux K/V à ceux déjà calculés
        passe = None if cache is None else cache[couche]
        if passe is not None:
            k = torch.cat((passe[0], k), dim=2)
            v = torch.cat((passe[1], v), dim=2)
        if cache is not None:
            cache[couche] = (k, v)

        # Attention causale par le noyau optimisé de PyTorch (SDPA) : mêmes
        # calculs que (q @ kᵀ / √D) masqué puis softmax, en plus rapide.
        out = F.scaled_dot_product_attention(
            q, k, v, is_causal=passe is None,
            dropout_p=self.dropout_att.p if self.training else 0.0)

        # Recombinaison des têtes puis projection
        out = out.transpose(1, 2).contiguous().view(B, T, C)
        return self.dropout_res(self.proj_sortie(out))


# ================================================================
#  FEED-FORWARD SWIGLU
#  Remplace ReLU/GeLU par SwiGLU : deux branches + porte SiLU.
#
#  FFN(x) = W3( SiLU(W1(x)) * W2(x) )
#
#  Taille cachée : 8/3 × n_embd (arrondi au multiple de 64).
#  Pour n_embd=384 : 8/3 × 384 = 1024 exactement.
#  Paramètres FFN = 3 × n_embd × hidden (même ordre que GPT-2 ×4).
# ================================================================

class CoucheFFN(nn.Module):
    """Feed-Forward SwiGLU : porte SiLU sur deux projections parallèles."""

    def __init__(self, cfg):
        super().__init__()
        # 8/3 × n_embd, arrondi au multiple de 64
        hidden = int(8 / 3 * cfg.n_embd)
        hidden = ((hidden + 63) // 64) * 64

        self.w1 = nn.Linear(cfg.n_embd, hidden, bias=False)   # projection "gate"
        self.w2 = nn.Linear(cfg.n_embd, hidden, bias=False)   # projection "up"
        self.w3 = nn.Linear(hidden, cfg.n_embd, bias=False)   # projection "down"
        self.dropout = nn.Dropout(cfg.dropout)

    def forward(self, x):
        # SwiGLU : SiLU(gate) * up → down
        return self.dropout(self.w3(F.silu(self.w1(x)) * self.w2(x)))


# ================================================================
#  BLOC TRANSFORMER MODERNE
#  Pre-norm + RMSNorm + AttentionMultiTetes(RoPE) + SwiGLU
# ================================================================

class BlocTransformer(nn.Module):
    """Bloc Transformer moderne : pre-norm, RMSNorm, RoPE, SwiGLU."""

    def __init__(self, cfg):
        super().__init__()
        self.attention = AttentionMultiTetes(cfg)
        self.ffn       = CoucheFFN(cfg)
        self.norm1     = RMSNorm(cfg.n_embd)
        self.norm2     = RMSNorm(cfg.n_embd)

    def forward(self, x, cos, sin, cache=None, couche=0):
        x = x + self.attention(self.norm1(x), cos, sin, cache, couche)   # attention + résiduel
        x = x + self.ffn(self.norm2(x))                   # FFN + résiduel
        return x


# Réglages du chat : moins de mots improbables et moins de boucles
REGLAGES_CHAT = {"top_p": 0.9, "penalite": 1.1}


def filtrer_logits(logits, recents, temperature=1.0, top_p=1.0, penalite=1.0, fin=None):
    """
    logits [B, V] → logits prêts à être tirés au sort.
    recents [B, n] : derniers tokens générés (pas la question), rendus moins probables.
    """
    if penalite != 1.0 and recents.shape[1]:
        vus = torch.zeros_like(logits, dtype=torch.bool).scatter_(1, recents, True)
        if fin is not None:
            vus[:, fin] = False   # ne jamais gêner la fin de réponse
        freine = torch.where(logits > 0, logits / penalite, logits * penalite)
        logits = torch.where(vus, freine, logits)
    logits = logits / max(float(temperature), 1e-5)
    if top_p < 1.0:
        tri, ordre = logits.sort(dim=-1, descending=True)
        probs = F.softmax(tri, dim=-1)
        # on garde les plus probables jusqu'à atteindre top_p (au moins un)
        tri    = tri.masked_fill(probs.cumsum(dim=-1) - probs >= top_p, float("-inf"))
        logits = torch.zeros_like(tri).scatter_(1, ordre, tri)
    return logits


# ================================================================
#  MODELE COMPLET : WishAI_BPE
# ================================================================

class WishAI_BPE(nn.Module):
    """
    Modèle WishAI complet — architecture moderne (RoPE + RMSNorm + SwiGLU).

    Entrée  : séquence d'IDs de tokens (entiers)
    Sortie  : logits sur le vocabulaire + perte (si targets fournis)
    """

    def __init__(self, cfg):
        super().__init__()
        self.cfg             = cfg
        self.token_embedding = nn.Embedding(cfg.vocab_size, cfg.n_embd)
        # Pas d'embedding de position — RoPE s'en charge
        self.blocs           = nn.ModuleList([BlocTransformer(cfg) for _ in range(cfg.n_layer)])
        self.norm_finale     = RMSNorm(cfg.n_embd)
        self.tete_lm         = nn.Linear(cfg.n_embd, cfg.vocab_size, bias=False)

        self.apply(self._init_poids)

        # Précalcul des fréquences RoPE (buffers → suivent le .to(device))
        taille_tete = cfg.n_embd // cfg.n_head
        cos, sin    = precomputer_rope(taille_tete, cfg.block_size)
        self.register_buffer("rope_cos", cos)
        self.register_buffer("rope_sin", sin)

    def _init_poids(self, module):
        """Initialisation des poids (std=0.02, sans biais)."""
        if isinstance(module, (nn.Linear, nn.Embedding)):
            torch.nn.init.normal_(module.weight, mean=0.0, std=0.02)

    def forward(self, idx, targets=None, cache=None):
        """
        cache : None (entraînement), ou une liste d'un élément par bloc (None au
        départ), remplie avec les K/V. idx ne contient alors que les nouveaux tokens :
        le premier appel prend le contexte entier, les suivants un seul token.
        """
        B, T = idx.shape
        deja = 0 if cache is None or cache[0] is None else cache[0][0].shape[2]
        x    = self.token_embedding(idx)   # [B, T, n_embd]

        cos = self.rope_cos[deja:deja + T]
        sin = self.rope_sin[deja:deja + T]

        for i, bloc in enumerate(self.blocs):
            x = bloc(x, cos, sin, cache, i)

        x      = self.norm_finale(x)
        logits = self.tete_lm(x)

        perte = None
        if targets is not None:
            B, T, V = logits.shape
            # ignore_index=-100 : convention PyTorch standard pour exclure des
            # positions du calcul de la loss (utilisé par le SFT pour masquer
            # le prompt — voir src/sft_pipeline.py). Sans impact sur le
            # pretraining, qui ne fournit jamais -100 comme target.
            perte = F.cross_entropy(logits.view(B * T, V), targets.view(B * T), ignore_index=-100)
        return logits, perte

    def flux(self, idx, max_nouveaux_tokens, temperature=1.0, top_p=1.0,
             penalite=1.0, fin=None):
        """
        Génère les tokens un à un et les renvoie au fur et à mesure ([B, 1]).
        S'arrête sur le token `fin` (non renvoyé), pour un lot d'une seule séquence.
        """
        taille = self.cfg.block_size
        depart = idx.shape[1]
        cache  = None
        for _ in range(max_nouveaux_tokens):
            if cache is None or cache[0][0].shape[2] >= taille:
                # Premier passage, ou cache plein : on repart de la fin du texte.
                # La moitié seulement, sinon il faudrait tout recalculer à chaque token.
                garde     = taille if cache is None else max(1, taille // 2)
                cache     = [None] * len(self.blocs)
                logits, _ = self(idx[:, -garde:], cache=cache)
            else:
                logits, _ = self(idx[:, -1:], cache=cache)
            logits  = filtrer_logits(logits[:, -1, :].float(), idx[:, depart:][:, -64:],
                                     temperature, top_p, penalite, fin)
            suivant = torch.multinomial(F.softmax(logits, dim=-1), num_samples=1)
            if fin is not None and suivant[0].item() == fin:
                return
            idx = torch.cat((idx, suivant), dim=1)
            yield suivant

    def generer(self, idx, max_nouveaux_tokens, temperature=1.0, top_p=1.0, penalite=1.0):
        """Génère des tokens et renvoie toute la séquence (autorégressif)."""
        nouveaux = self.flux(idx, max_nouveaux_tokens, temperature, top_p, penalite)
        return torch.cat((idx, *nouveaux), dim=1)
