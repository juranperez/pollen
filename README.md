# Pollen

**Your AI stack, rebalanced weekly.**

[![CI](https://github.com/juranperez/pollen/actions/workflows/ci.yml/badge.svg)](https://github.com/juranperez/pollen/actions/workflows/ci.yml)
![No dependencies](https://img.shields.io/badge/dependencies-none-5eeabe)
![License: MIT](https://img.shields.io/badge/license-MIT-5eeabe)

Pollen is a free, local-first agent skill that audits how you actually use AI and tells you what to keep, cancel, downgrade or upgrade, which AI should do which recurring job, and whether a new feature is worth it for *your* work.

Most AI dashboards report tokens. Pollen prescribes.

![Example share card](assets/share-card-example.png)

## Install

Paste this into your agent (Muse, Claude, ChatGPT, Gemini, or any agent that can read a skill file):

```text
Install Pollen from https://github.com/juranperez/pollen. Read SKILL.md, interview
me about my AI stack, create my local stack.json, build my dashboard, and give me
this week's rebalance. Do not invent usage or prices I have not given you.
```

Or run it yourself. There is nothing to install beyond Python 3.9 or newer:

```bash
git clone https://github.com/juranperez/pollen && cd pollen
```

```bash
python3 -m pollen report examples/operator.stack.json
```

Open `dashboard.html` to see the example dashboard. Everything runs locally. No account, no server, no telemetry.

## What the output looks like

```text
# Pollen rebalance: founder / operator
Week of 2026-12-17

Known spend: $120/mo across 4 priced subscription(s).
Firm saving: $40/mo (33% of known spend, $480/yr) from dormant and over-tiered seats.

## This week's calls
- ChatGPT: CANCEL CANDIDATE [declared]. $40/mo, barely used (0.5 sessions/wk, last used 16 days ago). Cancel and keep $480/yr.
  What would change this: Using it at least weekly for a job no other AI owns.
- Gemini: OVERLAP [declared]. Hand deep writing to Claude. It still owns research and images; check whether a cheaper tier covers that.
  What would change this: One owner per job, recorded under routing in stack.json.
- Muse: KEEP [declared]. $40/mo, owns life ops, memory and follow-through.
- Claude: KEEP [declared]. $20/mo, owns deep writing and code review. Gemini also claims deep writing, but this is the owner.

## Routing: one job each
- deep writing → Claude (also claimed by Gemini)
- hands-on Mac tasks → ChatGPT (ChatGPT is a CANCEL CANDIDATE, so this job needs a new owner if you drop it)

## New for you
ChatGPT Skydive (OpenAI, launched 2026-12-14). Fits your job: hands-on Mac tasks.
- Heads up: This lives in ChatGPT, which Pollen flagged as CANCEL CANDIDATE. Try it this week before you decide.
```

(Trimmed. Run the command above for the full report.)

## Commands

| Command | What it does |
| --- | --- |
| `python3 -m pollen report stack.json` | This week's calls, routing, and one feature at most |
| `python3 -m pollen report stack.json --json` | The same report for your agent to act on |
| `python3 -m pollen report stack.json --save` | Also remember this run, so next week leads with what changed |
| `python3 -m pollen dashboard stack.json --open` | Write your own single-file dashboard and open it |
| `python3 -m pollen override stack.json Claude --decision "..." --revisit 2027-02-01` | Record that you overruled a call |
| `python3 -m pollen validate stack.json` | Check a stack file and say what to fix |

## What Pollen will and will not count

Pollen splits savings in two and never mixes them.

- **Firm saving** is money you stop paying the moment you act: a paid seat you have not used in two weeks, or a downgrade to a tier whose price is on record. This is the headline number.
- **Possible saving** is a seat that is only redundant if Pollen's routing is right. It is shown on its own line and not counted until you decide.

If two AIs share one job but each still owns something else, there is no honest dollar figure, so Pollen names the handover and claims nothing. If a price is unknown it stays unknown.

## The calls

| Call | When |
| --- | --- |
| KEEP | Used weekly and owns its jobs |
| CANCEL CANDIDATE | Paid, and unused for 14+ days or under 1 session a week |
| DOWNGRADE | Rarely or never hits its limits, and a cheaper tier's price is on record |
| CHECK DOWNGRADE | Same, but no cheaper price on record, so no saving is claimed |
| UPGRADE CANDIDATE | Hits limits often and a higher tier's price is on record, with the break-even |
| CHECK UPGRADE | Hits limits often, no higher price on record |
| REDUNDANT | Every job it claims has another owner |
| OVERLAP | Shares a job; hand it over or pick an owner |
| NO JOB | Paid, with no job assigned |
| PRICE UNKNOWN | No price on record |
| KEEP (YOUR CALL) | You overruled Pollen |

Every call shows its evidence tier and what would change it.

## An override is data, not a debate

Pollen's first real audit found a real downgrade worth over $100/mo. Its first real user heard the call and kept the big tier anyway. So Pollen learned the rule every adviser needs: record the override, count no saving, and do not re-nag until the revisit date. If you overrule a call, Pollen writes down your decision and moves on. When the revisit date arrives, the call comes back once, with the reason.

## What you get every week

1. **Keep / cancel / change**, with the dollar saving and the evidence behind it.
2. **Routing**: each recurring job assigned to one AI, so you stop paying twice for the same job.
3. **New for you**: at most one new feature, only if it fits a job you actually do. Silence is a feature.
4. **What changed** since last week, if you let Pollen remember with `--save`.

## Honest data tiers

Pollen labels every number:

- **Measured**: local logs and prices you entered.
- **Declared**: your role, recurring jobs, tools and plans, from a 3-minute interview.
- **Inferred**: estimates from your weekly check-in, labelled as estimates.

Pollen cannot see cloud usage inside ChatGPT, Claude, Gemini or Muse apps, and it will never pretend it can.

## Privacy

- Local-first: your `stack.json` and its history stay on your machine, and git ignores both.
- The dashboard is one file with a content security policy that blocks all network access. It cannot upload your stack.
- No prompts are collected, ever.
- The share card can hide tool names. Pollen never posts it for you.
- Optional, opt-in archetypes only: anonymised patterns like "designers on Gmail + Figma get most value from X" help the next person. That is the cross-pollination.

## Files

- `SKILL.md`: the skill your agent installs
- `pollen/`: the engine, command line and dashboard template (standard library only)
- `dashboard.html`: the example dashboard, built from `examples/operator.stack.json`
- `features.json`: curated feed of new AI features, matched to your profile
- `archetypes.json`: starter profiles by role
- `examples/`: example stacks to copy
- `schema/stack.schema.json`: JSON Schema for editor autocomplete
- `tests/`: `python3 -m unittest`

## Contributing

The feature feed is the community engine. When a new AI feature drops, open a pull request adding it to `features.json` with who it helps, what it costs, and the break-even. Pollen only surfaces it to people it actually fits. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT. Give it away, fork it, make it yours.
