"""Grade reviewed results and papers. See references/scoring.md for scoring and bounds."""
import argparse
import json
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction
from pathlib import Path

from check_designs import DIMENSIONS, adjacent_design
from check_record import compare
from check_trace import local_file, need, read, regular_file

POINTS = (0, 40, 60, 70, 80, 90, 95, 100)
REVIEW_STATUS = {
    "full": "Independent reviews reconciled",
    "historical": "Historical audit · independent review unverified",
    "demo": "Fictional demonstration",
}


def check_point(value, key, *, allow_open=True):
    """Validate an individual judgment. A mean may take any value in the range."""
    if value is None and allow_open:
        return
    if type(value) in (int, float) and value in (65, 75):
        raise ValueError(f"{key} uses {value} from the earlier scale. Keep the original record. "
                         "Use the earlier calculator or follow references/scoring.md to create "
                         "a separate revision. No points were converted.")
    need(type(value) in (int, float) and value in POINTS,
         f"Invalid judgment for {key}. Use one of {POINTS}" + (" or null for Open." if allow_open else "."))


def check_triplet(points, key="result"):
    need(isinstance(points, (list, tuple)) and len(points) == 3,
         f"Each result needs three checks ({key})")
    for dim, value in zip(DIMENSIONS, points):
        check_point(value, f"{key}/{dim}")


def grade(value):
    """Convert an unrounded score to its letter. An unresolved grade stays open."""
    if value is None:
        return "Open"
    need(not isinstance(value, bool) and 0 <= value <= 100, "Expected a score between 0 and 100")
    return ("F", "D", "C", "B", "A−", "A")[sum(value >= cutoff for cutoff in (60, 70, 80, 90, 95))]


def average_grade(value):
    """Convert an exact mean to a letter with a one-point allowance."""
    if value is None:
        return "Open"
    grade(value)  # Validate the unadjusted mean.
    return grade(min(100, value + 1))


def formatted(value):
    """Format a point value for a report, after grading."""
    return str(Decimal(str(float(value))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def display_points(value):
    return formatted(value).rstrip("0").rstrip(".") if value is not None else "Open"


def result_grade(points):
    check_triplet(points)
    return "Open" if None in points else average_grade(Fraction(sum(points)) / 3)


def outcome(points):
    """A zero rules out replication even if another check is still unresolved."""
    check_triplet(points)
    if 0 in points:
        return "failed"
    if None in points:
        return "open"
    return "full" if min(points) >= 80 else "partial"


def check_ids(items, key):
    need(isinstance(items, list) and all(isinstance(row, dict) for row in items),
         f"Expected a list of records with {key} values")
    ids = [row.get(key) for row in items]
    if not ids or any(not isinstance(v, str) or not v.strip() for v in ids) or len(set(ids)) != len(ids):
        raise ValueError(f"Expected nonempty, distinct {key} values")


def _main_points(paper):
    claims = paper["claims"]
    check_ids(claims, "code")
    included = []
    for claim in claims:
        main, points = claim.get("main"), claim.get("points")
        if type(main) is not bool or not isinstance(points, list):
            raise ValueError(f"Invalid judgment for {claim['code']}")
        check_triplet(points, claim["code"])
        if "marks" in claim:
            # Older ledgers carried a one-element reproducibility code. Validate
            # the original record, but derive today's dot from all three points.
            expected = ("O" if points[0] is None else "Y" if points[0] >= 90
                        else "N" if points[0] else "F")
            need(claim["marks"] == [expected], f"Review legacy mark and points for {claim['code']}")
        if main:
            included.append(tuple(None if value is None else int(value) for value in points))
    need(included, "Each paper needs at least one main claim")
    return included


def _counts(papers):
    counts = dict.fromkeys(("full", "partial", "failed", "open"), 0)
    possible = 0
    for paper in papers:
        for points in paper:
            counts[outcome(points)] += 1
            # An unfinished check cannot rescue a known score below B.
            possible += all(v is None or v >= 80 for v in points)
    return dict(counts, main=sum(counts.values()), possible_full=[counts["full"], possible])


def _average(rows):
    """Average the checked values, lower bounds and upper bounds independently."""
    return tuple(None if None in col else sum(col) / len(col) for col in zip(*rows))


def _estimate(points):
    known = [v for v in points if v is not None]
    n, total = len(points), sum(known)
    return (Fraction(total, len(known)) if known else None,
            Fraction(total, n), Fraction(total + 100 * (n - len(known)), n))


def summarize(values, assessed, total):
    mean, low, high = values
    complete = mean if assessed == total else None
    strict = grade(complete)
    letter = average_grade(complete)
    return {"points": float(mean) if mean is not None else None,
            "low": float(low), "high": float(high),
            "grade": letter, "strict_grade": strict, "allowance": letter != strict,
            "assessed": assessed, "total": total, "provisional": assessed < total}


def _summary(papers):
    """Weight every paper equally for grades. Pool individual results only for counts."""
    counts = _counts(papers)
    summary = {"fully_replicated": counts}
    estimates = []
    checked = 0
    for i, name in enumerate(DIMENSIONS):
        columns = [[result[i] for result in paper] for paper in papers]
        assessed = sum(v is not None for column in columns for v in column)
        values = _average([_estimate(column) for column in columns])
        summary[name] = summarize(values, assessed, counts["main"])
        estimates.append(values)
        checked += assessed
    summary["overall"] = summarize(_average(estimates), checked, 3 * counts["main"])
    return summary


def score(paper):
    rows = _main_points(paper)
    result = dict(_summary([rows]), id=paper["id"])
    for i, key in enumerate(DIMENSIONS):
        result[key]["claim_grades"] = [grade(row[i]) for row in rows]
    result["overall"]["claim_grades"] = [result_grade(row) for row in rows]
    return result


def reviewed(ledger, *, records=None, only=None):
    """Reconcile frozen plans and returns. Keep private records separate from scores."""
    papers = read(regular_file(ledger))["papers"]
    check_ids(papers, "id")
    if only is not None:
        papers = [p for p in papers if p["id"] == only]
        need(papers, f"Unknown paper in the scoring ledger: {only}")
    verified = {}
    checked_records = {}
    for p in papers:
        plan = local_file(ledger.parent, p["plan"], ".json")
        need(plan.name == "plan.json", "Identify the dated plan.json for this paper")
        checks = read(local_file(plan.parent, "checks.json", ".json"))
        frozen = read(plan)
        record = compare(frozen, checks)
        need(record["paper"] == p["id"], "Wrong paper for this plan")
        summary = score(p)
        if "authorship" in p:
            need(p["authorship"] in ("solo", "coauthored"), "Specify solo or coauthored authorship")
            summary["authorship"] = p["authorship"]
        if "track" in p:
            # Fork: the track is fixed at inventory and travels with the scores.
            need(p["track"] in ("quantitative", "qualitative"), "Specify a quantitative or qualitative track")
            summary["track"] = p["track"]
        main = {c["code"]: c["points"] for c in p["claims"] if c["main"]}
        need(set(main) == set(record["main_ids"]),
             "Reconcile main claim IDs with the frozen plan. Keep open claims in the denominator.")
        previous = (local_file(ledger.parent, p["previous_design"], ".json")
                    if "previous_design" in p else None)
        mode = p.get("review_mode", "full")
        need(isinstance(mode, str) and mode in REVIEW_STATUS, "Unknown review_mode")
        design = adjacent_design(plan.parent, frozen, previous, allow_missing=mode != "full")
        if mode != "full":
            need(design is None and "reviews" not in p,
                 "Historical and demo exceptions are only for records without design or reviewer files")
        else:
            from reconcile_reviews import reconcile
            names = p.get("reviews")
            need(isinstance(names, list) and len(names) in (2, 3),
                 "Review incomplete. Supply two independent reviews and any adjudication.")
            try:
                reports = [read(local_file(ledger.parent, filename, ".json")) for filename in names]
            except FileNotFoundError as exc:
                raise ValueError(f"Review incomplete. Restore the missing review for {p['id']}.") from exc
            result = reconcile(frozen, *reports, design=design, checks=checks)
            need(not result["needs_third"], "Review incomplete. Resolve reviewer disagreements before transferring scores")
            for code, points in main.items():
                for dim, value in zip(DIMENSIONS, points):
                    final = result["items"][f"{code}/{dim}"]["final"]
                    expected = None if final is None else final["points"]
                    need(value == expected, f"Check the reconciled judgment for {p['id']} {code}/{dim}")
        returned = {c for r in record["occurrences"] if r["status"] != "open" for c in r["claims"]}
        need(all(points[0] is None or code in returned for code, points in main.items()),
             "Keep reproducibility open until at least one occurrence has evidence")
        summary.update(review_mode=mode, review_status=REVIEW_STATUS[mode])
        summary["coverage"] = {k: record[k] for k in ("planned", "checked", "open", "plan_sha256")}
        verified[p["id"]] = (main, summary)
        if records is not None:
            checked_records[p["id"]] = record
    if records is not None:
        records.update(checked_records)
    return verified


def open_locations(evidence):
    """Count printed locations separately from unanswered scoring questions."""
    coverage = [summary["coverage"] for _, summary in evidence.values()]
    planned = sum(c["planned"] for c in coverage)
    pending = sum(len(c["open"]) for c in coverage)
    if not pending:
        return ""
    return f"{pending} of {planned} printed " + ("locations" if planned != 1 else "location") + " open"


def fraction(c):
    low, high = c["possible_full"]
    numerator = str(low) if low == high else f"{low}–{high}"
    return f"{numerator}/{c['main']}"


def portfolio(rows):
    """Compute from all eligible papers before any title or spacing filters."""
    papers = [_main_points(paper) for paper, _ in rows]
    need(papers, "No papers supplied")
    summary = _summary(papers)
    c = summary["fully_replicated"]
    overall = summary["overall"]
    pending = overall["total"] - overall["assessed"]
    results = "result" if c["main"] == 1 else "results"
    unit = "paper" if len(papers) == 1 else "papers"
    title = f"{c['full']} of {c['main']} {results} fully replicated across {len(papers)} {unit}"
    if not overall["assessed"]:
        title = "Awaiting evidence"
    elif pending:
        title += f" · {pending} {'check' if pending == 1 else 'checks'} open"
    return dict(summary, title=title, low=overall["low"], high=overall["high"], pending=pending)


def private_summary(ledger):
    """Give the author paper grades and equal-paper averages from the same verified inputs."""
    rows = []
    for main, summary in reviewed(ledger).values():
        paper = dict(claims=[dict(main=True, code=k, points=v) for k, v in main.items()])
        rows.append((paper, summary))
    output = dict(papers=[s for _, s in rows], all_papers=portfolio(rows))
    if all("authorship" in s for _, s in rows):
        solo = [row for row in rows if row[1]["authorship"] == "solo"]
        if solo:
            output["solo_authored"] = portfolio(solo)
    if any("track" in s for _, s in rows):
        # Fork: the two methods are never averaged into one headline.
        for name in ("quantitative", "qualitative"):
            members = [row for row in rows if row[1].get("track", "quantitative") == name]
            if members:
                output[name] = portfolio(members)
        if "qualitative" in output:
            output["qualitative"]["title"] = output["qualitative"]["title"].replace(
                "fully replicated", "fully supported")
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger", type=Path)
    args = parser.parse_args()
    try:
        result = private_summary(args.ledger)
    except (KeyError, TypeError, ValueError, OSError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))
