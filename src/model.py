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
from torch.utils.checkpoint import checkpoint as _grad_checkpoint


@dataclass
class ConfigModele:
    """Hyperparamètres d'architecture du modèle.

    arch_version=1 (défaut) : architecture 1.x classique (100 % compatible anciens modèles).
    arch_version=2          : active GQA (n_kv_head = n_head // 2), weight_tying, qk_norm
                              et supprime le buffer mort masque_causal.
    """
    vocab_size:   int
    n_embd:       int
    n_head:       int
    n_layer:      int
    block_size:   int
    dropout:      float = 0.0
    n_kv_head:    int | None = None
    weight_tying: bool = False
    qk_norm:      bool = False
    arch_version: int = 1

    def __post_init__(self):
        if self.arch_version >= 2:
            if not self.weight_tying:
                self.weight_tying = True
            if not self.qk_norm:
                self.qk_norm = True
            if self.n_kv_head is None:
                self.n_kv_head = max(1, self.n_head // 2) if (self.n_head >= 4 and self.n_head % 2 == 0) else self.n_head
        if self.n_kv_head is None:
            self.n_kv_head = self.n_head
        if self.n_kv_head <= 0 or self.n_head % self.n_kv_head != 0:
            raise ValueError(f"n_kv_head ({self.n_kv_head}) doit diviser n_head ({self.n_head})")


def config_depuis_dict(hp, vocab_size=None, dropout=None):
    """Construit ConfigModele depuis un dict d'architecture/hyperparams (v1 ou v2)."""
    vocab = vocab_size or hp.get("vocab_size") or hp.get("taille_vocab")
    arch_v = int(hp.get("arch_version") or 1)
    n_kv = hp.get("n_kv_head")
    return ConfigModele(
        vocab_size=int(vocab),
        n_embd=int(hp["n_embd"]),
        n_head=int(hp["n_head"]),
        n_layer=int(hp["n_layer"]),
        block_size=int(hp["block_size"]),
        dropout=float(hp.get("dropout", 0.0) if dropout is None else dropout),
        n_kv_head=int(n_kv) if n_kv is not None else None,
        weight_tying=bool(hp.get("weight_tying", arch_v >= 2)),
        qk_norm=bool(hp.get("qk_norm", arch_v >= 2)),
        arch_version=arch_v,
    )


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
        # Noyau fusionné natif PyTorch (CUDA, ROCm, XPU, MPS, CPU) — mêmes poids, plus rapide.
        # Cast léger de weight vers x.dtype pour déclencher le noyau CUDA fusionné sous AMP bf16/fp16.
        # Pendant un export ONNX opset 17 (TorchScript), aten::rms_norm n'est pas supporté → formule standard.
        if hasattr(F, "rms_norm") and not torch.onnx.is_in_onnx_export():
            w = self.weight if self.weight.dtype == x.dtype else self.weight.to(x.dtype)
            return F.rms_norm(x, (x.shape[-1],), w, self.eps)
        # Repli ONNX / anciennes versions : rsqrt = 1 / sqrt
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
    Conserve le dtype exact de x (évite l'upcast implicite FP32 sous AMP bfloat16/float16).
    """
    T = x.shape[2]
    if cos.ndim == 2:
        cos = cos[:T].unsqueeze(0).unsqueeze(0)   # [1, 1, T, d//2]
        sin = sin[:T].unsqueeze(0).unsqueeze(0)
    elif cos.ndim == 4 and cos.shape[2] != T:
        cos = cos[:, :, :T]
        sin = sin[:, :, :T]
    if cos.dtype != x.dtype:
        cos = cos.to(x.dtype)
        sin = sin.to(x.dtype)
    x1  = x[..., ::2]    # dimensions paires
    x2  = x[..., 1::2]   # dimensions impaires
    # Rotation dans le plan complexe :
    # x_new[2i]   = x[2i]   * cos - x[2i+1] * sin
    # x_new[2i+1] = x[2i]   * sin + x[2i+1] * cos
    x_rot = torch.stack([x1 * cos - x2 * sin,
                         x1 * sin + x2 * cos], dim=-1)
    return x_rot.flatten(-2)   # [B, n_head, T, taille_tete]


class CacheKV:
    """Cache KV pré-alloué : écriture in-place sans torch.cat à chaque token généré."""

    def __init__(self, n_layer, batch_size, n_head, max_len, taille_tete):
        self.n_layer     = n_layer
        self.batch_size  = batch_size
        self.n_head      = n_head
        self.max_len     = max_len
        self.taille_tete = taille_tete
        self.k           = None
        self.v           = None
        self.pos         = 0

    def etendre(self, couche, k, v):
        if self.k is None:
            forme = (self.n_layer, self.batch_size, self.n_head, self.max_len, self.taille_tete)
            self.k = torch.empty(forme, device=k.device, dtype=k.dtype)
            self.v = torch.empty(forme, device=v.device, dtype=v.dtype)
        t = k.shape[2]
        p = self.pos
        self.k[couche, :, :, p:p + t] = k
        self.v[couche, :, :, p:p + t] = v
        return self.k[couche, :, :, :p + t], self.v[couche, :, :, :p + t]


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
        self.n_kv_head   = cfg.n_kv_head or cfg.n_head
        self.taille_tete = cfg.n_embd // cfg.n_head
        self.kv_dim      = self.n_kv_head * self.taille_tete

        # Projections sans biais (comme LLaMA / Mistral ; GQA si n_kv_head < n_head)
        self.wq          = nn.Linear(cfg.n_embd, cfg.n_embd, bias=False)
        self.wk          = nn.Linear(cfg.n_embd, self.kv_dim, bias=False)
        self.wv          = nn.Linear(cfg.n_embd, self.kv_dim, bias=False)
        self.proj_sortie = nn.Linear(cfg.n_embd, cfg.n_embd, bias=False)
        self.q_norm      = RMSNorm(self.taille_tete) if cfg.qk_norm else None
        self.k_norm      = RMSNorm(self.taille_tete) if cfg.qk_norm else None
        self._w_qkv      = None   # cache fusionné en inférence (zéro impact sur state_dict)
        self._fusion_eval = False

        self.dropout_att = nn.Dropout(cfg.dropout)
        self.dropout_res = nn.Dropout(cfg.dropout)

        # Masque causal : gardé uniquement sur arch_version=1 pour la compatibilité 1.x.
        if cfg.arch_version < 2:
            self.register_buffer(
                'masque_causal',
                torch.tril(torch.ones(cfg.block_size, cfg.block_size))
            )

    def train(self, mode=True):
        self._w_qkv = None
        if mode:
            self._fusion_eval = False
        return super().train(mode)

    def _apply(self, fn, recurse=True):
        self._w_qkv = None
        return super()._apply(fn, recurse=recurse)

    def _load_from_state_dict(self, *args, **kwargs):
        self._w_qkv = None
        return super()._load_from_state_dict(*args, **kwargs)

    def forward(self, x, cos, sin, cache=None, couche=0):
        B, T, C = x.shape
        H = self.n_head
        H_kv = self.n_kv_head
        D = self.taille_tete

        # Projections Q, K, V → [B, H, T, D] et [B, H_kv, T, D]
        # En inférence (flux/chat, sans gradient), une seule GEMM fusionnée remplace 3 appels
        # sans dupliquer les poids pendant estimer_perte() en entraînement.
        if (self._fusion_eval and not self.training
                and not torch.is_grad_enabled() and not torch.onnx.is_in_onnx_export()):
            if self._w_qkv is None:
                self._w_qkv = torch.cat((self.wq.weight, self.wk.weight, self.wv.weight), dim=0)
            q, k, v = F.linear(x, self._w_qkv).split((C, self.kv_dim, self.kv_dim), dim=-1)
            q = q.view(B, T, H, D).transpose(1, 2)
            k = k.view(B, T, H_kv, D).transpose(1, 2)
            v = v.view(B, T, H_kv, D).transpose(1, 2)
        else:
            q = self.wq(x).view(B, T, H, D).transpose(1, 2)
            k = self.wk(x).view(B, T, H_kv, D).transpose(1, 2)
            v = self.wv(x).view(B, T, H_kv, D).transpose(1, 2)

        # QK-Norm optionnelle (v2) avant RoPE pour stabiliser l'attention à LR élevé
        if self.q_norm is not None:
            q = self.q_norm(q)
            k = self.k_norm(k)

        # RoPE sur Q et K
        q = appliquer_rope(q, cos, sin)
        k = appliquer_rope(k, cos, sin)

        # Cache KV (génération) : statique (CacheKV, in-place) ou liste (compatibilité tests)
        if isinstance(cache, CacheKV):
            est_causal = (cache.pos == 0)
            k, v = cache.etendre(couche, k, v)
        else:
            passe = None if cache is None else cache[couche]
            if passe is not None:
                k = torch.cat((passe[0], k), dim=2)
                v = torch.cat((passe[1], v), dim=2)
            if cache is not None:
                cache[couche] = (k, v)
            est_causal = (passe is None)

        # Attention causale SDPA (GQA natif PyTorch 2.10, ou expansion K/V pendant export ONNX)
        gqa = (H_kv != H)
        if gqa and torch.onnx.is_in_onnx_export():
            rep = H // H_kv
            k_att = k.repeat_interleave(rep, dim=1)
            v_att = v.repeat_interleave(rep, dim=1)
            out = F.scaled_dot_product_attention(
                q, k_att, v_att, is_causal=est_causal,
                dropout_p=self.dropout_att.p if self.training else 0.0)
        elif gqa:
            out = F.scaled_dot_product_attention(
                q, k, v, is_causal=est_causal, enable_gqa=True,
                dropout_p=self.dropout_att.p if self.training else 0.0)
        else:
            out = F.scaled_dot_product_attention(
                q, k, v, is_causal=est_causal,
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
        self._w12 = None   # cache fusionné en inférence (zéro impact sur state_dict)
        self._fusion_eval = False
        self.dropout = nn.Dropout(cfg.dropout)

    def train(self, mode=True):
        self._w12 = None
        if mode:
            self._fusion_eval = False
        return super().train(mode)

    def _apply(self, fn, recurse=True):
        self._w12 = None
        return super()._apply(fn, recurse=recurse)

    def _load_from_state_dict(self, *args, **kwargs):
        self._w12 = None
        return super()._load_from_state_dict(*args, **kwargs)

    def forward(self, x):
        # SwiGLU : SiLU(gate) * up → down
        if (self._fusion_eval and not self.training
                and not torch.is_grad_enabled() and not torch.onnx.is_in_onnx_export()):
            if self._w12 is None:
                self._w12 = torch.cat((self.w1.weight, self.w2.weight), dim=0)
            gate, up = F.linear(x, self._w12).chunk(2, dim=-1)
            return self.dropout(self.w3(F.silu(gate) * up))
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
        masque = probs.cumsum(dim=-1) - probs >= top_p
        masque[:, 0] = False
        tri    = tri.masked_fill(masque, float("-inf"))
        logits = torch.zeros_like(tri).scatter_(1, ordre, tri)
    return logits


def _tirer_token(logits, recents, temperature=1.0, top_p=1.0, penalite=1.0, fin=None):
    """Échantillonnage rapide pour flux() : tirage direct dans l'espace trié
    (un seul softmax, sans scatter inverse sur tout le vocabulaire)."""
    if penalite != 1.0 and recents.shape[1]:
        vus = torch.zeros_like(logits, dtype=torch.bool).scatter_(1, recents, True)
        if fin is not None:
            vus[:, fin] = False
        freine = torch.where(logits > 0, logits / penalite, logits * penalite)
        logits = torch.where(vus, freine, logits)
    logits = logits / max(float(temperature), 1e-5)
    if top_p < 1.0:
        tri, ordre = logits.sort(dim=-1, descending=True)
        probs = F.softmax(tri, dim=-1)
        masque = probs.cumsum(dim=-1) - probs >= top_p
        masque[:, 0] = False   # toujours garder au moins le token le plus probable (même si top_p <= 0)
        probs.masked_fill_(masque, 0.0)
        return ordre.gather(-1, torch.multinomial(probs, num_samples=1))
    return torch.multinomial(F.softmax(logits, dim=-1), num_samples=1)


# ================================================================
#  MODELE COMPLET : WishAI_BPE
# ================================================================

class WishAI_BPE(nn.Module):
    """
    Modèle WishAI complet — architecture moderne (RoPE + RMSNorm + SwiGLU).

    Entrée  : séquence d'IDs de tokens (entiers)
    Sortie  : logits sur le vocabulaire + perte (si targets fournis)
    """

    def __init__(self, cfg, grad_checkpoint=False):
        super().__init__()
        self.cfg             = cfg
        self.grad_checkpoint = bool(grad_checkpoint)
        self.token_embedding = nn.Embedding(cfg.vocab_size, cfg.n_embd)
        # Pas d'embedding de position — RoPE s'en charge
        self.blocs           = nn.ModuleList([BlocTransformer(cfg) for _ in range(cfg.n_layer)])
        self.norm_finale     = RMSNorm(cfg.n_embd)
        self.tete_lm         = nn.Linear(cfg.n_embd, cfg.vocab_size, bias=False)

        self.apply(self._init_poids)
        if cfg.weight_tying:
            self.tete_lm.weight = self.token_embedding.weight

        # Précalcul des fréquences RoPE (buffers → suivent le .to(device))
        taille_tete = cfg.n_embd // cfg.n_head
        cos, sin    = precomputer_rope(taille_tete, cfg.block_size)
        self.register_buffer("rope_cos", cos)
        self.register_buffer("rope_sin", sin)

    def load_state_dict(self, state_dict, strict=True, assign=False):
        res = super().load_state_dict(state_dict, strict=strict, assign=assign)
        if self.cfg.weight_tying:
            self.tete_lm.weight = self.token_embedding.weight
        return res

    def activer_eco_vram(self, actif=True):
        """Active ou désactive le mode Éco VRAM (gradient checkpointing)."""
        self.grad_checkpoint = bool(actif)
        return self

    def activer_fusion_eval(self, actif=True):
        """Active/désactive les projections fusionnées QKV et FFN en inférence."""
        for bloc in self.blocs:
            bloc.attention._fusion_eval = bool(actif)
            bloc.ffn._fusion_eval = bool(actif)
            if not actif:
                bloc.attention._w_qkv = None
                bloc.ffn._w12 = None
        return self

    def _init_poids(self, module):
        """Initialisation des poids (std=0.02, sans biais)."""
        if isinstance(module, (nn.Linear, nn.Embedding)):
            torch.nn.init.normal_(module.weight, mean=0.0, std=0.02)

    def forward(self, idx, targets=None, cache=None, dernier_seulement=False):
        """
        cache : None (entraînement), CacheKV (pré-alloué), ou une liste d'un élément
        par bloc (None au départ), remplie avec les K/V.
        dernier_seulement : en génération, évite de calculer norm_finale + tete_lm sur
        les tokens du prompt dont seuls les K/V servent.
        """
        if idx.dtype != torch.long:
            idx = idx.long()
        B, T = idx.shape
        if isinstance(cache, CacheKV):
            deja = cache.pos
        elif cache is None or cache[0] is None:
            deja = 0
        else:
            deja = cache[0][0].shape[2]
        x    = self.token_embedding(idx)   # [B, T, n_embd]

        cos = self.rope_cos[deja:deja + T].unsqueeze(0).unsqueeze(0)
        sin = self.rope_sin[deja:deja + T].unsqueeze(0).unsqueeze(0)

        for i, bloc in enumerate(self.blocs):
            if self.grad_checkpoint and self.training and cache is None:
                x = _grad_checkpoint(bloc, x, cos, sin, None, i, use_reentrant=False)
            else:
                x = bloc(x, cos, sin, cache, i)

        if isinstance(cache, CacheKV):
            cache.pos += T

        if dernier_seulement and targets is None:
            x = self.norm_finale(x[:, -1:, :])
        else:
            x = self.norm_finale(x)
        logits = self.tete_lm(x)

        perte = None
        if targets is not None:
            if targets.dtype != torch.long:
                targets = targets.long()
            B, T, V = logits.shape
            # ignore_index=-100 : convention PyTorch standard pour exclure des
            # positions du calcul de la loss (utilisé par le SFT pour masquer
            # le prompt — voir src/sft_pipeline.py). Sans impact sur le
            # pretraining, qui ne fournit jamais -100 comme target.
            perte = F.cross_entropy(logits.reshape(B * T, V), targets.reshape(B * T), ignore_index=-100)
        return logits, perte

    def flux(self, idx, max_nouveaux_tokens, temperature=1.0, top_p=1.0,
             penalite=1.0, fin=None):
        """
        Génère les tokens un à un et les renvoie au fur et à mesure ([B, 1]).
        S'arrête sur le token `fin` (non renvoyé), pour un lot d'une seule séquence.
        """
        if max_nouveaux_tokens <= 0 or idx.shape[1] == 0:
            return
        taille = self.cfg.block_size
        B      = idx.shape[0]
        # Tampon pré-alloué en int64 (requis par scatter_ dans _tirer_token même si idx est int16)
        depart_init = min(idx.shape[1], taille)
        tampon = torch.empty((B, depart_init + max_nouveaux_tokens), dtype=torch.long, device=idx.device)
        tampon[:, :depart_init] = idx[:, -depart_init:].long()
        longueur = depart_init
        debut_gen = depart_init

        cache = CacheKV(len(self.blocs), B, self.cfg.n_kv_head or self.cfg.n_head,
                        taille, self.cfg.n_embd // self.cfg.n_head)
        for _ in range(max_nouveaux_tokens):
            if cache.pos == 0 or cache.pos >= taille:
                # Premier passage, ou cache plein : on repart de la fin du texte.
                # La moitié seulement, sinon il faudrait tout recalculer à chaque token.
                garde = min(longueur, taille) if cache.pos == 0 else min(longueur, max(1, taille // 2))
                cache.pos = 0
                logits, _ = self(tampon[:, longueur - garde:longueur], cache=cache, dernier_seulement=True)
            else:
                logits, _ = self(tampon[:, longueur - 1:longueur], cache=cache, dernier_seulement=True)
            recents = tampon[:, max(debut_gen, longueur - 64):longueur]
            suivant = _tirer_token(logits[:, -1, :].float(), recents,
                                   temperature, top_p, penalite, fin)
            if fin is not None and suivant[0].item() == fin:
                return
            tampon[:, longueur:longueur + 1] = suivant
            longueur += 1
            yield suivant

    def generer(self, idx, max_nouveaux_tokens, temperature=1.0, top_p=1.0, penalite=1.0):
        """Génère des tokens et renvoie toute la séquence (autorégressif)."""
        nouveaux = self.flux(idx, max_nouveaux_tokens, temperature, top_p, penalite)
        return torch.cat((idx, *nouveaux), dim=1)
