# Pollen

**Your AI stack, rebalanced weekly.**

Pollen is a free, local-first agent skill that audits how you actually use AI and tells you what to keep, cancel, downgrade or upgrade, which AI should do which recurring job, and whether a new feature is worth it for *your* work.

Most AI dashboards report tokens. Pollen prescribes.

![Example share card](assets/share-card-example.png)

## Install

Paste this into your agent (Muse, Claude, ChatGPT, Gemini, or any agent that can read a skill file):

```text
Install Pollen from this repo. Read SKILL.md, interview me about my AI stack,
create my local stack.json, build my dashboard, and give me this week's rebalance.
Do not invent usage or prices I have not given you.
```

Or run the report yourself, no agent needed:

```bash
python3 scripts/rebalance.py examples/operator.stack.json
```

Open `dashboard.html` in a browser to see the visual version and generate a share card. Everything runs locally. No account, no server, no telemetry.

## What the output looks like

```text
Known spend: $120/mo across 4 priced subscription(s).
Estimated saving on the table (overlap, dormant, over-tiered): $50/mo (42% of known spend, $600/yr).

## This week's calls
- Muse: KEEP — $40/mo, owns life ops, memory, follow-through with no overlap.
- Claude: OVERLAP — shares job(s) deep writing with Gemini. Give each job one owner; downgrade the loser.
- Gemini: OVERLAP — shares job(s) deep writing with Claude. Give each job one owner; downgrade the loser.
- ChatGPT: CANCEL CANDIDATE — paid $40/mo, barely used. Saving if cancelled: $480/yr.

## Routing: one job each
- deep writing → Claude (also claimed by Gemini — pick one)
```

Add `--json` for machine-readable output your agent can act on.

## An override is data, not a debate

Pollen's first real audit found a real downgrade worth over $100/mo. Its first real user heard the call and kept the big tier anyway. So Pollen learned the rule every adviser needs: record the override, count no saving, and do not re-nag until the revisit date. If you overrule a call, Pollen writes down your decision and moves on.

## What you get every week

1. **Keep / cancel / change** — with the dollar saving and the evidence behind it.
2. **Routing** — each recurring job assigned to one AI, so you stop paying twice for the same job.
3. **New for you** — at most one new feature, only if it breaks even for your role. Silence is a feature.

## Honest data tiers

Pollen labels every number:

- **Measured** — local logs and prices you entered.
- **Declared** — your role, recurring jobs, tools and plans, from a 3-minute interview.
- **Inferred** — estimates from your weekly check-in, labelled as estimates.

Pollen cannot see cloud usage inside ChatGPT, Claude, Gemini or Muse apps, and it will never pretend it can.

## Privacy

- Local-first: your `stack.json` stays on your machine.
- No prompts are collected, ever.
- Optional, opt-in archetypes only: anonymised patterns like "designers on Gmail + Figma get most value from X" help the next person. That is the cross-pollination.

## Files

- `SKILL.md` — the skill your agent installs
- `dashboard.html` — single-file local dashboard and share-card generator
- `scripts/rebalance.py` — command-line weekly report
- `features.yaml` — curated feed of new AI features, matched to your profile
- `archetypes.json` — starter profiles by role
- `examples/` — example stacks to copy

## Contributing

The feature feed is the community engine. When a new AI feature drops, open a pull request adding it to `features.yaml` with who it helps, what it costs, and the break-even. Pollen only surfaces it to people it actually fits.

## License

MIT. Give it away, fork it, make it yours.
