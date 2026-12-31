# Coaching Focus Demo

**Live demo:** https://muzammil-73.github.io/coaching-focus-demo/

Helps a customer-service coach decide **which one skill to coach each rep on next**, and shows why.
A second view compares an automatic scorer with the coach, so you can see whether the scorer can be trusted.

> **Status:** working demo. The company, reps, chats and coach scores are made up. The built-in scorer is a simple
> set of rules (**not an AI**).

## Open the demo

Open the [live demo](https://muzammil-73.github.io/coaching-focus-demo/), or download this folder and double-click
`docs/index.html`. It is one file and works offline.

## What you will see

- **Next coaching step.** Each of 6 reps gets one skill to work on, the reason in plain words, the lines behind it, and a
  question to start the conversation. Switch between the coach's scores and the scorer's to see if the answer changes.
- **Can you trust the scorer?** How many reps would get a different next step, how often the scorer agrees with the coach
  on each skill, and every disagreement side by side. Mark each one "scorer right", "coach right" or "rubric unclear".
  Your marks stay on the page and are never stored or sent.
- **What the scores mean.** The three skills, the scale and the rules.

In the scorer list there are also seven copies that are **broken on purpose**, such as one that gives Empathy credit
for any "sorry". Pick one to see how its mistakes would send your coaching in the wrong direction.

## The three skills

| Skill | The question | Example |
|---|---|---|
| Acknowledgement | Did the rep respond to what the customer actually said? | "Two $64 payments for one set of curtains, I can see both of them here." |
| Empathy | Did the rep recognize how this feels, or what trouble it caused? | "Two Mondays spent waiting in for nothing would make me furious too." |
| Ownership | Did the rep show they were willing to take this on? | "I'll check on it tomorrow morning and write to you either way." |

Empathy is about the customer's experience. Ownership is about the rep's commitment. "The courier will contact you
within two days" is neither: it is only a next step.

Each skill in each chat is scored Demonstrated, Partly or Not observed. These are **provisional sample anchors**.

## How the next step is chosen

1. Fewer than 3 scored chats: no recommendation, because that is too little to see a pattern.
2. A skill is strong if it was never Not observed and was Demonstrated in at least 3 of every 4 chats. If all three are
   strong: maintain strengths, with the weakest offered as a stretch.
3. Otherwise, the skill with the biggest gap. Each Not observed adds 2 and each Partly adds 1.
4. Ties: the skill that was Not observed more often. If that is equal too, the fixed order Acknowledgement, Empathy, Ownership.

The conversation starters are fixed templates with the rep, the chat and the line filled in.

## Run it

Needs Python 3.9 or newer.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python src/build_demo.py        # writes docs/index.html
python -m pytest tests -q       # the tests
```

To change a chat or a score, edit `data/chats/` or `data/coach_scores.json`, then run `python src/validate_data.py` and
build again. Evidence must be copied exactly from the rep's message. Some tests describe the sample data (for example,
that Farid's next step is Empathy), so they may need updating if you change those scores.

## How it works

```
chats --> coach's scores ----+--> rules --> next step per rep --+--> one HTML page
  |                          |                                  |
  |                          +--> comparison (calibration) -----+
  |                          |                                  |
  +-----> scorer's scores ---+--> same rules --> next step -----+
```

The scorer gets only the messages. It never sees the coach's scores. All the work happens in Python; the page only displays it.

## Use another scorer's results

```bash
python src/build_demo.py --export-chats chats.json          # the chats, without scores
python src/validate_data.py my_scores.json                  # check the results
python src/build_demo.py --scorer-file my_scores.json --out my_demo.html
```

The format is in `schemas/scores.schema.json`, with a full example in `examples/scorer_results_example.json`. One entry looks like this:

```json
{
  "chat_id": "c01",
  "acknowledgement": { "score": "Demonstrated", "evidence": "I can see both of them here.", "reason": "Confirms the problem." },
  "empathy": { "score": "Partly", "evidence": "it came from our side", "reason": "Accepts fault in general terms." },
  "ownership": { "score": "Not observed", "evidence": null, "reason": "No offer to help." }
}
```

When a skill is Not observed and there is no line to quote, use `null`. The page then says "No matching line found in this chat".
Leave out any chat the scorer did not score. A file is refused if it has an unknown chat, a missing skill, or an evidence
line the rep never wrote.

## How the demo itself is tested

- **Rules:** every edge case, including ties, all skills strong, and too few chats.
- **Broken scorers:** all seven must show up in the comparison, in the right skill and direction, and must change at least one rep's next step.
- **Broken files:** every file in `data/bad_chats` and `data/bad_scores` must be refused for the right reason.
- **The page:** it builds, matches the committed copy, and contains nothing that uses the network or stores data.

The tests do not click through the page. That was checked by hand in one Chromium-based browser.

## What I assumed / What I did not verify

**Assumed**

- The rubric, the scale, the conversations and the coach scores are my own samples. They are not any company's real data.
- One Not observed counts as much as two Partly. Three chats are enough to suggest a step. Both are judgement calls.
- The tie-break order is the order the skills are usually needed in a chat. Another order would be just as defensible.
- All chats count equally, whether the customer was furious or only curious.
- Four scores are marked as close calls, where another coach could reasonably disagree.

**Not verified**

- Agreement between the stand-in and the sample scores proves nothing about any real scorer. I wrote the chats, the coach
  scores and the stand-in's rules, so the numbers only show that the comparison works.
- The scorer is not an AI. It matches words and phrases, and does not understand the chats.
- No coach or instructional designer has reviewed the rubric or the scores, and only one set of coach scores exists. Real
  calibration would start by checking whether two coaches agree with each other.
- Nobody has tested whether following these recommendations improves anyone's service.
- 24 chats is a small sample. One changed score moves a skill's agreement by about 4 points.
- The scorer file format has not been tried with a real product's output.
- Windows, Safari and Firefox are untested.

## Project layout

```
data/chats/                  24 made-up chats, one file each
data/coach_scores.json       the sample coach's scores
data/rubric.json             the skills and the scale, in plain words
data/conversation_starters.json   the fixed templates
data/bad_*/                  broken files the loader must refuse
examples/                    a full scorer results file to copy
schemas/                     JSON schemas for chats and scores
src/                         rules, comparison, stand-in scorer, loader, page builder
tests/                       the demo's own tests
docs/index.html              the finished page
.github/workflows/           tests, data checks and page build on every push
```

## License

MIT
