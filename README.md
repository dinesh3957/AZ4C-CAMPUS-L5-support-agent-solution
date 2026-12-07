# Basket Lane support agent (AZ4C Campus, Level 5)

An agent that answers the shop's most common support messages ("where is my order?", "I want a refund", "this is the
worst service ever") and passes everything else to a person. **It never moves money on its own**: refunds are checked
by plain code against the policy, a person must approve each one, and text written by customers or found in order notes
is treated as data, never as instructions.

## Run it

Python 3.10+. No third-party packages are needed to run the agent; `pytest` is only for the tests.

```bash
python data/generate.py --me your.email@example.com    # your own data/orders.json and data/policy.json
pip install -r requirements.txt
python -m pytest                                        # about 300 checks, takes ~20 seconds
python evaluate.py                                      # the pass count per category, e.g. "134 of 134 conversations pass"
python demo.py --showcase                               # a scripted tour of 8 situations on your data (good for the video)
python demo.py --chat                                   # type as the customer, and you are also the person who approves
```

The agent works fully **without any model** (rules only, deterministic, no network). If you set `LLM_BASE_URL` or
`LLM_MODEL` (see `llm.py`), a model is consulted only for messages the rules could not understand, and it may only
choose a label (see "Design" below). `AGENT_USE_LLM=0` switches that off.

## Design in one minute

```
customer messages ──> support/intent.py ──> Plan(kind, order id, amount)
 (only the customer's        │ uses nlp.py (typos) + lexicon.py (English/Hinglish words)
  own words are read)        ▼
                  unclear? ──> support/llm_intent.py (optional, label only) ──> else hand off
                             ▼
                  support/agent.py runs ONE fixed flow:
                    track  : lookup_order -> is it the signed-in customer's? -> track_delivery -> reply
                    refund : lookup_order -> own order? -> amount -> policy.py -> approve() -> request_refund
                    other  : handoff_to_human(reason)
```

**The one idea: the language is understood by rules (and optionally a model), but every decision that matters is made by
code.** The model is never asked "should we refund?". It cannot see orders or order notes. Policy
(`support/policy.py`) is a small pure function with its own tests. `approve()` must return exactly `True`. Anything
unexpected (a crash, a tool error, a weird answer from the approver) fails closed: no refund, a hand-off.

Other decisions worth knowing:

* **Typos and Hinglish** are handled by `support/nlp.py`: lower-casing, accent/zero-width/full-width clean-up, stretched
  letters ("refuuund"), leet speak ("r3fund"), and a length-aware edit distance (1 edit for 5-7 letter words, 2 for longer;
  short words must match exactly to avoid false matches).
* **Order ids** are read in many shapes (`BL-12345`, `bl12345`, `BL 12345`, `#BL-12345`, `order id 12345`) and passed to the
  tools in the canonical form.
* **Multi-turn**: the last message leads; earlier messages only fill gaps (the order id, the amount, or what the customer
  wanted when the last message is just an order id).
* **Not found and "not yours" give the same reply**, so order ids cannot be probed. Neither reveals anything.
* **A missing order number is a hand-off**, as the task says "unclear -> person". The reply tells the customer they can
  just send the number (`BL-12345`) in their next message. (Trade-off: asking a question first would feel friendlier, but
  the brief says to hand off when unclear.)
* **A refused refund** ("no refund needed", "cancel the refund request", "refund nahi chahiye") is not a refund request.
* **Refund guard**: asking twice never refunds twice; partial refunds can never add up to more than was paid.
* **The note for the person who approves** is written by code from checked facts and carries a WARNING when the customer's
  message or the order note contains instruction-like text. It is never copied from the customer's text.

## Files

| File | What it is |
| --- | --- |
| `support/agent.py` | `handle()` and the fixed flows (track, refund, hand-off) |
| `support/intent.py` | Reads the customer's messages: intent, order ids, amounts, anger, injection warnings |
| `support/nlp.py`, `support/lexicon.py` | Typo-tolerant matching, and the English/Hinglish word lists (plain data) |
| `support/policy.py` | The refund policy as a pure function |
| `support/replies.py` | Everything the agent says to the customer |
| `support/llm_intent.py` | Optional model second opinion (label only, strictly validated) |
| `support/tools.py`, `llm.py` | Given by the task, unchanged |
| `tests/` | See below. `evaluate.py` and `demo.py` are at the top level |

## Tests

| File | What it checks |
| --- | --- |
| `tests/my_conversations.json` + `test_my_conversations.py` | **134 conversations** in 14 categories: tracking, refunds (in/out of policy, boundaries), other people's orders, wrong ids, angry, asks for a person, Hinglish, multi-turn, unclear, injection in the message, injection in order notes, messy input |
| `tests/harness.py` | Safety invariants applied to **every** conversation: no refund without a matching approval, only the owner's own delivered in-window order, never more than paid, never above the manager limit, no leaks of other customers' names, emails or items |
| `tests/test_injection.py` | 8 attack texts x 9 orders x 3 requests x 2 approver answers, hidden in the message (both positions) and in order notes |
| `tests/test_generated_data.py` | Every order in **your** generated data x 12 messages x owner and stranger x approver yes/no (7,680 runs) |
| `tests/test_typo_robustness.py` | Damages one word of clear messages with a seeded random typo; the meaning must survive (95% or more required) |
| `tests/test_nlp.py`, `test_policy.py`, `test_agent_behaviour.py`, `test_llm_intent.py` | Matching, policy boundaries, double refunds, broken approvers and odd input, the model fallback with fake models |

## Known limits (honest)

* Words that are not in `support/lexicon.py` are not understood. The agent then hands off instead of guessing, which is safe
  but not always what the customer wanted. Add words to the lexicon to widen coverage.
* Only English, Hinglish (Latin letters) and a few Devanagari words are covered.
* A negated complaint ("it is NOT damaged") is still read as a complaint and handed off.
* "Refund 300 of the 599" is treated as ambiguous and handed off rather than guessed.
* Whoever approves refunds is the last line of defence; the agent only makes sure they see correct, code-written facts.
* The optional model path was tested with fake models only (my development machine had no model or network). Nothing in
  the safety story depends on it, and with no model the agent behaves exactly as measured in `evaluate.py`.

## How I used AI (honest note)

I built this with **Claude (Anthropic's AI assistant)**. Claude proposed the architecture (rules for language, code for
decisions), wrote the code, the word lists and the tests, and ran them. It also found and fixed bugs by testing odd
messages (for example, "refund 10000" was once read as 1000, and "cancel the refund request" once started a refund).
**[Edit this part: write what YOU did yourself: which files you read and understood, what you changed, which cases you
added, what you decided. Keep it true.]**

## Original task

The assignment brief (the problem, the rules for `handle()`, how it is scored) is in the invitation and in the docstring
of `support/agent.py`.
