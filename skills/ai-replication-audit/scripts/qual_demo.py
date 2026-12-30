"""Run a fictional qualitative audit: check the sources, export the paper and link it to a scorecard.

Fork addition. The paper misquotes one source and prints a wrong interview count.
No study code exists, so the paper folder carries a source table in place of scripts.
"""
import argparse
import json
from pathlib import Path
from urllib.parse import quote

from check_designs import assess
from check_package import sha
from check_record import compare, render, save_record
from dashboard import build
from native_package import package_folder

ASSETS = Path(__file__).resolve().parents[1] / "assets"
PACKAGE_KIND = "original"
BLOCKED = "This study has no analysis code. The source table lists the evidence behind each claim."
SOURCES = ("claim,source,locator,paper_text,source_text,status\n"
           "C1,Fictional newspaper report of 4 March,page 2,We will reopen the harbor by spring.,"
           "We hope to reopen the harbor by spring.,corrected\n"
           "C1,Fictional fieldwork log,rows 1 to 24,24 interviews,21 interviews,corrected\n"
           "C1,Fictional fieldwork log,rows 1 to 24,21 interviews,21 interviews,agrees\n"
           "C1,Fictional council minutes of 2 March,item 6,Closure announced as temporary,"
           "Closure announced as temporary,agrees\n")


def design(record):
    """Declare the source checks before reading, then return what each found."""
    plan = dict(paper=record["paper"], version="1", revision=1, date="2026-12-24", track="qualitative",
                main_claims=["C1"],
                tests=[dict(id="report", claims=["C1"], input="Newspaper report of the meeting",
                            rule="The quoted sentence appears in the report as printed",
                            designs=["source", "quotation"]),
                       dict(id="fieldwork", claims=["C1"], input="Fieldwork log",
                            rule="Interview counts in the paper match the log", designs=["interview"])])
    required = assess(plan)
    same = {"source.locate": 3, "source.content": "The report describes a hope to reopen",
            "source.weight": "One report, council minutes and 21 interviews",
            "quotation.context": "Harbor master to the council on 3 March",
            "interview.selection": "Recruited through the port association, three no-shows",
            "interview.attribution": "Harbor master, transcript 4"}
    differs = {"quotation.wording": ("report", "E1", ["We will reopen the harbor by spring.",
                                                      "We hope to reopen the harbor by spring."]),
               "interview.count": ("fieldwork", "E2", [24, 21])}
    checks, anomalies = [], []
    for key, cases in required["required"].items():
        for case in cases:
            row = dict(id=key, case=case, evidence="Fictional reading log",
                       independent="Second reading of the source")
            if case in differs:
                _, issue, pair = differs[case]
                row.update(status="repaired", pair=pair, issue=issue, finding="The paper and the source differ.",
                           effect="The claim is weaker than printed.", paired="Source table, both columns")
                anomalies.append(dict(id=issue, test=key, status="resolved", signal="The paper and the source differ.",
                                      resolution="Use the source text.", evidence="Source table"))
            else:
                row.update(status="verified", pair=[same[case], same[case]], finding="The paper and the source agree.")
            checks.append(row)
    trace = dict(plan_sha256=required["plan_sha256"], checks=checks, attempts=[], anomalies=anomalies,
                 starting_point="Fictional newspaper report, council minutes and fieldwork log",
                 favorable_review="Reread the quoted passage in the report",
                 consequential_review="Counted the interviews in the log by hand")
    summary = assess(plan, trace)
    if summary["status"] != "covered" or len(summary["changes"]) != 2:
        raise ValueError("Reassess the source checks before scoring")
    return summary


def export_example(work, paper, date, record):
    """Both corrections change wording only. The source table shows each one."""
    from export_paper import export

    by_issue = {row["issue"]: row for row in record["occurrences"] if row["status"] == "correction"}
    quote_row, count_row = by_issue["E1"], by_issue["E2"]
    bodies = {
        quote_row["id"]: ("The paper quotes the harbor master as saying the harbor will reopen by spring. "
                          f"The newspaper report prints “{quote_row['maintained']}” "
                          "Officials expressed a hope. They did not commit to a date."),
        count_row["id"]: (f"The abstract reports {count_row['printed']}. The fieldwork log and the methods "
                          f"section give {count_row['maintained']}. Three scheduled interviews did not take place.")}
    final = {"paper": paper.name, "doi": "", "as_of": date, "checks": [
        {"id": quote_row["id"], "category": "Minor issue", "dimensions": ["R1", "R3"],
         "erratum": {"status": "agreed", "text": bodies[quote_row["id"]]}},
        {"id": count_row["id"], "category": "Labeling error", "dimensions": ["R1"],
         "erratum": {"status": "automatic", "text": bodies[count_row["id"]]}}]}
    (work / "README.md").write_text(
        "# Fictional harbor closure study\n\nWe prepared this source appendix for the audit. " + BLOCKED + "\n\n"
        "`sources.csv` has one row per checked passage. It gives the claim, the source and its locator, "
        "the text the paper prints, the text the source holds and the result of the comparison.\n",
        encoding="utf-8")
    (work / "sources.csv").write_text(SOURCES, encoding="utf-8")
    handoff = {
        "paper": paper.name, "title": "Harbor closure", "author": "Harbor study team", "track": "qualitative",
        "journal": "Fictional study", "doi": "", "as_of": date, "checks": "P001/final.json",
        "summary": {"ids": list(bodies), "text": "Officials described the closure as temporary and hoped to "
                    "reopen by spring. The paper overstated that hope as a commitment. The main finding holds "
                    "with that qualification."},
        "entries": [{"ids": [quote_row["id"]], "dimensions": ["R1", "R3"],
                     "heading": "Quotation from the harbor master",
                     "location": quote_row["location"], "body": bodies[quote_row["id"]]},
                    {"ids": [count_row["id"]], "heading": "Number of interviews",
                     "location": count_row["location"], "body": bodies[count_row["id"]]}],
        "replication": {"kind": PACKAGE_KIND, "source": "P001", "readme": "README.md", "scripts": [],
                        "blocked": BLOCKED,
                        "manual": [{"path": "sources.csv", "role": "support", "sha256": sha(work / "sources.csv"),
                                    "permitted": True, "approved": True, "reviewed_by": "Fictional author"}]}}
    (work / "final.json").write_text(json.dumps(final, indent=2, ensure_ascii=False), encoding="utf-8")
    source = work.parent / "P001-handoff.json"
    source.write_text(json.dumps(handoff, indent=2, ensure_ascii=False), encoding="utf-8")
    paper.parent.mkdir()
    export(source, paper)


def example(directory, *, handoff=True):
    def fixture(name):
        return json.loads((ASSETS / f"qual_example_{name}.json").read_text(encoding="utf-8"))
    plan, checks, card = fixture("plan"), fixture("checks"), fixture("card")
    record = compare(plan, checks)
    paper = card["papers"][0]
    traceability, corroboration, rigor = paper["claims"][0]["points"]
    directory.mkdir(parents=True, exist_ok=False)
    work = directory / "Internal/P001" if handoff else directory
    records = directory / "Internal/ledger" if handoff else directory
    report = directory / "Audit/P001/index.html" if handoff else directory / "evidence.html"
    if handoff:
        for folder in (work, records, report.parent):
            folder.mkdir(parents=True)
    summary = design(record)
    # Keep the design summary under another name. A demo ledger carries no reviewer files.
    (work / "design-summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    save_record(records, record, plan)
    if handoff:
        export_example(work, directory / "Papers/P001", card["date"], record)
    label = "Source appendix"
    link = (f"../../Papers/P001/{quote(package_folder(PACKAGE_KIND))}/README.md" if handoff else "")
    appendix = f'<p><a href="{link}">{label}</a> · One row per checked passage.</p>' if link else ""
    report.write_text(
        render(record, reader=True, audit_date=card["date"], version=card["version"], track="qualitative")
        + appendix + '<p>Fictional demonstration with illustrative judgments.</p><h2>Why these scores?</h2>'
        f'<p><b>Traceability · {traceability}</b> All three cited sources were found. The quotation on page 4 '
        'and the interview count in the abstract differ from them and need correction.</p>'
        f'<p><b>Corroboration · {corroboration}</b> The council minutes and the fieldwork log both describe '
        'the closure as temporary. No source reviewed contradicts that.</p>'
        f'<p><b>Rigor · {rigor}</b> The paper reads a stated hope as a commitment to reopen by spring. '
        'The sources support the weaker statement.</p>', encoding="utf-8")
    info = {"id": plan["paper"], "roles": "Fictional example with illustrative judgments.",
            "report": report.relative_to(directory).as_posix(),
            "lead": "How did officials describe the harbor closure?",
            "intro": "Officials called the closure temporary and hoped to reopen by spring.",
            "setting": "The fictional study draws on 21 interviews, council minutes and one newspaper report.",
            "claims": {"C1": {
                "name": "Officials presented the closure as temporary.",
                "description": "The paper quotes the harbor master as promising to reopen by spring. "
                               "The newspaper report prints a hope, and the abstract overcounts the interviews.",
                "location": "Page 4 and the abstract",
                "reasons": ["The three cited sources were found. One quotation and one count differ from them.",
                            "Council minutes and the fieldwork log support the same account.",
                            "The sources support a hope to reopen. They do not support a commitment."]}}}
    if handoff:
        info["handoff"] = "Papers/P001"
        info["package_kind"] = PACKAGE_KIND
    links = {paper["year"] + " " + paper["name"]: info}
    ledger = {"papers": [dict({k: v for k, v in paper.items() if k not in ("year", "name")}, id=plan["paper"],
                              plan="plan.json", review_mode="demo")]}
    for name, value in (("plan", plan), ("checks", checks), ("claims", ledger), ("links", links), ("card", card)):
        (records / (name + ".json")).write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding="utf-8")
    build(card, links, directory, records / "claims.json")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path)
    example(cli.parse_args().directory)
