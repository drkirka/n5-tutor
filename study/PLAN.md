# Test the grammar notes

## Main question

Does a preselected note reduce the number of incorrect explanations?
The baseline is Qwen with the standard instruction only. A baseline is the result we compare against.

## Setup

- **Development** uses 16 questions. Use these to find problems and improve the cards.
- **Final check** uses 24 separate questions. Leave these aside until you fix the design. Both sets cover the same eight topics.
- Each question gets two replies. Both use the same Qwen model, settings and question. Only one request includes a note.
- The script balances which condition runs first. It sends each request without previous chat messages.
- The reference check stays outside the model input. The reviewer sees it on demand.
- The two sets are draft materials from the same source. They do not form an independent external benchmark.

## Score each answer

| Label on the review page | Rule |
|---|---|
| Верно | All required facts are correct. The reply answers the question. |
| Смысл верен, есть замечания | The facts are sound. Style or clarity needs work. |
| Ошибка смысла / задания | A claim is wrong, a required point is missing, or a requested reading is wrong. |
| Нужно проверить | The reviewer needs a second opinion. Keep this count separate. |

Check the rule, the readings and the examples. Mark a wrong extra claim even if the first sentence is correct.
Record cut-off replies separately. A short reply can still answer the full question.

## Make the decision

1. Save all ratings before you reveal which condition used the note.
2. Count the replies that need a fix in each condition.
3. Count pairs where the note removed an error.
4. Count pairs where the note introduced an error.
5. List unresolved questions. Do not count them as correct.
6. Review serious errors with a Japanese speaker. Use a written card where generation remains unreliable.
7. Save the chosen prompts, cards and test rules in a Git commit.
8. Run the final set once. Use the same scoring rules.

```powershell
python card_study.py --questions study/final.tsv
```

The script saves the model digest, request settings, questions, notes and responses in a local folder.
The review page shows the median response time. Save the ratings file from the page before closing it.
A lower error count supports the note for these questions only. Report ties or a worse result as well.
After you change the design in response to a final result, use new questions for the next final check.

## Optional training experiment

First collect a group of similar mistakes from development data.
Use training examples that do not repeat the test questions or their close variants.
Keep each family of examples in a single split.
Train one small LoRA adapter on the matching base model.
Compare the same base with and without that adapter. Hold the prompt, decoding settings, precision and test inputs fixed.
The old joint adapter is for a different base model. The two Ollama models here do not load it.
