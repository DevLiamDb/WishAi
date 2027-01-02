"""
core/ — morceaux de train.py découpés en modules séparés.

  presets.py             → configs matérielles (NANO/SMALL/.../LARGE) + détection du PC
  protection_runtime.py  → surveillance RAM/VRAM/température pendant l'entraînement
  config_wizard.py       → assistant de configuration interactif (questions/réponses)
  data_pipeline.py       → chargement tokenizer + encodage BPE + cache + mini-batches
  checkpoints.py         → reprise, fine-tuning, sauvegarde périodique et finale

train.py reste le point d'entrée (lancé via ./wish go ou python src/train.py) :
il orchestre ces modules mais garde la boucle d'entraînement elle-même, trop
couplée à l'état local (modèle, optimiseur, data) pour être extraite proprement.
"""
