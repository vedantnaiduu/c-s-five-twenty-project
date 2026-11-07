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

from . import agents, analysis, data, experiments, followup, model, paths, scoring, sets

REPORT = paths.ROOT / "report"
TEMPLATE = REPORT / "template.html"
HTML = REPORT / "final_report.html"
PDF = REPORT / "final_report.pdf"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

PLACEHOLDER = re.compile(r"\{\{\s*([a-z_0-9]+):([^}|]+?)\s*(?:\|\s*([a-z]+)\s*)?\}\}")
TODO = "TODO"
# Names that contain digits but are not results. Anything else with a digit must be a placeholder.
ALLOWED_TOKENS = {"CS 520", "GPT-4", "qwen2.5-coder:7b", "218cf0e", "dae161e27b0e", "v0.1.10", "v0.2.0",
                  "NeurIPS 2023", "2023", "2026", "4px", "8px", "11px", "12px", "14px", "16px", "24px", "1px",
                  "0.5in", "0.6in", "720px", "100%", "#111", "#444", "#666", "#ddd", "#f4f4f4", "#fafafa", "1.45", "1.2",
                  "10.5pt", "9pt", "13pt", "18pt", "h1", "h2", "h3", "UTF-8",
                  "RP1", "RP2", "E1", "E2", "95%", "E2a", "E2b", "E2c", "E3", "HumanEval+", "MBPP+", "GPT-4's", "M2", "E4", "7B", "pass@1",
                  # A conventional significance level and a figure quoted from Yu et al. (2025).
                  "0.05", "62%"}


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


def _breakeven(false_diff, real_diff):
    """Share of false alarms m above which a route beats its baseline, when the arms disagree in sign."""
    if false_diff is None or real_diff is None or (false_diff >= 0) == (real_diff >= 0):
        return None
    return round(-real_diff / (false_diff - real_diff), 2)


def _shown_hidden_overlap(alarms):
    """Alarms with no recorded shown_raw whose shown failing test, or only a shown passing test, is also a hidden test."""
    bench = data.benchmarks()
    failing = passing = 0
    for a in alarms:
        if a["shown_raw"]:
            continue
        task = bench[a["task"]]
        hidden = {data.show_assert(task, h) for h in (data.hidden_asserts(task) or [])}
        if a["test"] in hidden:
            failing += 1
        elif hidden & set(a["passing"]):
            passing += 1
    return {"failing": failing, "passing": passing}


def _clustered(o, alarms, m, pairs, reps=5000):
    """Sensitivity check: the combined score at m, resampling whole tasks so both arms of a task move together."""
    import numpy as np
    amap = {a["id"]: a for a in alarms}
    false_ids = [i for i in analysis._select(alarms, "primary", "false") if i in o]
    real_ids = [i for i in analysis._select(alarms, "primary", "real") if i in o]
    tasks = sorted({amap[i]["task"] for i in false_ids + real_ids})
    by_task = {t: ([i for i in false_ids if amap[i]["task"] == t], [i for i in real_ids if amap[i]["task"] == t]) for t in tasks}

    def stat(route, base, f_ids, r_ids):
        a = np.mean([o[i][route] - o[i][base] for i in f_ids])
        b = np.mean([o[i][route] - o[i][base] for i in r_ids])
        return 100 * (m * a + (1 - m) * b)

    out = {}
    for route, base in pairs:
        rng = np.random.default_rng(520)
        values = []
        for _ in range(reps):
            pick = rng.choice(tasks, len(tasks))
            f_ids = [i for t in pick for i in by_task[t][0]]
            r_ids = [i for t in pick for i in by_task[t][1]]
            if f_ids and r_ids:
                values.append(stat(route, base, f_ids, r_ids))
        out["%s_vs_%s" % (route, base)] = {"diff_points": round(stat(route, base, false_ids, real_ids), 1),
                                            "ci_points": [round(float(v), 1) for v in np.percentile(values, [2.5, 97.5])]}
    return out


def derived(result):
    """Plain arithmetic on the analysis and raw rows, for numbers the prose needs. No model calls, no new tests."""
    rows = experiments.alarm_rows()
    loop = [r for r in data_rows(experiments.LOOP) if r.get("first_failed") and "plain" in r]
    m = result["m_hat"]
    tables = result["tables"][analysis.PRIMARY_SCORE]
    combined = {route: round(m * tables["primary_false"][route] + (1 - m) * tables["primary_real"][route], 1)
                for route in analysis.ROUTES}
    breakeven = {}
    for route in ["opinion_then_reflection", "runit_then_reflection", "unanimous_then_reflection", "runit_then_fresh"]:
        diffs = {c["arm"]: c["diff_points"] for c in result["e2c"]["primary"] if c["b"] == route}
        breakeven[route] = _breakeven(diffs.get("false"), diffs.get("real"))
    nc_false = tables["primary_false"]["never_change"] - tables["primary_false"]["reflection_plus"]
    nc_real = tables["primary_real"]["never_change"] - tables["primary_real"]["reflection_plus"]
    breakeven["never_change"] = _breakeven(nc_false, nc_real)
    # Post hoc: never changing the code against each route at the estimated m, with a bootstrap CI.
    o = analysis.outcomes(sets.load_alarms(), rows, data_rows(scoring.VOTES), data_rows(experiments.FRESH),
                          analysis.Scores(data_rows(scoring.SCORES)), analysis.PRIMARY_SCORE)
    alarms = sets.load_alarms()
    ids_false, ids_real = analysis._select(alarms, "primary", "false"), analysis._select(alarms, "primary", "real")
    never_vs = {route: analysis.combined(o, o, ids_false, ids_real, "never_change", route, m)
                for route in ["opinion_then_reflection", "runit_then_reflection", "runit_then_fresh", "reflection_plus"]}
    clustered = _clustered(o, alarms, m, [("runit_then_reflection", "reflection_plus"), ("opinion_then_reflection", "reflection_plus"),
                                          ("runit_then_fresh", "reflection_plus"), ("never_change", "runit_then_fresh")])
    return {
        "clustered": clustered,
        "never_vs_at_m_hat": never_vs,
        "opinion_unparsed": sum(1 for r in rows if r.get("opinion") is None),
        "sentinel_alarms": sum(1 for a in alarms if a["output"] in ("ERROR", "TIMEOUT")),
        "shown_hidden_overlap": _shown_hidden_overlap(alarms),
        "fenced_codes": sum(1 for r in rows for c in r["codes"].values() if c.lstrip().startswith("```")),
        "codes": sum(len(r["codes"]) for r in rows),
        "rows": len(rows),
        "loop_checked_same_as_first": sum(r["checked"]["code"] == r["first"] for r in loop),
        "loop_plain_same_as_first": sum(r["plain"]["code"] == r["first"] for r in loop),
        "loop_n": len(loop),
        "combined_at_m_hat": combined,
        "breakeven_m": breakeven,
    }


def data_rows(path):
    return [json.loads(line) for line in open(path)] if path.exists() else []


def sources():
    alarms = _load(sets.ALARMS)
    result = _load(paths.RESULTS / "analysis.json")
    return {
        "analysis": result,
        "derived": derived(result),
        "replication": _load(paths.RESULTS / "replication.json"),
        "audit": _load(paths.RESULTS / "rp2_audit.json")["counts"],
        "sets": alarms["summary"],
        "design": design(),
        "e4": _load(followup.OUT) if followup.OUT.exists() else {},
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
    # The reference list holds bibliographic numbers (years, volumes, pages), not results.
    text = re.sub(r'<section class="refs">.*?</section>', " ", text, flags=re.S)
    text = re.sub(r"<style.*?</style>", " ", text, flags=re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"&#?\w+;", " ", text)
    for token in sorted(ALLOWED_TOKENS, key=len, reverse=True):
        text = text.replace(token, " ")
    tokens = re.findall(r"\S*\d\S*", text)
    # Citation years such as "(Shinn et al., 2023)" are not results.
    return [t for t in tokens if not re.fullmatch(r"\(?(19|20)\d\d[a-z]?[),;.]*", t)]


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
    if "[to be completed by" in template:
        out.append("%d team contribution placeholders left" % template.count("[to be completed by"))
    if "{{" in PLACEHOLDER.sub("", template):
        out.append("malformed placeholder")
    return out


def build():
    template = TEMPLATE.read_text()
    src = sources()
    found = [p for p in problems(template, src) if not p.endswith(("TODO markers left", "placeholders left"))]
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
