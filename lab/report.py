"""Builds report/final_report.html and .pdf from report/template.html and the results JSON files.

Every number in the report comes from a placeholder, never from typed text:
    {{source:path|format}}
source is one of SOURCES below. path is dot-separated; a list step can be an index or a
filter like [arm=false,a=raw,b=reflection_plus], which must match exactly one item.
format is optional: pct, pts, ci, p, int, yesno, or plain.

`python -m lab.report` writes the HTML and the PDF.
`python -m lab.report --verify` fails if a placeholder does not resolve, if the template has a
number typed outside a placeholder, if a TODO marker is left, or if the HTML on disk is not
exactly what the template renders to now.
"""
import inspect
import json
import re
import subprocess
import sys

from . import agents, analysis, experiments, model, paths, sets

REPORT = paths.ROOT / "report"
TEMPLATE = REPORT / "template.html"
HTML = REPORT / "final_report.html"
PDF = REPORT / "final_report.pdf"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

PLACEHOLDER = re.compile(r"\{\{\s*([a-z_]+):([^}|]+?)\s*(?:\|\s*([a-z]+)\s*)?\}\}")
TODO = "TODO"
# Names that contain digits but are not results. Anything else with a digit must be a placeholder.
ALLOWED_TOKENS = {"CS 520", "GPT-4", "qwen2.5-coder:7b", "218cf0e", "dae161e27b0e", "v0.1.10", "v0.2.0",
                  "NeurIPS 2023", "2023", "2026", "4px", "8px", "11px", "12px", "14px", "16px", "24px", "1px",
                  "0.5in", "0.6in", "720px", "100%", "#111", "#444", "#666", "#ddd", "#f4f4f4", "#fafafa", "1.45", "1.2",
                  "10.5pt", "9pt", "13pt", "18pt", "h1", "h2", "h3", "UTF-8",
                  "RP1", "RP2", "E1", "E2", "95%", "E2a", "E2b", "E2c", "E3", "HumanEval+", "MBPP+", "GPT-4's", "M2"}


def design():
    """Design constants, read from the code that used them."""
    return {
        "seeds": len(experiments.SEEDS), "fresh_per_seed": experiments.FRESH_PER_SEED,
        "loop_tasks": experiments.LOOP_TASKS, "max_attempts": experiments.MAX_ATTEMPTS,
        "max_row_attempts": experiments.MAX_ROW_ATTEMPTS, "workers": experiments.WORKERS,
        "bar_false_min": analysis.BAR_FALSE_MIN, "bar_real_max": analysis.BAR_REAL_MAX,
        "false_target": sets.FALSE_TARGET, "fresh_temperature": agents.FRESH_TEMPERATURE,
        "temperature": inspect.signature(model.Ollama.chat).parameters["temperature"].default,
        "routes": len(analysis.ROUTES),
    }


def _load(path):
    with open(path) as f:
        return json.load(f)


def sources():
    alarms = _load(sets.ALARMS)
    return {
        "analysis": _load(paths.RESULTS / "analysis.json"),
        "replication": _load(paths.RESULTS / "replication.json"),
        "audit": _load(paths.RESULTS / "rp2_audit.json")["counts"],
        "sets": alarms["summary"],
        "design": design(),
    }


def _step(value, step):
    if step.startswith("[") and step.endswith("]"):
        want = dict(part.split("=", 1) for part in step[1:-1].split(","))
        hits = [v for v in value if all(str(v.get(k)).lower() == w.lower() for k, w in want.items())]
        if len(hits) != 1:
            raise KeyError("filter %s matched %d items" % (step, len(hits)))
        return hits[0]
    if isinstance(value, list):
        return value[int(step)]
    return value[step]


def lookup(src, source, path):
    value = src[source]
    for step in re.findall(r"\[[^\]]*\]|[^.\[\]]+", path):
        value = _step(value, step)
    return value


def fmt(value, how):
    if how == "yesno":
        return "yes" if value else "no"
    if value is None:
        return "n/a"
    if how == "pct":
        return "%.1f%%" % value
    if how == "pts":
        return "%+.1f points" % value
    if how == "ci":
        return "[%s, %s]" % tuple("n/a" if v is None else "%.1f" % v for v in value)
    if how == "p":
        return "p < 0.001" if value < 0.001 else "p = %.3f" % value
    if how == "int":
        return "%d" % value
    return str(value)


def render(template, src):
    def sub(m):
        return fmt(lookup(src, m.group(1), m.group(2).strip()), m.group(3))
    return PLACEHOLDER.sub(sub, template)


def typed_numbers(template):
    """Digits written by hand in the template: text outside placeholders, tags and allowed names."""
    text = PLACEHOLDER.sub(" ", template)
    text = re.sub(r"<style.*?</style>", " ", text, flags=re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"&#?\w+;", " ", text)
    for token in sorted(ALLOWED_TOKENS, key=len, reverse=True):
        text = text.replace(token, " ")
    return re.findall(r"\S*\d\S*", text)


def problems(template, src):
    out = []
    for m in PLACEHOLDER.finditer(template):
        try:
            lookup(src, m.group(1), m.group(2).strip())
        except (KeyError, IndexError, ValueError, TypeError) as e:
            out.append("unresolved %s: %s" % (m.group(0), e))
    stray = typed_numbers(template)
    if stray:
        out.append("numbers typed by hand: %s" % ", ".join(sorted(set(stray))[:20]))
    if TODO in template:
        out.append("%d TODO markers left" % template.count(TODO))
    if "{{" in PLACEHOLDER.sub("", template):
        out.append("malformed placeholder")
    return out


def build():
    template = TEMPLATE.read_text()
    src = sources()
    found = [p for p in problems(template, src) if not p.endswith("TODO markers left")]
    if found:
        raise SystemExit("\n".join(found))
    HTML.write_text(render(template, src))
    subprocess.run([CHROME, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                    "--print-to-pdf=%s" % PDF, HTML.as_uri()], check=True, capture_output=True, timeout=120)
    if TODO in template:
        print("report built with %d TODO markers; --verify will fail until they are written" % template.count(TODO))


def verify():
    template = TEMPLATE.read_text()
    src = sources()
    found = problems(template, src)
    if not HTML.exists() or HTML.read_text() != render(template, src):
        found.append("final_report.html is not the current render of the template")
    if not PDF.exists() or PDF.stat().st_mtime < HTML.stat().st_mtime - 1:
        found.append("final_report.pdf is missing or older than the HTML")
    if found:
        raise SystemExit("\n".join(found))
    print("report verified: %d numbers traced" % len(PLACEHOLDER.findall(template)))


if __name__ == "__main__":
    verify() if "--verify" in sys.argv else build()
