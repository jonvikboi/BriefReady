# Evaluation plan

The [100 synthetic inputs](../evals/synthetic.jsonl) are generated from 10 scenario families and 10 contexts. All labels are AI-generated and pending independent review. No consented human data is included. The first 80 are development cases. The last 20 are a context holdout with shared templates, so they are weak evidence of generalisation. Keep them out of tuning. Use a new, independently labelled set for release decisions.

Run `python -m evals.run` for the deterministic development run. Add `--heldout` only after freezing decisions. With explicit authorisation for provider use and a configured Groq key, `python -m evals.run --live --limit 5` runs up to five unseen examples. One response at temperature zero feeds both direct scoring and evidence validation plus deterministic extraction. Both arms use the same input and token count. Live runs pause between cases, stop on error and resume by model, split and successful ID. Change the result namespace after changing rules or prompts. No network calls occur in local mode.

Score unique confirmed titles per request using case folding and collapsed whitespace, preserving numbers, negations and units. An unmatched prediction is an unsupported confirmation. An unmatched label is a miss. Precision is matched over predicted and recall is matched over labelled. Evidence validity checks exact quote containment and title containment. That check cannot establish meaning. Inspect negation, repeated spans, conditions and conflicts separately. The report includes attempts, failures, shared tokens and median wall time. The rules baseline has zero model tokens. Development cases exposed a false positive for a portfolio mentioned only as background, which was corrected before re-running. Results are regression checks, not claims of 95% real-world precision.

## Ten-person pilot

Recruit ten consenting freelancer/client pairs or ten freelancers with the same scripted client. Assign participants 1–5 to ordinary messaging first and 6–10 to BriefReady first. Use two matched briefs with the same number of ambiguities, one exclusion, an unpriced extra and a budget conflict. Alternate which brief uses which tool. Give everyone the same instructions, practice and stopping rule. Start the clarification timer at first reading and stop at an independently checked scope. Time client review separately from first rendered choice to submission. Record abandonment. Have a blinded reviewer count missed decisions, unsupported additions and corrections using the frozen answer key. Collect satisfaction from 1 to 5 and an optional comment. Collect no real client material. Allow withdrawal and delete identifiable records after scoring.

Report paired median time reduction, completion by condition, corrections, omissions, satisfaction and median client duration. Targets are 95% confirmed precision, client review under three minutes and 50% less clarification time.

| Measure | Ordinary messaging | BriefReady |
|---|---|---|
| Completion | | |
| Clarification duration | | |
| Review duration | | |
| Corrections | | |
| Missed decisions | | |
| Satisfaction | | |

No participant trial has taken place.
