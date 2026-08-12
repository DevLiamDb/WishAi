"""
core/ — morceaux de nanogpt_bpe.py découpés en modules séparés.

  presets.py             → configs matérielles (NANO/SMALL/.../LARGE) + détection du PC
  protection_runtime.py  → surveillance RAM/VRAM/température pendant l'entraînement
  config_wizard.py       → assistant de configuration interactif (questions/réponses)
  data_pipeline.py       → chargement tokenizer + encodage BPE + cache + mini-batches
  checkpoints.py         → reprise, fine-tuning, sauvegarde périodique et finale

nanogpt_bpe.py reste le point d'entrée (lancé via ./wish go ou python nanogpt_bpe.py) :
il orchestre ces modules mais garde la boucle d'entraînement elle-même, trop
couplée à l'état local (modèle, optimiseur, data) pour être extraite proprement.
"""
