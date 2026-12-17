# Changelog

## 1.0.0

Pollen v0 proved the idea. v1 makes it something you can trust with your money.

### One engine

- The rules lived twice, once in Python and once in the dashboard, and the two
  had already drifted (the dashboard had no upgrade call). They now live only
  in `pollen/engine.py`. The dashboard renders the engine's report.
- A full test suite, run on Python 3.10 to 3.14 on every push (3.9 checked locally).

### Honest numbers

- v0 counted half the price of an overlapping seat as a saving. Nobody declared
  or measured that half, so it broke Pollen's own first rule. Savings are now
  split: **firm** (a dormant seat, or a downgrade with a recorded price) and
  **possible** (a seat that is only redundant if you confirm the routing).
  Only firm savings reach the headline.
- Overlap is judged per job. The AI used most owns the job; a tie is left
  undecided instead of going to whichever was listed first.
- A free tool sharing a job with a paid one is no longer called paying twice.
- Every call shows its evidence tier and what would change it.

### Overrides that work

- v0 promised no re-nagging until the revisit date but never read the date, so
  an override silenced a call forever. The date now counts: on the revisit date
  the call comes back, saying why.
- `pollen override` records a decision without hand-editing JSON.

### New

- Feature matching in code: at most one feature, only on a job you do, with a
  heads up when the feature lives in a seat Pollen would cut.
- Weekly memory: `--save` keeps a local snapshot so next week leads with what
  changed.
- `routing` in the stack file lets you decide who owns a job.
- `renews_on` turns a call into a deadline when renewal is under two weeks away.
- New verdicts: REDUNDANT, NO JOB, CHECK UPGRADE.
- `pollen validate` with plain English errors, and a JSON Schema for editors.
- The share card can hide tool names.

### Safer

- The v0 dashboard wrote stack text into the page as HTML, so a stack file from
  someone else could run script in your browser. The page now writes text only,
  and a content security policy blocks all network access.
- Bad input gets a clear message and exit code 2, not a traceback.

### Changed

- `features.yaml` is now `features.json`, so the feed can be read and checked
  with no dependencies.
- `--json` output has a new shape (`spend`, `savings`, `calls`, `routing`,
  `feature`, `changes`).
- `python3 scripts/rebalance.py stack.json` still works.

## 0.1.0

- First release: skill file, rebalance script, dashboard, feature feed.
