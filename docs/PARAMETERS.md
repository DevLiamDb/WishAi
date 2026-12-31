<div align="right">

🇬🇧 English | [🇫🇷 Français](fr/PARAMETERS.md)

</div>

# 🔧 WishAI Parameters — Expert Guide

This page explains every setting in the Expert configuration.
Come back here whenever you have a question about a specific setting.

---

## batch_size & grad_accum_steps — Gradient Accumulation

At each step, the AI learns on a "batch" of examples simultaneously.
`batch_size` = size of the batch loaded into VRAM at once.
To avoid `CUDA Out of Memory` errors, we use **Gradient Accumulation**.

**How it works:**
With `batch_size = 4` and `grad_accum_steps = 4`:
The AI reads 4 batches of 4 examples, accumulates the errors, and does a single update.
**Effective batch = 16** — without blowing up VRAM.

**Recommended configurations:**

| Config | batch_size | grad_accum | Effective | Profile |
|--------|-----------|------------|-----------|---------|
| Light | 4 | 2 | 8 | CPU / < 4 GB VRAM |
| Standard | 4 | 4 | 16 | 6–8 GB VRAM |
| Large model | 4 | 8 | 32 | 12+ GB VRAM |

> **Golden rule:** keep `batch_size` low (4), increase `grad_accum_steps` for more stability.

---

## block_size — The Context Window

Number of tokens the AI can read simultaneously to predict the next one. It is its short-term memory.

| block_size | ≈ words of context | Usage |
|---|---|---|
| 64 | ~45 words | Very fast, very short sentences |
| 128 | ~90 words | Prototyping |
| 256 | ~180 words ← | **Good balance** |
| 512 | ~360 words | Full paragraphs |
| 1024 | ~730 words | Long texts, slow |

> With BPE, 1 token ≈ 0.7 word in English, ≈ 0.6 word in French.

---

## n_embd — Internal Richness

Each token is represented by a vector of `n_embd` numbers.
The larger it is, the more nuance the AI captures, but the more memory it costs.

| Size | n_embd |
|---|---|
| NANO | 128 |
| SMALL | 256 |
| MINI | 384 |
| MEDIUM | 512 |
| LARGE | 768 |

> **Constraint:** `n_embd` must be divisible by `2 × n_head` (each head gets a whole, even number of values).
> Example: n_embd=512 → valid n_head values: 1, 2, 4, **8**, 16, 32
>
> For a [GGUF export in Int4 or Int8](EXPORT.md), `n_embd` must also be a multiple of 32.

---

## n_head — Attention Heads

The attention mechanism is split into `n_head` parallel heads.
Each head learns to spot a different type of relationship in the text.

**What heads learn (in practice):**
- Subjects and verbs
- Pronouns and references (he, she, it...)
- Negations and nuances
- Syntactic relationships
- The AI decides itself — we don't control this

**Rule:** `n_embd` must be divisible by `2 × n_head`.

---

## n_layer — Network Depth

Number of stacked Transformer blocks. Each layer refines the understanding.

| n_layer | Speed | Matching size |
|---|---|---|
| 4 | ⚡ Very fast | NANO |
| 6 | ⚡ Fast | SMALL |
| 10 | 🔄 Medium | MINI |
| 12 | 🐢 Slow | MEDIUM |
| 16 | 🐢 Very slow | LARGE |

---

## dropout — Protection Against Overfitting

At each step, `dropout × 100` % of connections are randomly disabled.
This forces the AI to generalise instead of memorizing.

| dropout | Effect | When to use it |
|---|---|---|
| 0.0 | Off | Very large texts |
| 0.1 | Light | NANO size |
| 0.15 | Moderate | SMALL and MINI sizes |
| 0.2 | Marked | MEDIUM and LARGE sizes |
| 0.3 and more | Strong | Little text, risk of overfitting |

---

## learning_rate — Learning Speed

Controls the size of the "step" at each parameter update.

| Value | Use |
|---|---|
| `1e-3` = 0.001 | Often unstable, avoid |
| `3e-4` = 0.0003 | **Value of sizes NANO to MEDIUM** |
| `1e-4` = 0.0001 | LARGE size and fine-tuning (SFT) |

**Symptom of a LR too high:** `train_loss` goes back up or becomes NaN.
**Symptom of a LR too low:** very slow convergence, early plateau.

> WishAI uses a **cosine scheduler**: a short warm-up, then a smooth decay down to `learning_rate × 0.1`.

---

## eval_interval & eval_iters — Measurement Frequency

`eval_interval`: every N steps, calculate the `val_loss`.
`eval_iters`: number of batches used to estimate val_loss.

| eval_interval | eval_iters | Effect |
|---|---|---|
| 100 | 50 | Very reactive dashboard, ~5% slower |
| 500 | 100 | **Good balance** |
| 1000 | 200 | Fast training, less detailed curve |

---

## Understanding val_loss and train_loss

**train_loss** — error on training data. Should go down.
**val_loss** — error on never-seen data. This is the real performance measure.

| Situation | Interpretation | Action |
|---|---|---|
| Both going down | ✅ Normal learning | Keep going |
| train_loss ↓, val_loss ↑ | ⚠️ Overfitting | Increase dropout, add data |
| Both stagnating | 🔄 Convergence | Stop it. Only the automatic mode of `python go.py` and fine-tuning with an automatic step count stop by themselves |
| val_loss → NaN | 🚨 LR too large | Divide learning_rate by 3 |

---

## Perplexity — Reading the Results

`perplexity = e^(val_loss)`

It means "between how many words the AI hesitates" at each prediction.

| val_loss | Perplexity | What it means |
|---|---|---|
| > 5.0 | > 148 | Learning the basics |
| 3.0 – 5.0 | 20 – 148 | Making progress |
| 2.0 – 3.0 | 7 – 20 | The text starts to make sense |
| < 2.0 | < 7 | Clear sentences on simple texts |

> Only compare these values between models with the same tokenizer and the same kind of texts. They cannot be compared with GPT-2 or other projects.

---

## Overfitting — The Silent Enemy

Overfitting = the AI memorizes data instead of understanding language.

**Symptoms:**
- `train_loss` very low, `val_loss` rising
- Generated text repeats training sentences word for word

**Solutions (by effectiveness):**
1. Add more training data
2. Increase `dropout` (e.g. 0.2 → 0.3)
3. Reduce model size (`n_layer` or `n_embd`)
4. Stop training early. WishAI does this by itself only in the automatic mode of `python go.py` and in fine-tuning with an automatic step count

---

## Checkpoints — Never Lose Your Work

A checkpoint is a full save (weights + optimizer + current step).

WishAI writes one every `checkpoint_interval` steps (500 by default) and **at least every 5 minutes**: a power cut never costs more than 5 minutes.

**If your PC shuts down or you stop the training:** resume it from the app's home screen, or with `.\wishai.bat resume <name>`.

---

## Recommended Presets

| Preset | n_embd | n_head | n_layer | block_size | dropout | Parameters | Recommended graphics card |
|--------|--------|--------|---------|------------|---------|------------|---------------------------|
| 🐢 NANO | 128 | 4 | 4 | 256 | 0.1 | ~2M | None, or less than 4 GB |
| 🚀 SMALL | 256 | 4 | 6 | 256 | 0.15 | ~7M | 4 to 6 GB |
| ⚡ MINI *(default)* | 384 | 6 | 10 | 256 | 0.15 | ~21M | 4 to 8 GB |
| ⚡ MEDIUM | 512 | 8 | 12 | 256 | 0.2 | ~43M | 6 to 8 GB |
| 🧠 LARGE | 768 | 12 | 16 | 512 | 0.2 | ~119M | 12 GB or more |

Parameters are counted with a 4,000-token vocabulary. In the app, sizes NANO to MEDIUM are called Very small, Small, Normal and Large.

---

## The app's Advanced mode

In **New AI**, the **Advanced** mode accepts any value within these limits. The app then tells you whether your PC can train it.

| Setting | Minimum | Maximum |
|---|---|---|
| Layers (`n_layer`) | 1 | 48 |
| Width (`n_embd`) | 64 | 2048 |
| Heads (`n_head`) | 1 | 32 |
| Context (`block_size`) | 32 | 2048 |
| `batch_size` | 1 | 128 |
| `grad_accum_steps` | 1 | 64 |
| `dropout` | 0 | 0.5 |
| `learning_rate` | 0.000001 | 0.01 |

You also choose how many times the AI reads your texts: 1, 2, 3, 5 or 10.
