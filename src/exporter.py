"""Exporter une IA en GGUF ou ONNX, avec la précision au choix.

    python src/exporter.py <nom> <format>      # formats : voir FORMATS

Le résultat va dans model/<nom>/export/. La dernière ligne affichée est un JSON
que l'application relit.
"""

import json
import os
import shutil
import sys
import tempfile

SRC = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(SRC)
sys.path.insert(0, SRC)

from core.web_security import nom_modele_valide

# identifiant -> (nom affiché, ce que c'est, octets par poids)
FORMATS = {
    "gguf-q4_0": ("GGUF Int4", "Le plus léger.", 0.56),
    "gguf-q8_0": ("GGUF Int8", "Léger, presque aussi bon que l'original.", 1.06),
    "gguf-f16": ("GGUF FP16", "Moitié moins lourd, sans perte visible.", 2.0),
    "gguf-f32": ("GGUF FP32", "Précision d'origine.", 4.0),
    "onnx-int4": ("ONNX Int4", "Le plus léger.", 0.75),
    "onnx-int8": ("ONNX Int8", "Léger, presque aussi bon que l'original.", 1.1),
    "onnx-fp16": ("ONNX FP16", "Moitié moins lourd, sans perte visible.", 2.0),
    "onnx-fp32": ("ONNX FP32", "Précision d'origine.", 4.0),
}
SPECIAUX = {"<|prompt|>", "<|response|>", "<|end|>", "<|pad|>", "<|endoftext|>"}


def _fichier_modele(dossier):
    for nom in ("modele.safetensors", "modele.pt", "best_model.pt", "checkpoint.pt"):
        chemin = os.path.join(dossier, nom)
        if os.path.exists(chemin):
            return chemin
    raise ValueError("Cette IA n'a pas encore de modèle enregistré.")


def _extraire_config(ckpt, dossier):
    """Extrait ConfigModele depuis le checkpoint (prioritaire) ou log_active.json (fallback)."""
    from model import ConfigModele
    for cle in ("architecture", "hyperparams"):
        hp = ckpt.get(cle)
        if isinstance(hp, dict):
            vocab = hp.get("vocab_size") or ckpt.get("taille_vocab") or hp.get("taille_vocab")
            if vocab:
                return ConfigModele(vocab_size=vocab, n_embd=hp["n_embd"], n_head=hp["n_head"],
                                    n_layer=hp["n_layer"], block_size=hp["block_size"], dropout=0.0)
    try:
        with open(os.path.join(dossier, "log_active.json"), encoding="utf-8") as f:
            hp = json.load(f)["hyperparams"]
        vocab = hp.get("taille_vocab") or hp.get("vocab_size")
        if not vocab:
            raise ValueError("Impossible de lire la taille du vocabulaire de cette IA.")
        return ConfigModele(vocab_size=vocab, n_embd=hp["n_embd"], n_head=hp["n_head"],
                            n_layer=hp["n_layer"], block_size=hp["block_size"], dropout=0.0)
    except ValueError:
        raise
    except (OSError, KeyError):
        raise ValueError("Impossible de lire l'architecture de cette IA.")


def charger(dossier):
    from model import WishAI_BPE
    from core.checkpoints import charger_modele_dossier
    from core.safe_load import charger_checkpoint
    chemin = _fichier_modele(dossier)
    if os.path.basename(chemin) in ("modele.safetensors", "modele.pt"):
        lu = charger_modele_dossier(dossier, map_location="cpu", en_fp32=True)
    else:
        lu = charger_checkpoint(chemin, map_location="cpu")
    if not isinstance(lu, dict):
        return lu.eval()
    modele = WishAI_BPE(_extraire_config(lu, dossier))
    etat = lu.get("modele_state", lu)
    poids = {k.replace("_orig_mod.", ""): (v.float() if v.is_floating_point() else v) for k, v in etat.items()}
    try:
        modele.load_state_dict(poids, assign=True)
    except TypeError:
        modele.load_state_dict(poids)
    return modele.eval()


def _tokenizer(dossier):
    for chemin in (os.path.join(dossier, "tokenizer.json"), os.path.join(ROOT, "system", "tokenizer.json")):
        if os.path.exists(chemin):
            return chemin
    return None


def quantifier_q4_0(poids):
    """Le format Q4_0 de llama.cpp : par blocs de 32 poids, une échelle FP16 puis 16 octets."""
    import numpy as np
    lignes, colonnes = poids.shape
    blocs = poids.reshape(-1, 32)
    extreme = np.take_along_axis(blocs, np.abs(blocs).argmax(1)[:, None], 1)     # avec son signe
    echelle = extreme / -8.0
    inverse = np.divide(1.0, echelle, out=np.zeros_like(echelle), where=echelle != 0)
    q = np.minimum(15, (blocs * inverse + 8.5).astype(np.int32)).astype(np.uint8)
    octets = np.empty((len(blocs), 18), np.uint8)
    octets[:, :2] = echelle.astype("<f2").view(np.uint8).reshape(-1, 2)
    octets[:, 2:] = q[:, :16] | (q[:, 16:] << 4)
    return octets.reshape(lignes, colonnes // 32 * 18)


def _table_gpt2():
    """Octet -> caractère dans les vocabulaires « gpt2 » de llama.cpp (l'espace y devient Ġ)."""
    visibles = {*range(33, 127), *range(161, 173), *range(174, 256)}
    caches = iter(range(256, 512))
    return [chr(o if o in visibles else next(caches)) for o in range(256)]


def _jeton_gguf(jeton, table):
    """WishAI marque la fin d'un mot par </w> ; llama.cpp, lui, écrit les octets du jeton : une espace."""
    if jeton in SPECIAUX:
        return jeton
    if jeton.endswith("</w>"):
        jeton = jeton[:-4] + " "
    return "".join(table[o] for o in jeton.encode("utf-8"))


def exporter_gguf(modele, dossier, sortie, precision):
    import gguf
    import numpy as np
    from gguf.quants import quantize

    cfg = modele.cfg
    if precision in ("q4_0", "q8_0") and cfg.n_embd % 32:
        raise ValueError("Int4 et Int8 en GGUF demandent une largeur multiple de 32. Prends FP16.")
    etat = modele.state_dict()

    noms = {"token_embedding.weight": "token_embd.weight", "norm_finale.weight": "output_norm.weight",
            "tete_lm.weight": "output.weight"}
    for i in range(cfg.n_layer):
        for ici, la in (("attention.wq", "attn_q"), ("attention.wk", "attn_k"), ("attention.wv", "attn_v"),
                        ("attention.proj_sortie", "attn_output"), ("ffn.w1", "ffn_gate"), ("ffn.w2", "ffn_up"),
                        ("ffn.w3", "ffn_down"), ("norm1", "attn_norm"), ("norm2", "ffn_norm")):
            noms[f"blocs.{i}.{ici}.weight"] = f"blk.{i}.{la}.weight"

    writer = gguf.GGUFWriter(sortie, "llama")
    writer.add_name("WishAI-Model")
    writer.add_context_length(cfg.block_size)
    writer.add_embedding_length(cfg.n_embd)
    writer.add_block_count(cfg.n_layer)
    writer.add_feed_forward_length(etat["blocs.0.ffn.w1.weight"].shape[0])    # w1 est (ff_dim, n_embd)
    writer.add_head_count(cfg.n_head)
    writer.add_head_count_kv(cfg.n_head)        # Pas de GQA par defaut dans WishAI
    writer.add_layer_norm_rms_eps(1e-6)
    writer.add_rope_dimension_count(cfg.n_embd // cfg.n_head)
    writer.add_file_type({"f32": gguf.LlamaFileType.ALL_F32, "f16": gguf.LlamaFileType.MOSTLY_F16,
                          "q8_0": gguf.LlamaFileType.MOSTLY_Q8_0, "q4_0": gguf.LlamaFileType.MOSTLY_Q4_0}[precision])

    # Metadonnees du tokenizer BPE
    chemin_tok = _tokenizer(dossier)
    ajout_eos = False
    if chemin_tok:
        with open(chemin_tok, encoding="utf-8") as f:
            tok = json.load(f)
        par_id = {int(k): v for k, v in tok.get("id_vers_token", {}).items()}
        t2i = tok.get("token_vers_id", {})
        par_id = par_id or {int(v): k for k, v in t2i.items()}
        jetons = [par_id.get(i, f"<unk_{i}>") for i in range(cfg.vocab_size)]
        if "<|end|>" in t2i:
            eos_id = int(t2i["<|end|>"])
        else:
            # llama.cpp GPT-2 retombe sinon sur l'id 11 (souvent une virgule) :
            # on ajoute un token de fin dédié dans le vocabulaire et les matrices d'embedding.
            eos_id = len(jetons)
            jetons.append("<|endoftext|>")
            ajout_eos = True
        table = _table_gpt2()
        writer.add_tokenizer_model("gpt2")
        writer.add_token_list([_jeton_gguf(t, table) for t in jetons])
        writer.add_token_types([gguf.TokenType.CONTROL if t in SPECIAUX else gguf.TokenType.NORMAL for t in jetons])
        fusions = [f"{_jeton_gguf(a, table)} {_jeton_gguf(b, table)}" for a, b in tok.get("merges", []) if isinstance(a, str) and isinstance(b, str)]
        if fusions:
            writer.add_token_merges(fusions)
        writer.add_eos_token_id(eos_id)
        if "<|pad|>" in t2i:
            writer.add_pad_token_id(int(t2i["<|pad|>"]))
        try:
            writer.add_tokenizer_pre("gpt-2")
        except Exception:
            pass

    for nom, tenseur in etat.items():
        if nom not in noms:                      # masque_causal : inutile hors de WishAI
            continue
        poids = tenseur.float().numpy()
        if ajout_eos and nom in ("token_embedding.weight", "tete_lm.weight"):
            poids = np.vstack([poids, np.zeros((1, poids.shape[1]), dtype=poids.dtype)])
        # les normes (1 dimension) restent toujours en FP32
        if poids.ndim == 1 or precision == "f32":
            writer.add_tensor(noms[nom], poids)
        elif precision == "f16":
            writer.add_tensor(noms[nom], poids.astype(np.float16))
        elif precision == "q8_0":
            type_q = gguf.GGMLQuantizationType.Q8_0
            writer.add_tensor(noms[nom], quantize(poids, type_q), raw_dtype=type_q)
        else:
            writer.add_tensor(noms[nom], quantifier_q4_0(poids), raw_dtype=gguf.GGMLQuantizationType.Q4_0)

    writer.write_header_to_file()
    writer.write_kv_data_to_file()
    writer.write_tensors_to_file()
    writer.close()


def exporter_onnx(modele, sortie, precision):
    import torch

    # ONNX opset 17 / ORT CPU attend du FP32 en entrée de traçage (même si le checkpoint était bf16/fp16)
    modele = modele.float()
    cfg = modele.cfg
    longueur = min(cfg.block_size, 16)
    exemple = torch.randint(0, cfg.vocab_size, (1, longueur), dtype=torch.long)
    with tempfile.TemporaryDirectory() as tmp:
        brut = sortie if precision == "fp32" else os.path.join(tmp, "brut.onnx")
        torch.onnx.export(modele, (exemple,), brut, opset_version=17, do_constant_folding=True, dynamo=False,
                          input_names=["input_ids"], output_names=["logits"],
                          dynamic_axes={"input_ids": {0: "batch_size", 1: "sequence_length"},
                                        "logits": {0: "batch_size", 1: "sequence_length"}})
        if precision == "int8":
            from onnxruntime.quantization import QuantType, quantize_dynamic
            quantize_dynamic(brut, sortie, weight_type=QuantType.QInt8)
        elif precision == "int4":
            from onnxruntime.quantization.matmul_nbits_quantizer import MatMulNBitsQuantizer
            q = MatMulNBitsQuantizer(brut, bits=4, block_size=32, is_symmetric=True)
            q.process()
            q.model.save_model_to_file(sortie)
        elif precision == "fp16":
            import onnx
            from onnxruntime.transformers.float16 import convert_float_to_float16
            onnx.save(convert_float_to_float16(onnx.load(brut), keep_io_types=True), sortie)


def exporter(nom, format_, modeles=None):
    """Écrit le fichier demandé et retourne {"fichier", "mo", "dossier"}."""
    if format_ not in FORMATS:
        raise ValueError("Format inconnu. Au choix : " + ", ".join(FORMATS))
    if not nom_modele_valide(nom):
        raise ValueError(f"Nom de modèle invalide : {nom!r}")
    dossier = os.path.join(modeles or os.path.join(ROOT, "model"), nom)
    if not os.path.isdir(dossier):
        raise ValueError(f"L'IA « {nom} » n'existe pas.")
    modele = charger(dossier)
    genre, precision = format_.split("-")
    destination = os.path.join(dossier, "export")
    os.makedirs(destination, exist_ok=True)
    sortie = os.path.join(destination, f"{nom}-{precision}.{genre}")
    try:
        if genre == "gguf":
            exporter_gguf(modele, dossier, sortie, precision)
        else:
            exporter_onnx(modele, sortie, precision)
            if _tokenizer(dossier):               # ONNX ne l'embarque pas
                shutil.copy2(_tokenizer(dossier), os.path.join(destination, "tokenizer.json"))
    except ImportError as e:
        raise ValueError(f"Il manque le module « {e.name} ». Lance la réparation de WishAI.")
    return {"fichier": os.path.basename(sortie), "mo": round(os.path.getsize(sortie) / 1e6, 1),
            "dossier": destination}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        print(json.dumps(exporter(sys.argv[1], sys.argv[2]), ensure_ascii=False))
    except (ValueError, OSError, RuntimeError) as e:
        print(json.dumps({"erreur": str(e)}, ensure_ascii=False))
        sys.exit(1)
