"""Validate the frozen design checks and the cumulative evidence for one paper."""
import argparse
import datetime
import json
import math
from pathlib import Path
import sys

from check_record import compare
from check_trace import digest, distinct, need, read, regular_file, review, text


CATALOG = read(Path(__file__).resolve().parents[1] / "assets" / "designs.json")
DIMENSIONS = ("reproducibility", "robustness", "rigor")


def specific(value):
    """Exclude bare placeholders. Reviewers still have to judge the proposed test."""
    return text(value) and value.strip(" .!?\t\r\n").casefold() not in {
        "", "ok", "pass", "passed", "verified", "check", "check it", "same",
        "none", "n/a", "tbd", "todo", "unknown", "placeholder", "yes", "no", "-"
    }


def measurement(value):
    return (finite(value) or specific(value) or
            (text(value) and value.strip().casefold() in {"yes", "no", "unknown", "none"}) or
            (isinstance(value, list) and bool(value) and all(map(measurement, value))))


def custom_cases(test):
    custom = test.get("custom")
    need(isinstance(custom, dict), "Describe the custom test for " + test["id"])
    need("dimensions" in test, "Specify affected dimensions for " + test["id"])
    fields = ("threat", "independent", "benchmark", "decision")
    need(specific(test["rule"]) and all(specific(custom.get(k)) for k in fields)
         and len({custom[k].strip().casefold() for k in fields}) == len(fields),
         "Specify the threat, independent test, known benchmark and decision rule separately")
    need(measurement(custom.get("expected")), "Specify the known benchmark result")
    return {"custom.challenge": custom["independent"], "custom.benchmark": custom["benchmark"]}


def expand(plan, catalog=CATALOG, *, archived=False):
    """Generate trace cases from the declared design of each input."""
    claims = distinct(plan["main_claims"])
    need(text(plan["paper"]) and text(plan["version"]), "Specify paper and source version")
    need(type(plan["revision"]) is int and plan["revision"] >= 1, "Invalid revision")
    datetime.date.fromisoformat(plan["date"])
    distinct([r["id"] for r in plan["tests"]])
    coverage = {claim: set() for claim in claims}
    tests, instructions = [], {}
    for t in plan["tests"]:
        key = t["id"]
        affected = distinct(t["claims"])
        need(affected <= claims and text(t["input"]) and text(t["rule"]), "Check test " + key)
        tags = distinct(t["designs"])
        need(tags <= catalog["rules"].keys(), "Unknown design in " + key)
        if "dimensions" in t:
            need(distinct(t["dimensions"]) <= set(DIMENSIONS), "Unknown dimension for " + key)
        need("custom" not in t or "custom" in tags, "Include the custom design for " + key)
        if "conjoint" in tags:
            tags.add("experiment")
        if "iv" in tags:
            tags.add("regression")
        for claim in affected:
            coverage[claim].update(tags)
        for flag, tag in (("any_event", "window"), ("difference", "contrast")):
            if tag in tags or flag in t:
                need(tag in tags and type(t.get(flag)) is bool, "Specify " + flag + " for " + tag)
        if "window" in tags:
            widths = t["widths"]
            need(isinstance(widths, list) and widths and
                 all(type(w) is int and w > 0 for w in widths)
                 and len(set(widths)) == len(widths), "List every distinct positive window length")
        else:
            need("widths" not in t, "A window requires the window design")
        cases = {}
        for tag in sorted(tags):
            for name, prompt in catalog["rules"][tag]["cases"].items():
                case = tag + "." + name
                if case == "window.positions":
                    for width in widths:
                        cases[case + "." + str(width)] = prompt
                else:
                    cases[case] = prompt
        # Legacy traces lacked the benchmark case. Reproduce their frozen IDs only
        # when verifying archived evidence, never for a new or amended plan.
        if "custom" in tags and (not archived or "custom" in t):
            cases.update(custom_cases(t))
        extra = t.get("cases", [])
        need(isinstance(extra, list), "Use a list for extra cases")
        if extra:
            need(not distinct(extra).intersection(cases), "Repeated generated case")
            need(archived or "custom" in tags or not any(k.startswith("custom.") for k in extra),
                 "Declare the custom design before adding custom cases")
            cases.update({k: t["rule"] for k in extra})
        instructions[key] = cases
        tests.append(dict(t, cases=list(cases)))
    # Fork: a qualitative plan rests on sources where a numerical plan rests on core.
    need(plan.get("track", "quantitative") in ("quantitative", "qualitative"), "Unknown track")
    base = "source" if plan.get("track") == "qualitative" else "core"
    for claim, tags in coverage.items():
        need(base in tags and len(tags) >= 2,
             f"Include {base} and applicable designs for {claim}. If none fit, add a custom check.")
    return dict(plan, tests=tests, catalog_sha256=digest(catalog)), instructions


def finite(x):
    return type(x) in (float, int) and math.isfinite(x)


def difference(row, expected):
    # The input vector comes from a separate fit with the same units and dependence structure.
    left, right = row["estimates"]
    a, cov, b = row["vcov"]
    delta, se = expected
    need(all(map(finite, (left, right, a, cov, b, delta, se))), "Expected finite numbers")
    need(a >= 0 and b >= 0 and abs(cov) <= math.sqrt(a) * math.sqrt(b),
         "Invalid contrast covariance")
    variance = a + b - 2 * cov
    need(finite(variance) and variance >= 0 and se >= 0, "Invalid contrast variance")
    need(math.isclose(delta, left - right, abs_tol=1e-12) and
         math.isclose(se, math.sqrt(variance), abs_tol=1e-12),
         "Independent contrast or standard error disagrees with estimates and covariance")


def same(a, b):
    if finite(a) and finite(b):
        return a == b
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return type(a) is type(b) and a == b


def check_pair(t, row):
    actual, expected = row["pair"]
    need(isinstance(row["pair"], list) and actual is not None and expected is not None,
         "Supply compared summaries, or record an open or blocked check")
    for side in (actual, expected):
        need(finite(side) or text(side) or (isinstance(side, list) and side),
             "Use a number, label or nonempty list")
    case = row["case"]
    if case in ("custom.benchmark", "custom.challenge"):
        need(measurement(actual) and measurement(expected),
             "Give actual and independent custom results in place of a status")
        if case == "custom.benchmark":
            need(same(expected, t["custom"]["expected"]), "Use the frozen benchmark result")
    if case == "survey.missing":
        need(all(isinstance(v, list) and len(v) == 5 for v in (actual, expected)),
             "Include valid, skipped, refused, blank, and invalid cases")
    if case.startswith("window.positions."):
        n = int(case.rsplit(".", 1)[1])
        need(all(isinstance(v, list) and len(v) == n + 3 for v in (actual, expected)),
             "Test before, every position, after and no event")
        if t.get("any_event"):
            need(same(expected, [0] + [1] * n + [0, 0]), "Wrong any-event reference")
    qualitative_pair(case, actual, expected)
    if case == "contrast.direct" and t.get("difference"):
        need(isinstance(expected, list), "Supply [difference, standard error]")
        difference(row, expected)
    if row["status"] == "verified":
        need(same(actual, expected), "Unequal results require an explanation, repair or follow-up")


def qualitative_pair(case, actual, expected):
    """Fork: the paper's side first, then the source's. Hold each comparison to its own kind of evidence."""
    def words(v):
        return text(v) or (isinstance(v, list) and bool(v) and all(map(text, v)))

    def counts(v):
        return [v] if finite(v) else v if isinstance(v, list) and v and all(map(finite, v)) else None
    if case in ("quotation.wording", "document.translation"):
        need(words(actual) and words(expected), "Give the passage as printed and as found in the source")
    if case == "interview.count":
        printed, rebuilt = counts(actual), counts(expected)
        need(printed and rebuilt and len(printed) == len(rebuilt) and min(printed + rebuilt) >= 0,
             "Give each count as printed and as rebuilt from the fieldwork record")
    if case == "source.locate":
        need(all(type(v) is int and v >= 0 for v in (actual, expected)) and expected <= actual and actual > 0,
             "Give the number of sources cited and the number retrieved")
    if case == "chronology.dates":
        need(all(isinstance(v, list) and v and all(map(text, v)) for v in (actual, expected))
             and len(actual) == len(expected), "List each date as printed and as found, in the same order")


def history(plan, previous):
    if previous is None:
        need(plan["revision"] == 1 and "previous_sha256" not in plan,
             "A resumed run requires --previous")
        return {}
    prior, trace, *archived = previous
    need(plan["paper"] == prior["paper"] and plan["revision"] == prior["revision"] + 1,
         "Check paper or revision sequence")
    need(datetime.date.fromisoformat(plan["date"]) >= datetime.date.fromisoformat(prior["date"])
         and specific(plan.get("reason")),
         "Give a dated reason for reopening")
    need(plan["previous_sha256"] == digest(trace), "Prior trace changed")
    frozen, _ = expand(prior, archived[0] if archived else CATALOG, archived=True)
    review(frozen, trace)
    need(set(prior["main_claims"]) <= set(plan["main_claims"]), "A prior claim disappeared")
    new = {t["id"]: t for t in plan["tests"]}
    for t in frozen["tests"]:
        now = new[t["id"]]
        need(set(t["cases"]) <= set(now["cases"]) and set(t["claims"]) <= set(now["claims"]),
             "A prior check or its claim disappeared")
    return trace


def check_log(trace, prior):
    issues = {a["id"]: a for a in trace["anomalies"]}
    for old in prior.get("anomalies", []):
        now = issues.get(old["id"])
        need(now and now["test"] == old["test"] and now["signal"] == old["signal"],
             "Prior discrepancy disappeared or changed identity")
    attempts = trace["attempts"]
    old = prior.get("attempts", [])
    need(isinstance(attempts, list) and attempts[:len(old)] == old,
         "Preserve attempted repairs in order, including failures")
    counts, last = {}, {}
    for entry in attempts:
        key = entry["issue"]
        need(key in issues and entry["result"] in ("failed", "recovered"), "Invalid repair")
        need(last.get(key) != "recovered", f"Stop automated repairs after recovery for {key}")
        datetime.date.fromisoformat(entry["date"])
        for field in ("cause", "change", "evidence"):
            need(text(entry.get(field)), "Record repair " + field)
        counts[key] = counts.get(key, 0) + 1
        need(counts[key] <= CATALOG["max_repairs_per_issue"],
             "Too many automated repairs for one issue. Stop and seek author input.")
        last[key] = entry["result"]
    for key, result in last.items():
        if result == "failed" and issues[key]["status"] == "resolved":
            need(text(issues[key].get("manual_review")), "Explain resolution after failed repairs")
    return issues


def assess(raw, trace=None, previous=None):
    plan, instructions = expand(raw)
    prior = history(plan, previous)
    if trace is None:
        return dict(plan_sha256=digest(plan), catalog=CATALOG["version"], required=instructions)
    need(isinstance(trace["checks"], list) and isinstance(trace["anomalies"], list),
         "Supply check and discrepancy lists")
    summary = review(plan, trace)
    issues = check_log(trace, prior)
    by_id = {t["id"]: t for t in plan["tests"]}
    for row in trace["checks"]:
        status = row["status"]
        if status not in ("open", "blocked"):
            check_pair(by_id[row["id"]], row)
        if status != "verified":
            issue = issues.get(row.get("issue"))
            need(issue and issue["test"] == row["id"], "Link a persistent issue ID")
            wanted = status if status in ("open", "blocked") else "resolved"
            need(issue["status"] == wanted, "Reconcile check and issue status")
    # An absent case has no evidence. An unresolved anomaly may affect a narrower
    # set of judgments, but only for a recorded reason checked by both reviewers.
    pending = set()
    for key, _ in summary["missing"]:
        test = by_id[key]
        pending.update(f"{c}/{d}" for c in test["claims"] for d in test.get("dimensions", DIMENSIONS))
    for issue in issues.values():
        if issue["status"] == "resolved":
            continue
        test = by_id[issue["test"]]
        affected = set(test.get("dimensions", DIMENSIONS))
        if "open_dimensions" in issue:
            subset = set() if issue["open_dimensions"] == [] else distinct(issue["open_dimensions"])
            need(subset <= affected and specific(issue.get("scope_reason")),
                 "Explain why the unresolved check affects only the listed dimensions")
            affected = subset
        pending.update(f"{c}/{d}" for c in test["claims"] for d in affected)
    summary.update(open_judgments=sorted(pending), trace_sha256=digest(trace), catalog=CATALOG["version"],
                   attempts=len(trace["attempts"]))
    return summary


def match_claims(design, occurrences):
    need(occurrences.get("scope") == "main" and design["paper"] == occurrences["paper"]
         and distinct(design["main_claims"]) == distinct(occurrences["main_claims"]),
         "Reconcile paper and main claim IDs with the occurrence plan")


def adjacent_design(folder, occurrences, previous=None, *, allow_missing=False):
    """Read the same design evidence for review reconciliation and score transfer."""
    plan, trace = folder / "trace-plan.json", folder / "trace.json"
    if previous is None and not any(p.exists() or p.is_symlink() for p in (plan, trace)):
        need(allow_missing, "Review incomplete. Restore the design evidence beside plan.json.")
        return None
    need(plan.is_file() and trace.is_file(),
         "Review incomplete. Keep both trace-plan.json and trace.json beside plan.json")
    design = read(regular_file(plan))
    match_claims(design, occurrences)
    prior = None
    if previous is not None:
        need(previous.name == "trace-plan.json", "Identify the previous trace-plan.json")
        prior = tuple(read(regular_file(previous.with_name(name)))
                      for name in ("trace-plan.json", "trace.json", "designs.json"))
    return assess(design, read(regular_file(trace)), prior)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("plan", type=Path)
    cli.add_argument("trace", type=Path, nargs="?")
    cli.add_argument("--previous", type=Path, nargs=2, metavar=("PLAN", "TRACE"))
    args = cli.parse_args()
    try:
        design = read(args.plan)
        occurrences = read(args.plan.with_name("plan.json"))
        match_claims(design, occurrences)
        outcome = assess(design, read(args.trace) if args.trace else None,
                         (read(args.previous[0]), read(args.previous[1]),
                          read(args.previous[0].with_name("designs.json"))) if args.previous else None)
        # A design run before estimation has no returned evidence to review.
        if args.trace:
            checks = read(regular_file(args.plan.with_name("checks.json")))
            compare(occurrences, checks)
            outcome["review_inputs"] = dict(plan_sha256=digest(occurrences),
                                            checks_sha256=digest(checks),
                                            trace_sha256=outcome["trace_sha256"])
    except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError) as exc:
        print("Invalid design record: " + str(exc), file=sys.stderr)
        raise SystemExit(2)
    print(json.dumps(outcome, indent=2))
    raise SystemExit({"covered": 0, "limited": 1, "unfinished": 2}.get(outcome.get("status"), 0))
