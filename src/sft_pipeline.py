"""
Pipeline de données pour le Supervised Fine-Tuning (SFT) — WishAI.

Différence avec le pretraining (src/core/data_pipeline.py) :
  - Le pretraining traite tout le dataset comme UN SEUL flux de texte
    continu et pioche des fenêtres aléatoires dedans.
  - Le SFT travaille par EXEMPLES : chaque exemple est une paire
    (prompt, réponse), formatée avec des tokens spéciaux, complétée
    par du padding, et la perte n'est calculée QUE sur la réponse
    (le prompt est masqué avec IGNORE_INDEX).

Format attendu pour un dataset SFT (fichier JSON) :
  [
    {"prompt": "Question ou instruction", "response": "Réponse attendue"},
    ...
  ]
Voir examples/example.json pour un exemple complet.
"""

import json

import torch

# Tokens réservés pour structurer un exemple :
#   <|prompt|>   ...texte de la question/instruction...
#   <|response|> ...texte de la réponse...
#   <|end|>      marque la fin de la réponse (le modèle apprend à s'arrêter)
#   <|pad|>      complète les séquences plus courtes que block_size
SPECIAL_TOKENS = ["<|prompt|>", "<|response|>", "<|end|>", "<|pad|>"]

# Convention PyTorch standard : les positions avec ce label sont
# ignorées par F.cross_entropy (voir model.py). Sert à masquer le
# prompt pour que la loss ne porte que sur la réponse.
IGNORE_INDEX = -100


def charger_dataset_instructions(chemin):
    """Charge un dataset JSON de paires prompt/réponse.

    Retourne une liste de tuples (prompt, response), en ignorant les
    entrées vides ou mal formées.
    """
    with open(chemin, "r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, list):
        raise ValueError(
            f"{chemin} : format invalide — attendu une liste de "
            f'{{"prompt": ..., "response": ...}}'
        )

    exemples = []
    for item in data:
        prompt   = str(item.get("prompt", "")).strip()
        response = str(item.get("response", "")).strip()
        if prompt and response:
            exemples.append((prompt, response))

    if not exemples:
        raise ValueError(f"{chemin} : aucun exemple valide trouvé")

    return exemples


_ALIAS = (("prompt", "response"), ("instruction", "output"), ("question", "answer"), ("input", "output"))


def _paire(item):
    """Retourne (prompt, response) quel que soit le nom des champs, sinon None."""
    if not isinstance(item, dict):
        return None
    msgs = item.get("messages")
    if isinstance(msgs, list):
        q = next((m.get("content") for m in msgs if isinstance(m, dict) and m.get("role") == "user"), None)
        r = next((m.get("content") for m in msgs if isinstance(m, dict) and m.get("role") == "assistant"), None)
        item = {"prompt": q or "", "response": r or ""}
    for a, b in _ALIAS:
        q, r = str(item.get(a) or "").strip(), str(item.get(b) or "").strip()
        if a == "instruction" and item.get("input"):
            q = f"{q} {str(item['input']).strip()}".strip()
        if q and r:
            return q, r
    return None


def lire_dataset(chemin):
    """("qa", [(prompt, response)]) ou ("texte", [str]) quand il n'y a pas de questions/réponses."""
    with open(chemin, "r", encoding="utf-8") as f:
        brut = f.read()
    if chemin.lower().endswith(".txt"):
        textes = [t.strip() for t in brut.split("\n\n") if t.strip()]
    else:
        data = json.loads(brut)
        if not isinstance(data, list):
            raise ValueError("Le fichier doit contenir une liste.")
        paires = [p for p in map(_paire, data) if p]
        if paires:
            if len(paires) != len(data):
                raise ValueError("Le fichier mélange des questions/réponses et d'autres lignes.")
            return "qa", paires
        textes = [str(x.get("text", "") if isinstance(x, dict) else x).strip() for x in data]
        textes = [t for t in textes if t]
    if not textes:
        raise ValueError("Aucun exemple utilisable dans ce fichier.")
    return "texte", textes


def construire_dataset_texte(tok, textes, block_size):
    """Texte libre : découpé en blocs, la perte porte sur tous les tokens, sans tokens de chat."""
    pad = tok.token_vers_id["<|pad|>"]
    ids = []
    for t in textes:
        ids += _encoder_texte(tok, t) + [tok.token_vers_id["<|end|>"]]
    inputs, labels = [], []
    for i in range(0, max(1, len(ids) - 1), block_size):
        x, y = ids[i:i + block_size], ids[i + 1:i + block_size + 1]
        x = x[:len(y)]
        if not y:
            continue
        inputs.append(x + [pad] * (block_size - len(x)))
        labels.append(y + [IGNORE_INDEX] * (block_size - len(y)))
    if not inputs:
        raise ValueError("Texte trop court pour l'entraînement.")
    dt = torch.int16 if tok.taille_vocab <= 32_767 else torch.int32
    return torch.tensor(inputs, dtype=dt), torch.tensor(labels, dtype=dt)


def _encoder_texte(tok, texte):
    """Pré-tokenise comme à l'entraînement (split() : espaces ET retours à la ligne)."""
    return tok.encoder(" ".join(texte.split()))


def construire_exemple(tok, prompt, response, block_size):
    """Construit (input_ids, labels) décalés de 1 token pour un exemple prompt/réponse.

    Séquence complète : <|prompt|> <prompt> <|response|> <réponse> <|end|>
    input_ids (x)     : seq[:-1]  (+ <|pad|> jusqu'à block_size)
    labels    (y)     : seq[1:]   avec IGNORE_INDEX sur le prompt et le padding

    Ainsi, à la position de <|response|>, le modèle prédit le 1er token de la réponse,
    et au dernier token de la réponse, il prédit <|end|>.
    """
    id_pad      = tok.token_vers_id["<|pad|>"]
    id_end      = tok.token_vers_id["<|end|>"]
    id_prompt   = tok.token_vers_id["<|prompt|>"]
    id_response = tok.token_vers_id["<|response|>"]

    prefix = [id_prompt] + _encoder_texte(tok, prompt) + [id_response]
    answer = _encoder_texte(tok, response) + [id_end]
    seq    = prefix + answer

    x_raw = seq[:-1]
    y_raw = [IGNORE_INDEX] * (len(prefix) - 1) + answer

    tronque = len(x_raw) > block_size
    input_ids = x_raw[:block_size]
    labels    = y_raw[:block_size]

    manque = block_size - len(input_ids)
    if manque > 0:
        input_ids = input_ids + [id_pad] * manque
        labels    = labels + [IGNORE_INDEX] * manque

    return input_ids, labels, tronque


def construire_dataset(tok, exemples, block_size):
    """Pré-encode tous les exemples en deux tenseurs (inputs, labels)."""
    tous_inputs, tous_labels = [], []
    nb_tronques = 0
    nb_ignores  = 0

    for prompt, response in exemples:
        input_ids, labels, tronque = construire_exemple(tok, prompt, response, block_size)
        if tronque:
            nb_tronques += 1
        # Si le prompt dépasse block_size, tous les labels sont -100 -> cross_entropy = NaN
        if not any(lbl != IGNORE_INDEX for lbl in labels):
            nb_ignores += 1
            continue
        tous_inputs.append(input_ids)
        tous_labels.append(labels)

    if nb_tronques:
        print(f"  ⚠️  {nb_tronques}/{len(exemples)} exemple(s) tronqué(s) "
              f"(plus long que block_size={block_size})")
    if nb_ignores:
        print(f"  ⚠️  {nb_ignores} exemple(s) ignoré(s) (prompt >= block_size={block_size}, "
              f"aucun token de réponse visible)")
    if not tous_inputs:
        raise ValueError(
            f"Aucun exemple exploitable pour block_size={block_size} "
            f"(tous les prompts sont trop longs)."
        )

    dt = torch.int16 if tok.taille_vocab <= 32_767 else torch.int32
    inputs = torch.tensor(tous_inputs, dtype=dt)
    labels = torch.tensor(tous_labels, dtype=dt)
    return inputs, labels


def get_batch_sft(inputs, labels, batch_size, device):
    """Pioche un batch aléatoire d'exemples COMPLETS (pas de fenêtre glissante
    comme en pretraining — chaque exemple est une unité indivisible)."""
    n  = inputs.shape[0]
    bs = min(batch_size, n)
    ix = torch.randint(n, (bs,), device=inputs.device)
    x  = inputs[ix]
    y  = labels[ix]
    if x.device.type != device:
        x = x.to(device, non_blocking=True)
        y = y.to(device, non_blocking=True)
    return x.long(), y.long()
