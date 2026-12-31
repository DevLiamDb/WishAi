<div align="right">

🇬🇧 English | [🇫🇷 Français](fr/SFT.md)

</div>

# 🎓 Fine-tuning (SFT)

A new AI only continues texts. **Fine-tuning** shows it examples, usually questions and answers, so that it learns to reply. It creates a new AI: the starting one is not modified. The app does not offer to fine-tune an already fine-tuned AI.

## Start a fine-tuning

- **In the app**: open **Fine-tune**, pick the starting AI and the examples (provided, imported or written in the page), then start. The dashboard follows the training, with trial answers.
- **In one command**: `.\wishai.bat sft my-ai --data english_basics.json` ([details](CLI.md#c-sft)).
- **Guided in the terminal**: `wish sft`.

The result goes to `model/<name>/` (`<base>-sft` by default).

## Example files

A `.json` file containing a list of questions and answers:

```json
[
  {"prompt": "What color is the sky?", "response": "The sky is blue."},
  {"prompt": "Say hello.", "response": "Hello!"}
]
```

The names `instruction` / `output`, `question` / `answer` and `input` / `output` are accepted too.

A file without questions also works: a list of texts in `.json`, or a `.txt` with texts separated by a blank line. The AI then learns that writing style, not how to answer.

Fine-tune in the language your AI has read. The files in [`examples/`](../examples/) `english_basics.json` and `stories.json` are in English.

## Automatic settings

- **Steps**: about 8 passes over the examples, between 100 and 2,000.
- **Batch**: 16 or 8 if your graphics card allows it comfortably, otherwise 4.
- **Learning rate**: `1e-4`.
- **Stop**: with an automatic number of steps, fine-tuning stops when `val_loss` stops improving for 5 evaluations, after the smaller of 200 steps and a quarter of the planned steps.

## During and after

- Memory and temperature protections are the same as during training, except that a critical stop does not restart by itself: resume it from the home screen or with `.\wishai.bat resume <name>`.
- An interrupted fine-tuning can be resumed from the home screen, or with `.\wishai.bat resume <name>`.
- At the end, the AI keeps its best moment. If the end differs, you choose: the best moment, the end, or both.

## How it works

- Special tokens (`<|prompt|>`, `<|response|>`, `<|end|>`, `<|pad|>`) are added to the vocabulary. The weights already learned are kept.
- Questions and answers: each example is read on its own and the loss only counts on the answer. An example longer than the context is cut, or skipped if the question fills it by itself.
- Plain text: it is split into blocks of the context size, without the question and answer tokens, and the loss counts on all the text.

No DPO or RLHF: SFT only.

## Export the fine-tuned AI

See the [export guide](EXPORT.md), which also gives the format other tools must use.
