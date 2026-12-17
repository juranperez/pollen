"""Build the single-file dashboard: the template plus one embedded report."""
import json
from pathlib import Path

TEMPLATE = Path(__file__).with_name("dashboard.template.html")
PLACEHOLDER = "__POLLEN_REPORT__"


def embed_json(report):
    """JSON that is safe inside a <script> block whatever the stack contains."""
    return (json.dumps(report, ensure_ascii=False)
            .replace("<", "\\u003c").replace(">", "\\u003e")
            .replace("&", "\\u0026")
            .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))


def build_dashboard(report):
    template = TEMPLATE.read_text(encoding="utf-8")
    if template.count(PLACEHOLDER) != 1:
        raise RuntimeError("dashboard template must contain one report placeholder")
    return template.replace(PLACEHOLDER, embed_json(report))
