<div align="right">

[🇬🇧 English](../ARCHITECTURE.md) | 🇫🇷 Français

</div>

# 🔬 Architecture

<div align="center">
<img src="../../assets/images/French/architecture.png" alt="Les étapes de WishAI, des textes à l'export" width="100%" />
</div>

## 🔬 Architecture Transformer

```
[Tokens d'entrée]
       ↓
 Token Embedding  (+ RoPE appliqué dans l'attention)
       ↓
┌──────────────────────────────────────┐
│  × N couches (4 à 16 selon preset)   │
│                                      │
│  RMSNorm → Multi-Head Attention      │  ← RoPE fait tourner Q et K par position
│          + connexion résiduelle      │
│                                      │
│  RMSNorm → SwiGLU Feed-Forward (8/3×)│  ← SiLU(gate) × up → down
│          + connexion résiduelle      │
└──────────────────────────────────────┘
       ↓
  RMSNorm → Linear → Softmax → Token prédit
```

Architecture style LLaMA/Mistral (RoPE + RMSNorm + SwiGLU). Tout est commenté ligne par ligne dans le code.

## ⚙️ Architecture interne — comment les composants communiquent

Quand tu lances `python go.py`, trois processus démarrent (plus `estimates.jl` si Julia est installé, ce que `require.py` propose) :

```
go.py (chef d'orchestre)
  ├── monitor.py        → port auto  (métriques système en temps réel)
  ├── dashboard.py      → port auto  (sert les pages de ui/ + API REST)
  └── nanogpt_bpe.py   → terminal   (l'entraînement lui-même)
```

**`dashboard.py` — serveur HTTP complet**

| Route | Méthode | Description |
|-------|---------|-------------|
| `/ui/index.html` | GET | Accueil et tableau de bord |
| `/ui/library/library.html` | GET | Bibliothèque de textes |
| `/api/ping` | GET | Vérifie que le serveur est en ligne |
| `/api/events` | GET | Flux SSE — logs d'entraînement + session + métriques système |
| `/api/models` | GET | Historiques de tous les modèles pour la comparaison |
| `/api/downloads` | GET | Statut de tous les téléchargements en cours |
| `/api/download` | POST | Lance un téléchargement en arrière-plan |
| `/api/app/…` | GET, POST | Actions de l'application : créer, affiner, pause, reprise, renommer, dupliquer, supprimer, exporter, mes textes, réglages, carte des mots |

**`system/control.json` — communication inter-processus**

```json
{"commande": "pause", "raison": "RAM 82%", "timestamp": 1718700000.0}
```

L'entraînement contrôle mémoire et température toutes les 5 secondes au plus, et lit ce fichier pendant une pause. Les demandes de pause et d'arrêt de l'application passent par `system/pause` et `system/stop`. `monitor.py` l'écrit quand les conditions de reprise sont réunies. `go.py` le lit après chaque run pour décider de relancer ou non.

L'export est à part : l'application lance `src/exporter.py`, qui écrit les [fichiers GGUF ou ONNX](EXPORT.md).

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
│   ├── home/           ← liste de tes IA
│   └── common/         ← couleurs, icônes, polices, animations
├── src/                ← le moteur en Python (entraînement, affinage, serveurs)
├── app/                ← la fenêtre de bureau (Tauri)
├── installer/       ← construit WishAI-Setup
├── tools/             ← scripts internes, absents de WishAI-Setup
├── examples/           ← exemples de questions/réponses pour l'affinage
├── data/               ← tes textes d'entraînement (.txt)
├── model/              ← tes IA
├── wishai, wishai.bat  ← ligne de commande principale (docs/fr/CLI.md)
├── wish, wish.bat      ← raccourcis interactifs
├── scripts/            ← commandes du terminal
├── tests/              ← vérifications automatiques
├── docs/               ← documentation (version française : docs/fr/)
└── system/             ← fichiers créés pendant l'exécution, ne pas modifier
```
