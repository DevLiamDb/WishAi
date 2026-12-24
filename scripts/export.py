import os
import sys
import json
import shutil
import torch

if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

# Assurer que 'src' est dans le chemin d'importation
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(ROOT)

from src.model import WishAI_BPE, ConfigModele
from src.core.safe_load import charger_checkpoint
from src.core.web_security import nom_modele_valide


def _extraire_config(ckpt, model_dir):
    """Extrait ConfigModele depuis le checkpoint (prioritaire) ou log_active.json (fallback)."""
    if "architecture" in ckpt and isinstance(ckpt["architecture"], dict):
        arch = ckpt["architecture"]
        return ConfigModele(
            vocab_size=arch["vocab_size"],
            n_embd=arch["n_embd"],
            n_head=arch["n_head"],
            n_layer=arch["n_layer"],
            block_size=arch["block_size"],
            dropout=0.0,
        )
    if "hyperparams" in ckpt and isinstance(ckpt["hyperparams"], dict):
        hp = ckpt["hyperparams"]
        vocab = ckpt.get("taille_vocab") or hp.get("taille_vocab") or hp.get("vocab_size")
        if vocab:
            return ConfigModele(
                vocab_size=vocab,
                n_embd=hp["n_embd"],
                n_head=hp["n_head"],
                n_layer=hp["n_layer"],
                block_size=hp["block_size"],
                dropout=0.0,
            )

    log_file = os.path.join(model_dir, "log_active.json")
    if not os.path.exists(log_file):
        raise FileNotFoundError(
            f"Impossible de lire l'architecture (ni dans {os.path.basename(model_dir)}/modele.pt "
            f"ni dans {log_file})."
        )
    with open(log_file, "r", encoding="utf-8") as f:
        log_data = json.load(f)
    hp = log_data.get("hyperparams", {})
    return ConfigModele(
        vocab_size=hp.get("taille_vocab", 4000),
        n_embd=hp.get("n_embd", 64),
        n_head=hp.get("n_head", 4),
        n_layer=hp.get("n_layer", 4),
        block_size=hp.get("block_size", 128),
        dropout=0.0,
    )


def _load_model(pt_file, model_dir):
    print("Chargement du modele PyTorch...")
    modele_ou_dict = charger_checkpoint(pt_file, map_location="cpu")

    if isinstance(modele_ou_dict, dict):
        print("  Format checkpoint detecte. Reconstruction de l'architecture...")
        cfg = _extraire_config(modele_ou_dict, model_dir)
        modele = WishAI_BPE(cfg)

        state_dict = modele_ou_dict.get("modele_state", modele_ou_dict)
        clean_dict = {k.replace("_orig_mod.", ""): v for k, v in state_dict.items()}
        modele.load_state_dict(clean_dict)
        return modele
    return modele_ou_dict

def exporter_onnx(model_dir):
    """Exporte le modele vers ONNX."""
    print("\n--- Exportation vers ONNX ---")
    fichiers_pt = [
        os.path.join(model_dir, "modele.pt"),
        os.path.join(model_dir, "best_model.pt"),
        os.path.join(model_dir, "checkpoint.pt")
    ]
    pt_file = next((f for f in fichiers_pt if os.path.exists(f)), None)
    
    if not pt_file:
        print(f"[ERREUR] Aucun fichier modele.pt, best_model.pt ou checkpoint.pt trouve dans {model_dir}")
        return

    try:
        import onnx  # noqa: F401
    except ImportError:
        print("[ERREUR] Le module 'onnx' n'est pas installe. Lance: ./wish repair")
        return
    try:
        modele = _load_model(pt_file, model_dir)
    except Exception as e:
        print(f"[ERREUR] Chargement echoue : {e}")
        return
        
    modele.eval()
    
    cfg = modele.cfg
    onnx_file = os.path.join(model_dir, "modele.onnx")

    dummy_input = torch.randint(0, cfg.vocab_size, (1, cfg.block_size), dtype=torch.long)
    
    print(f"Exportation ONNX en cours (cela peut prendre du temps)...")
    try:
        torch.onnx.export(
            modele,
            dummy_input,
            onnx_file,
            export_params=True,
            opset_version=14,
            do_constant_folding=True,
            input_names=['input_ids'],
            output_names=['logits'],
            dynamic_axes={
                'input_ids': {0: 'batch_size', 1: 'sequence_length'},
                'logits': {0: 'batch_size', 1: 'sequence_length'}
            }
        )
        print(f"  [OK] Modele exporte avec succes : {onnx_file}")
    except Exception as e:
        print(f"  [ERREUR] Exportation ONNX echouee : {e}")

def exporter_gguf(model_dir):
    """Exporte le modele vers GGUF."""
    print("\n--- Exportation vers GGUF ---")
    fichiers_pt = [
        os.path.join(model_dir, "modele.pt"),
        os.path.join(model_dir, "best_model.pt"),
        os.path.join(model_dir, "checkpoint.pt")
    ]
    pt_file = next((f for f in fichiers_pt if os.path.exists(f)), None)
    
    if not pt_file:
        print(f"[ERREUR] Aucun fichier modele.pt, best_model.pt ou checkpoint.pt trouve dans {model_dir}")
        return

    try:
        import gguf
    except ImportError:
        print("[ERREUR] Le module 'gguf' n'est pas installe. Lance: ./wish repair")
        return

    try:
        modele = _load_model(pt_file, model_dir)
    except Exception as e:
        print(f"[ERREUR] Chargement echoue : {e}")
        return
        
    cfg = modele.cfg
    state_dict = modele.state_dict()
    
    gguf_file = os.path.join(model_dir, "modele.gguf")
    
    mapping = {
        "token_embedding.weight": "token_embd.weight",
        "norm_finale.weight": "output_norm.weight",
        "tete_lm.weight": "output.weight"
    }
    
    for i in range(cfg.n_layer):
        mapping[f"blocs.{i}.attention.wq.weight"] = f"blk.{i}.attn_q.weight"
        mapping[f"blocs.{i}.attention.wk.weight"] = f"blk.{i}.attn_k.weight"
        mapping[f"blocs.{i}.attention.wv.weight"] = f"blk.{i}.attn_v.weight"
        mapping[f"blocs.{i}.attention.proj_sortie.weight"] = f"blk.{i}.attn_output.weight"
        mapping[f"blocs.{i}.ffn.w1.weight"] = f"blk.{i}.ffn_gate.weight"
        mapping[f"blocs.{i}.ffn.w2.weight"] = f"blk.{i}.ffn_up.weight"
        mapping[f"blocs.{i}.ffn.w3.weight"] = f"blk.{i}.ffn_down.weight"
        mapping[f"blocs.{i}.norm1.weight"] = f"blk.{i}.attn_norm.weight"
        mapping[f"blocs.{i}.norm2.weight"] = f"blk.{i}.ffn_norm.weight"

    print(f"Exportation GGUF en cours...")
    
    writer = gguf.GGUFWriter(gguf_file, "llama")
    
    writer.add_name("WishAI-Model")
    writer.add_context_length(cfg.block_size)
    writer.add_embedding_length(cfg.n_embd)
    writer.add_block_count(cfg.n_layer)
    # Dans WishAI, la taille cachee est cfg.n_embd // cfg.n_head ?? Non, dans model.py c'est une valeur qu'on calcule
    # Regardons FeedForward dans model.py:
    # La taille de projection est calculee a la creation de w1
    # On va calculer la taille reelle en regardant la shape de w1
    w1_shape = state_dict["blocs.0.ffn.w1.weight"].shape
    ff_dim = w1_shape[0] # w1 est (ff_dim, n_embd)
    writer.add_feed_forward_length(ff_dim)
    
    writer.add_head_count(cfg.n_head)
    writer.add_head_count_kv(cfg.n_head) # Pas de GQA par defaut dans WishAI
    writer.add_layer_norm_rms_eps(1e-6)
    writer.add_file_type(gguf.LlamaFileType.ALL_F32)

    # Metadonnees du tokenizer BPE (necessaires pour llama.cpp / Ollama)
    tok_local = os.path.join(model_dir, "tokenizer.json")
    tok_sys   = os.path.join(ROOT, "system", "tokenizer.json")
    tok_path  = tok_local if os.path.exists(tok_local) else (tok_sys if os.path.exists(tok_sys) else None)
    if tok_path:
        try:
            with open(tok_path, "r", encoding="utf-8") as tf:
                tok_data = json.load(tf)
            id_to_tok = {int(k): v for k, v in tok_data.get("id_vers_token", {}).items()}
            if not id_to_tok and "token_vers_id" in tok_data:
                id_to_tok = {int(v): k for k, v in tok_data["token_vers_id"].items()}
            tokens = [id_to_tok.get(i, f"<unk_{i}>") for i in range(cfg.vocab_size)]
            specials = {"<|prompt|>", "<|response|>", "<|end|>", "<|pad|>"}
            token_types = [
                gguf.TokenType.CONTROL if t in specials else gguf.TokenType.NORMAL
                for t in tokens
            ]
            writer.add_tokenizer_model("gpt2")
            writer.add_token_list(tokens)
            writer.add_token_types(token_types)
            merges_raw = tok_data.get("merges", [])
            if merges_raw:
                merges = [f"{a} {b}" for a, b in merges_raw if isinstance(a, str) and isinstance(b, str)]
                if merges:
                    writer.add_token_merges(merges)
            t2i = tok_data.get("token_vers_id", {})
            if "<|end|>" in t2i:
                writer.add_eos_token_id(int(t2i["<|end|>"]))
            if "<|pad|>" in t2i:
                writer.add_pad_token_id(int(t2i["<|pad|>"]))
            if tok_path != tok_local:
                shutil.copy2(tok_path, tok_local)
        except Exception as e:
            print(f"  [ATTENTION] Metadonnees tokenizer GGUF ignorees : {e}")

    for name, tensor in state_dict.items():
        if name in mapping:
            gguf_name = mapping[name]
        elif "masque_causal" in name:
            continue
        else:
            continue
            
        tensor_np = tensor.float().detach().numpy() # Force float32
        writer.add_tensor(gguf_name, tensor_np)

    try:
        writer.write_header_to_file()
        writer.write_kv_data_to_file()
        writer.write_tensors_to_file()
        writer.close()
        print(f"  [OK] Modele exporte avec succes : {gguf_file}")
    except Exception as e:
        print(f"  [ERREUR] Exportation GGUF echouee : {e}")

def main():
    if len(sys.argv) < 2:
        print("Usage: ./wish export <nom_du_modele>")
        sys.exit(1)
        
    model_name = sys.argv[1]
    if not nom_modele_valide(model_name):
        print(f"[ERREUR] Nom de modele invalide : {model_name!r}")
        sys.exit(1)
    model_dir = os.path.join(ROOT, "model", model_name)
    
    if not os.path.exists(model_dir):
        print(f"[ERREUR] Le modele '{model_name}' n'existe pas dans le dossier model/")
        sys.exit(1)
        
    print(f"=== Exportation du modele : {model_name} ===")
    exporter_onnx(model_dir)
    exporter_gguf(model_dir)
    print("\nTermine !")

if __name__ == "__main__":
    main()
