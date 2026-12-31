<div align="right">

[🇬🇧 English](../PARAMETERS.md) | 🇫🇷 Français

</div>

# 🔧 Paramètres WishAI — Guide Expert

Cette page explique chaque réglage de la configuration Expert.
Reviens ici quand tu as une question sur un réglage.

---

## batch_size & grad_accum_steps — Accumulation de gradients

À chaque étape, l'IA apprend sur un « batch » d'exemples simultanément.
`batch_size` = taille du batch chargé en VRAM à la fois.
Pour éviter les erreurs `CUDA Out of Memory`, on utilise l'**Accumulation de Gradients**.

**Comment ça marche :**
Avec `batch_size = 4` et `grad_accum_steps = 4` :
L'IA lit 4 batchs de 4 exemples, accumule les erreurs et fait une seule mise à jour.
**Batch effectif = 16** — sans exploser la VRAM.

**Configurations recommandées :**

| Config | batch_size | grad_accum | Effectif | Profil |
|--------|-----------|------------|----------|--------|
| Léger | 4 | 2 | 8 | CPU / < 4 Go VRAM |
| Standard | 4 | 4 | 16 | 6–8 Go VRAM |
| Gros modèle | 4 | 8 | 32 | 12+ Go VRAM |

> **Règle d'or :** garde `batch_size` petit (4), augmente `grad_accum_steps` pour plus de stabilité.

---

## block_size — La Fenêtre de Contexte

Nombre de tokens que l'IA peut lire simultanément pour prédire le suivant. C'est sa mémoire à court terme.

| block_size | ≈ mots de contexte | Usage |
|---|---|---|
| 64 | ~45 mots | Très rapide, phrases très courtes |
| 128 | ~90 mots | Prototypage |
| 256 | ~180 mots ← | **Bon équilibre** |
| 512 | ~360 mots | Paragraphes complets |
| 1024 | ~730 mots | Textes longs, lent |

> Avec BPE, 1 token ≈ 0,7 mot en anglais, ≈ 0,6 mot en français.

---

## n_embd — Richesse Interne

Chaque token est représenté par un vecteur de `n_embd` nombres.
Plus c'est grand, plus l'IA nuance sa compréhension, mais plus ça coûte en mémoire.

| Taille | n_embd |
|---|---|
| NANO | 128 |
| SMALL | 256 |
| MINI | 384 |
| MEDIUM | 512 |
| LARGE | 768 |

> **Contrainte :** `n_embd` doit être divisible par `2 × n_head` (chaque tête reçoit un nombre entier et pair de valeurs).
> Exemple : n_embd=512 → valeurs valides de n_head : 1, 2, 4, **8**, 16, 32
>
> Pour l'[export GGUF en Int4 ou Int8](EXPORT.md), `n_embd` doit aussi être un multiple de 32.

---

## n_head — Têtes d'Attention

Le mécanisme d'attention est divisé en `n_head` têtes parallèles.
Chaque tête apprend à repérer un type de relation différent dans le texte.

**Ce que les têtes apprennent (en pratique) :**
- Sujets et verbes
- Pronoms et références (il, elle, ça...)
- Négations et nuances
- Relations syntaxiques
- L'IA décide elle-même — on ne contrôle pas ça

**Règle :** `n_embd` doit être divisible par `2 × n_head`.

---

## n_layer — Profondeur du Réseau

Nombre de blocs Transformer empilés. Chaque couche affine la compréhension.

| n_layer | Vitesse | Taille correspondante |
|---|---|---|
| 4 | ⚡ Très rapide | NANO |
| 6 | ⚡ Rapide | SMALL |
| 10 | 🔄 Moyen | MINI |
| 12 | 🐢 Lent | MEDIUM |
| 16 | 🐢 Très lent | LARGE |

---

## dropout — Protection Contre le Surapprentissage

À chaque étape, `dropout × 100` % des connexions sont désactivées aléatoirement.
Ça force l'IA à généraliser plutôt qu'à mémoriser.

| dropout | Effet | Quand l'utiliser |
|---|---|---|
| 0.0 | Désactivé | Très gros textes |
| 0.1 | Léger | Taille NANO |
| 0.15 | Modéré | Tailles SMALL et MINI |
| 0.2 | Marqué | Tailles MEDIUM et LARGE |
| 0.3 et plus | Fort | Peu de textes, risque de surapprentissage |

---

## learning_rate — Vitesse d'Apprentissage

Contrôle la taille du « pas » à chaque mise à jour des paramètres.

| Valeur | Usage |
|---|---|
| `1e-3` = 0.001 | Souvent instable, à éviter |
| `3e-4` = 0.0003 | **Valeur des tailles NANO à MEDIUM** |
| `1e-4` = 0.0001 | Taille LARGE et affinage (SFT) |

**Symptôme de LR trop grand :** `train_loss` remonte ou devient NaN.
**Symptôme de LR trop petit :** convergence très lente, plateau prématuré.

> WishAI utilise un **scheduler cosinus** : une courte montée, puis une décroissance douce jusqu'à `learning_rate × 0.1`.

---

## eval_interval & eval_iters — Fréquence de Mesure

`eval_interval` : toutes les N étapes, calcule la `val_loss`.
`eval_iters` : nombre de batchs utilisés pour estimer la val_loss.

| eval_interval | eval_iters | Effet |
|---|---|---|
| 100 | 50 | Dashboard très réactif, ~5% plus lent |
| 500 | 100 | **Bon équilibre** |
| 1000 | 200 | Entraînement rapide, courbe moins détaillée |

---

## Comprendre val_loss et train_loss

**train_loss** — erreur sur les données d'entraînement. Doit descendre.
**val_loss** — erreur sur des données jamais vues. C'est la vraie mesure de performance.

| Situation | Interprétation | Action |
|---|---|---|
| Les deux descendent | ✅ Apprentissage normal | Continue |
| train_loss ↓, val_loss ↑ | ⚠️ Surapprentissage | Augmente dropout, ajoute des données |
| Les deux stagnent | 🔄 Convergence | Arrête-le. Seuls le mode automatique de `python go.py` et l'affinage avec un nombre d'étapes automatique s'arrêtent d'eux-mêmes |
| val_loss → NaN | 🚨 LR trop grand | Divise learning_rate par 3 |

---

## Perplexité — Lire les Résultats

`perplexité = e^(val_loss)`

Représente « entre combien de mots l'IA hésite » à chaque prédiction.

| val_loss | Perplexité | Ce que ça veut dire |
|---|---|---|
| > 5.0 | > 148 | L'IA apprend les bases |
| 3.0 – 5.0 | 20 – 148 | Ça progresse |
| 2.0 – 3.0 | 7 – 20 | Le texte commence à être cohérent |
| < 2.0 | < 7 | Phrases claires sur des textes simples |

> Compare ces valeurs seulement entre des modèles qui ont le même tokenizer et le même genre de textes. Elles ne se comparent pas à GPT-2 ni à d'autres projets.

---

## Surapprentissage — L'Ennemi Silencieux

Surapprentissage = l'IA mémorise les données au lieu de comprendre le langage.

**Symptômes :**
- `train_loss` très bas, `val_loss` qui remonte
- Le texte généré répète des phrases d'entraînement mot pour mot

**Solutions (par efficacité) :**
1. Ajouter plus de données d'entraînement
2. Augmenter `dropout` (ex. 0.2 → 0.3)
3. Réduire la taille du modèle (`n_layer` ou `n_embd`)
4. Arrêter l'entraînement tôt. WishAI le fait tout seul seulement dans le mode automatique de `python go.py` et à l'affinage avec un nombre d'étapes automatique

---

## Checkpoints — Ne Jamais Perdre Son Travail

Un checkpoint = sauvegarde complète (poids + optimiseur + étape actuelle).

WishAI en enregistre un toutes les `checkpoint_interval` étapes (500 par défaut) et **au moins toutes les 5 minutes** : une coupure ne coûte jamais plus de 5 minutes.

**Si ton PC s'éteint ou si tu arrêtes l'entraînement :** reprends-le depuis l'accueil de l'application, ou avec `.\wishai.bat resume <nom>`.

---

## Presets Recommandés

| Preset | n_embd | n_head | n_layer | block_size | dropout | Paramètres | Carte graphique conseillée |
|--------|--------|--------|---------|------------|---------|------------|----------------------------|
| 🐢 NANO | 128 | 4 | 4 | 256 | 0.1 | ~2 M | Aucune, ou moins de 4 Go |
| 🚀 SMALL | 256 | 4 | 6 | 256 | 0.15 | ~7 M | 4 à 6 Go |
| ⚡ MINI *(par défaut)* | 384 | 6 | 10 | 256 | 0.15 | ~21 M | 4 à 8 Go |
| ⚡ MEDIUM | 512 | 8 | 12 | 256 | 0.2 | ~43 M | 6 à 8 Go |
| 🧠 LARGE | 768 | 12 | 16 | 512 | 0.2 | ~119 M | 12 Go ou plus |

Paramètres comptés avec un vocabulaire de 4 000 tokens. Dans l'application, les tailles NANO à MEDIUM s'appellent Très petite, Petite, Normale et Grande.

---

## Mode Avancé de l'application

Dans **Nouvelle IA**, le mode **Avancé** accepte toute valeur entre ces bornes. L'application te dit ensuite si ton PC peut l'entraîner.

| Réglage | Minimum | Maximum |
|---|---|---|
| Couches (`n_layer`) | 1 | 48 |
| Largeur (`n_embd`) | 64 | 2048 |
| Têtes (`n_head`) | 1 | 32 |
| Contexte (`block_size`) | 32 | 2048 |
| `batch_size` | 1 | 128 |
| `grad_accum_steps` | 1 | 64 |
| `dropout` | 0 | 0.5 |
| `learning_rate` | 0.000001 | 0.01 |

Tu choisis aussi combien de fois l'IA lit tes textes : 1, 2, 3, 5 ou 10.
