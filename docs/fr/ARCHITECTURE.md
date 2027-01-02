<div align="right">

[🇬🇧 English](../ARCHITECTURE.md) | 🇫🇷 Français

</div>

# 🔬 Architecture

<div align="center">
    <img src="../../assets/images/French/architecture.webp" srcset="../../assets/images/French/architecture-800.webp 800w, ../../assets/images/French/architecture.webp 2800w" sizes="(max-width: 800px) 100vw, 800px" width="2800" height="1580" alt="Les étapes de WishAI, des textes à l'export" />
</div>

WishAI est surtout une application Windows. Linux et macOS sont en bêta : ils ne sont pas encore terminés et certaines choses peuvent être imparfaites. Là, la ligne de commande passe d'abord. Le chemin habituel est la fenêtre de bureau. Le même moteur peut aussi partir du terminal avec `python go.py`, `wishai` ou `wish`.

## 🔬 Architecture Transformer

```
[Tokens d'entrée]
       ↓
 Token Embedding  (+ RoPE appliqué dans l'attention)
       ↓
┌──────────────────────────────────────┐
│  × N couches (4 à 16 selon preset ;  │
│    1 à 48 en mode Avancé)            │
│                                      │
│  RMSNorm → Multi-Head Attention      │  ← RoPE fait tourner Q et K par position
│          + connexion résiduelle      │     PyTorch SDPA calcule l'attention
│                                      │
│  RMSNorm → SwiGLU Feed-Forward (8/3×)│  ← SiLU(gate) × up → down
│          + connexion résiduelle      │
└──────────────────────────────────────┘
       ↓
  RMSNorm → Linear → Softmax → Token prédit
```

Architecture style LLaMA/Mistral (RoPE + RMSNorm + SwiGLU, sans biais sur les couches linéaires). Tailles, comptées avec un vocabulaire de 4 000 tokens :

| Taille | Paramètres | Couches | Largeur | Têtes | Contexte |
|--------|------------|---------|---------|-------|----------|
| NANO | ~2 M | 4 | 128 | 4 | 256 |
| SMALL | ~7 M | 6 | 256 | 4 | 256 |
| MINI *(par défaut)* | ~21 M | 10 | 384 | 6 | 256 |
| MEDIUM | ~43 M | 12 | 512 | 8 | 256 |
| LARGE (`wish go` seulement) | ~119 M | 16 | 768 | 12 | 512 |

`n_embd` doit être divisible par `2 × n_head`. Détail : [réglages d'entraînement](PARAMETERS.md).

## 🖥️ Application de bureau

```
Fenêtre WishAI (app/, Tauri)
  └── dashboard.py          → localhost, port automatique
        ├── pages de ui/
        ├── /api/…          → entraînement, bibliothèque, réglages
        └── chat_server.py  → lancé quand tu ouvres Discuter
```

Fermer la fenêtre pendant un entraînement **n'arrête pas** le travail : la fenêtre et le chat quittent la mémoire, et une icône reste près de l'horloge. L'entraînement, l'affinage, la pause, la reprise, l'export et la carte des mots passent par `src/app_api.py`.

L'application lance **un seul entraînement à la fois**, qu'il parte de la fenêtre ou de la ligne de commande.

## ⚙️ Chemin terminal (`python go.py`)

Quand tu lances `python go.py`, trois processus démarrent (plus `src/estimates.jl` si Julia est installé, ce que `require.py` propose) :

```
go.py (chef d'orchestre)
  ├── monitor.py        → port auto  (métriques système en temps réel)
  ├── dashboard.py      → port auto  (sert les pages de ui/ + API REST)
  └── train.py          → terminal   (l'entraînement lui-même)
```

`wishai train` et l'application utilisent le même script d'entraînement. `wishai` ne pose jamais de question. `wish` ouvre des menus.

## 🌐 Serveurs locaux

Les trois n'écoutent que sur **localhost**, refusent un `Host` ou un `Origin` non local, et ne répondent qu'au compte utilisateur qui les a lancés (Windows, Linux et macOS). Détail : [SECURITY.md](../../SECURITY.md).

**`dashboard.py`**

| Route | Méthode | Description |
|-------|---------|-------------|
| `/ui/index.html` | GET | Accueil et tableau de bord |
| `/ui/library/library.html` | GET | Bibliothèque de textes |
| `/ui/finetune/index.html` | GET | Affinage |
| `/ui/chat/index.html` | GET | Page de chat (parle à `chat_server.py`) |
| `/ui/words/index.html` | GET | Carte des mots |
| `/ui/devices/index.html` | GET | Page Appareils |
| `/ui/settings/index.html` | GET | Page Réglages |
| `/api/ping` | GET | Vérifie que le serveur est en ligne |
| `/api/events` | GET | Flux SSE : logs d'entraînement, session, métriques système |
| `/api/models` | GET | Historiques de tous les modèles, pour la comparaison |
| `/api/downloads` | GET | Statut des téléchargements en cours |
| `/api/download` | POST | Lance un téléchargement en arrière-plan |
| `/api/app/…` | GET, POST | Actions de l'application : créer, affiner, pause, reprise, renommer, dupliquer, supprimer, exporter, mes textes, réglages, carte des mots, langue |

**`chat_server.py`** : `/api/models`, `/api/status`, `/api/load`, `/api/chat`.

**`monitor.py`** : RAM, VRAM et température en direct, utilisées par le tableau de bord et par la boucle de protection.

## 🍓 Autres machines

`wishai install` installe WishAI sur un Raspberry Pi, une machine Linux ou un Mac. Le PC le pilote ensuite par SSH (`src/core/distant.py`) avec une clé qui ne peut lancer que `wishai agent` (`scripts/agent.py`). Voir le [guide](RASPBERRY_PI.md) (bêta).

## 📁 Fichiers partagés entre processus

**`system/control.json`**

```json
{"commande": "pause", "raison": "RAM 82%", "timestamp": 1718700000.0}
```

L'entraînement contrôle mémoire et température toutes les 5 secondes au plus, et lit ce fichier pendant une pause. Les demandes de pause et d'arrêt de l'application passent par `system/pause` et `system/stop`. `monitor.py` écrit `control.json` quand les conditions de reprise sont réunies. `go.py` le lit après chaque run pour décider de relancer ou non.

Chaque IA terminée vit dans `model/<nom>/` : `modele.safetensors`, son propre `tokenizer.json`, `log_active.json` et sa fiche `wishai.json` (les anciennes IA en `modele.pt` restent lisibles). L'export est à part : l'application, `wishai export` ou `wish export` lance `src/exporter.py`, qui écrit les [fichiers GGUF ou ONNX](EXPORT.md).

## 🗂️ Structure des fichiers

```
WishAi/
├── Start WishAI.bat   ← COMMENCE ICI (Windows : double-clic)
├── ui/                 ← ce que tu vois : les pages de l'application
│   ├── index.html      ← accueil et entraînement
│   ├── finetune/       ← affinage (SFT)
│   ├── chat/           ← discuter avec ton IA
│   ├── words/          ← carte des mots
│   ├── library/        ← bibliothèque de textes
│   ├── devices/        ← tes machines
│   ├── settings/       ← réglages
│   ├── home/           ← liste de tes IA
│   └── common/         ← couleurs, icônes, polices, animations
├── src/                ← le moteur en Python (entraînement, affinage, serveurs)
│   ├── core/           ← presets, protection, checkpoints, sécurité
│   └── languages/      ← traductions anglaises
├── app/                ← la fenêtre de bureau (Tauri)
├── installer/          ← construit WishAI-Setup
├── tools/              ← scripts internes, absents de WishAI-Setup
├── examples/           ← exemples de questions/réponses pour l'affinage
├── data/               ← tes textes d'entraînement (.txt)
├── model/              ← tes IA
├── wishai, wishai.bat  ← ligne de commande principale (docs/fr/CLI.md)
├── wish, wish.bat      ← raccourcis interactifs
├── scripts/            ← commandes du terminal
├── tests/              ← vérifications automatiques
├── docs/               ← documentation (version française : docs/fr/)
├── site/               ← site web, construit à partir de README.md et docs/
└── system/             ← fichiers créés pendant l'exécution, ne pas modifier
```
