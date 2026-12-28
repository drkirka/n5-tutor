# N5 Tutor Lab

A small local tool for people who study Japanese in English. It runs on a personal computer.

**Study question**
Does a short grammar note help the same language model give a correct explanation?

## Background and credit

This is a personal follow-up to the [joint university project](https://github.com/IuzvaValeria/Language-Learning-Assistant/tree/c88f95e5b0245ba84d5d5a77395a4c97b2116e09) by [Irina](https://github.com/drkirka) and [Valeria](https://github.com/IuzvaValeria).
The original project used LoRA. This method trains a small set of extra model weights.

The original history shows contributions from both authors. Examples include
[the interface and model loading](https://github.com/IuzvaValeria/Language-Learning-Assistant/commit/8df67b4281f134af9116d131b114a59dc06bbff9) by drkirka and
[data preparation](https://github.com/IuzvaValeria/Language-Learning-Assistant/commit/5ffb565aa824b4b69755289cc39db77a16d1a22e) by IuzvaValeria.

This follow-up uses a separate Python application and new evaluation scripts.
It does not include the shared code, training data or adapter weights.
An AI assistant helped prepare this starter code, the draft study items and the first review labels.
The labels still need a Japanese speaker's review.

## Run locally

Use Python 3.10 or later. These scripts use the Python standard library.
[Ollama](https://ollama.com/) runs the models locally. The Words and Grammar tabs can work alone.

1. Open a terminal in this folder.
2. Run the offline tests.

```powershell
python -m unittest discover -s tests -v
```

3. Open Ollama.
4. Check your installed models.

```powershell
ollama list
```

5. Download each missing model. Skip models you already have.

```powershell
ollama pull hf.co/pfnet/plamo-3-translate-2b-GGUF:Q4_K_M
ollama pull qwen3:4b-instruct
```

6. Start the application.

```powershell
python N5_local.py
```

The browser opens [the local page](http://127.0.0.1:8000/). Use `--port 8010` if port 8000 is in use. Press Ctrl+C to stop the server. Keep it on your own computer.

| Tab | What runs | Scope |
|---|---|---|
| Translate | [PLaMo 3 Translate 2B](https://huggingface.co/pfnet/plamo-3-translate-2b-GGUF) | One short sentence in English or Japanese. A few rules flag possible missing details. The app preserves the original output. |
| Words | 46 local entries | A lookup can give several meanings. Try あめ. |
| Grammar | 8 local notes | Choose a topic to read an explanation and examples. |
| Practice | [Qwen3 4B Instruct](https://ollama.com/library/qwen3:4b-instruct) | One experimental question. The tool does not grade the learner. |

No new training is required. The model weights stay with Ollama. The tool does not certify that every sentence meets the JLPT N5 level.

## Pilot results

The pilot used the same 60 short translations for each model. There were 30 sentence pairs. Each pair changed one detail. Each request started without chat history. Each model used its own prompt format.

| Setup | Accepted | Minor issue | Needs a fix | Median time | Model memory |
|---|---:|---:|---:|---:|---:|
| PLaMo 3 Translate 2B Q4_K_M | 56 | 3 | 1 | 82 ms | 1,737 MiB |
| Qwen3 4B Instruct | 40 | 7 | 13 | 124.5 ms | 2,738 MiB |

The test ran on an RTX 5060 with 8 GB of memory. Each time excludes the first warm-up request.
Ollama reported model memory. This number does not predict training memory use.

PLaMo omitted the age distinction in 兄. Qwen translated 机 as “machine” twice.
Qwen also answered 12 tutor prompts. Eight answers needed a fix. Three hit the output limit. Two cases belong to both groups.

The reviewer could see the model names. Treat these labels as exploratory. The app's warning rules were added after this run.
The pilot measures the original outputs only. It cannot establish the effect of LoRA or the accuracy of the app on new questions.
The earlier team's score used a different test and a different scoring rule.

Run this command to count the stored labels. It does not call a model.

```powershell
python pilot.py
```

Run the next command to repeat the original model comparison. It needs both models. It generates 132 replies for review. It also makes two warm-up requests. It also unloads each test model after use.

```powershell
python N5_compare.py --full
```

## Next experiment

Keep Qwen and its settings fixed. Change only the grammar note.
A person assigns each question to a topic in advance. The experiment tests the value of the note. Automatic topic selection is outside its scope.

1. Run the development set.

```powershell
python card_study.py
```

2. Open the review page at the path printed in the terminal.
3. Grade both replies to each question. The page hides the conditions and varies their display order.
4. Save the ratings before you reveal the conditions.
5. Check uncertain cases with a person who knows Japanese.
6. Read [the study rules](study/PLAN.md) before the final test.

The app uses English. The local review pages use Russian labels. The project keeps new runs outside Git by default.
