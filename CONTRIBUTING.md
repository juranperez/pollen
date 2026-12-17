# Contributing to Pollen

Pollen has no dependencies and no build step. Clone it and you are set up.

```bash
python3 -m unittest
```

## Add a feature to the feed

The feed is the community engine. When a new AI feature ships, add it to
`features.json`:

```json
{
  "name": "Product Feature",
  "vendor": "Vendor",
  "product": "The subscription it lives in, exactly as people name it",
  "launched": "2026-12-14",
  "what": "One or two plain sentences.",
  "helps_roles": ["graphic designer"],
  "helps_jobs": ["image generation"],
  "helps_tools": ["Figma"],
  "cost": "What it costs, including any usage limit it draws on.",
  "break_even": "Who should try it and who should skip it, in plain math.",
  "source": "Where you checked this, with a date",
  "source_url": "https://..."
}
```

`product`, `helps_tools` and `source_url` are optional. Everything else is
required, and `break_even` most of all: Pollen shows a person one feature a
week at most, and only when it matches a job they actually do.

Check your entry before you open the pull request:

```bash
python3 -m pollen validate --feed features.json
```

Rules for the feed:

- Only what you have checked. No rumoured prices, no guessed limits.
- Say who should skip it. A feature that is good for everyone is an advert.
- Disclose any tie to the vendor in the pull request.

## Change the rules

Every rule lives in `pollen/engine.py`. The command line, the dashboard and
the agent all read the report it produces, so a rule changes in one place.

1. Add a test in `tests/test_engine.py` that fails.
2. Change the engine until it passes.
3. If the report shape changed, update `pollen/dashboard.template.html` and
   rebuild the example:
   `python3 -m pollen dashboard examples/operator.stack.json -o dashboard.html`
4. Update `SKILL.md` if the agent needs to know.

Three lines Pollen does not cross, whatever the pull request:

- It never invents usage, prices or savings.
- It never sends a person's stack anywhere.
- It recommends. It never cancels, buys or changes a subscription.
