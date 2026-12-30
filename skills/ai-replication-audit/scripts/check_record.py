"""Join the pre-run occurrence list to fresh reviewed results. Private output only."""
import argparse, csv, html, json, re
from pathlib import Path
from datetime import date
from decimal import Decimal, ROUND_HALF_EVEN, ROUND_HALF_UP
from check_trace import digest, read


def require(test, message):
    if not test:
        raise ValueError(message)


def token(s):
    require(isinstance(s, str) and re.fullmatch(r"[A-Za-z0-9][\w.-]*", s), "Expected a stable ID")
    return s


def nonempty(s):
    require(isinstance(s, str) and s.strip(), "Expected a nonempty text field")
    return s


def indexed(rows, key="id"):
    result = {}
    for row in rows:
        k = token(row[key])
        require(k not in result, "Duplicate ID " + k)
        result[k] = row
    return result


def from_coppock(table, errata=None):
    """Keep these inputs as evidence, never as ratings. CSV values stay strings."""
    def read(path, required):
        with Path(path).open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            require(reader.fieldnames and required <= set(reader.fieldnames)
                    and len(set(reader.fieldnames)) == len(reader.fieldnames), "Unexpected CSV header")
            rows = list(reader)
            require(all(None not in r and None not in r.values() for r in rows), "Malformed CSV row")
            return rows
    rows = read(table, {"paper_id","claim_id","location","value_paper","value_script","value_rewrite"})
    require(rows and len({nonempty(r["paper_id"]) for r in rows}) == 1, "Expected one paper")
    ids = [nonempty(r["claim_id"]) for r in rows]
    require(len(ids) == len(set(ids)), "Duplicate claim_id in source table")
    issues = read(errata, {"entry","location","claim_ids","published","corrected"}) if errata else []
    entry = [nonempty(r["entry"]) for r in issues]
    require(len(entry)==len(set(entry)), "Duplicate correction ID")
    return {"source_rows":rows, "source_errata":issues, "review_required":True}


def numeric(p, check):
    """Use the published units and trailing digits. Never search for a nearby match."""
    spec = p["numeric"]
    units = spec["units"]
    rule = spec["rounding"]
    require(isinstance(units,str) and rule in ("half_even", "half_up"), "Check units or rounding")
    target = p["printed"].removesuffix(units).replace("−", "-")
    require(re.fullmatch(r"[+-]?(?:[0-9]+(?:[.][0-9]+)?|[.][0-9]+)", target)
            and p["printed"].endswith(units), "Invalid printed numeric field")
    quantum = Decimal(target)
    mode = ROUND_HALF_UP if rule == "half_up" else ROUND_HALF_EVEN
    result = {}
    for name in ("original","maintained","independent"):
        value = check.get("raw",{}).get(name)
        if value is None:
            require(check.get(name) is None, "Missing unrounded " + name)
            continue
        require(isinstance(value, str) and Decimal(value).is_finite(), "Supply finite decimal strings")
        rounded = Decimal(value).quantize(quantum, rounding=mode)
        display = p["printed"] if rounded == quantum else format(rounded, "f") + units
        require(check.get(name, display) == display, "Inconsistent " + name + " display")
        result[name] = display
    if check["status"] == "agrees":
        require(set(result)=={"original","maintained","independent"}
                and all(v == p["printed"] for v in result.values()), "Explain each numerical discrepancy")
    return dict(check, **result)


def compare(plan, run):
    require(plan["scope"] == "main", "Unknown scope")
    require(run["plan_sha256"] == digest(plan), "Review amended plan before comparing")
    require(nonempty(plan["paper"]) == run["paper"], "Wrong paper")
    main = [token(c) for c in plan["main_claims"]]
    require(main and len(main)==len(set(main)), "Main claim IDs must be unique")
    planned, seen = indexed(plan["occurrences"]), indexed(run["checks"])
    require(set(seen) <= set(planned), "Unplanned IDs. Review and date any plan amendments.")
    linked = set()
    issues, output = {}, []
    for k,p in planned.items():
        ids = p["claims"]
        require(isinstance(ids,list) and all(token(c) for c in ids)
                and len(ids)==len(set(ids)), "Bad claim mapping for "+k)
        require(set(ids)<=set(main) and ids, "Check claim mapping for "+k)
        linked.update(ids)
        printed = nonempty(p["printed"])
        check = seen.get(k, {"status":"open","why":"No returned check"})
        if "numeric" in p:
            check = numeric(p, check)
        status = check["status"]
        require(status in ("agrees","compatible","correction","choice","open"), "Unknown status "+k)
        old, new = check.get("original"),check.get("maintained")
        for val in (old,new):
            if val is not None:
                nonempty(val)
        why = nonempty(check["why"])
        if status != "open":
            nonempty(check["evidence"])
            require(old is not None or new is not None, "Missing result for "+k)
        if status=="agrees":
            require(printed == new == old, "Explain unequal displays for "+k)
        eid = check.get("issue")
        if status=="correction":
            token(eid)
            require(new is not None and new.strip()!=printed.strip(), "No visible correction for "+k)
            for field in ("belief","reuse"):
                nonempty(check[field])
            require(check.get("page_checked") is True, "Verify the rendered page for "+k)
            issues.setdefault(eid,[]).append(k)
        else:
            require(eid is None, "Stale correction for "+k)
        output.append(dict(id=k,claims=ids,independent=check.get("independent"),raw=check.get("raw"),location=nonempty(p["location"]),printed=printed,
                           original=old,maintained=new,status=status,issue=eid,why=why,
                           evidence=check.get("evidence"),belief=check.get("belief"),reuse=check.get("reuse")))
    require(linked == set(main), "At least one main claim lacks a location")
    return dict(paper=plan["paper"],scope=plan["scope"],main_claims=len(main),planned=len(planned),
                main_ids=main,plan_sha256=run["plan_sha256"],
                checked=sum(r["status"]!="open" for r in output),
                open=[r["id"] for r in output if r["status"]=="open"],
                issues=issues,occurrences=output)


def errata(record, plan):
    """A private index of verified corrections only, grouped by underlying issue."""
    require(record["plan_sha256"] == digest(plan), "Changed source plan")
    by_id = indexed(record["occurrences"])
    entries = []
    for issue, keys in record["issues"].items():
        changes = []
        for key in keys:
            row = by_id[key]
            require(row["status"] == "correction" and row["issue"] == issue, "Review issue links")
            changes.append({k:row[k] for k in ("id","location","claims","printed","original",
                                                "maintained","why","belief","reuse","evidence")})
        entries.append({"issue":issue,"occurrences":changes})
    return dict(private=True, paper=record["paper"], generated=date.today().isoformat(),
                source={k:plan[k] for k in ("title","doi","version","date") if plan.get(k)},
                plan_sha256=record["plan_sha256"], checked=record["checked"], planned=record["planned"],
                open=record["open"], corrections=entries)


def save_record(folder, record, plan):
    for name, value in (("record",record), ("errata",errata(record,plan))):
        with (folder/(name+".json")).open("x",encoding="utf-8") as f:
            json.dump(value,f,ensure_ascii=False,indent=2)


def render(record, *, reader=False, audit_date=None, version=None, track=None):
    def h(x):
        return html.escape(str(x) if x is not None else "Unavailable")
    notice = ("The author has the final say on which findings and corrections appear. "
              "Grades reflect all assessed main claims." if reader else "Private comparison · Review required")
    count = str(record["main_claims"]) + (" main claim" if record["main_claims"] == 1 else " main claims")
    s = ['<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
         '<meta name="robots" content="noindex,nofollow"><title>Does It Hold Up? · Evidence</title>',
         '<style>body{max-width:54rem;margin:auto;padding:1rem;font:1rem/1.55 system-ui;color:#173842;overflow-wrap:anywhere}h1,h2{font-family:Georgia,serif}article{border-top:1px solid #a9bfbe}small{color:#365c60}b{color:#006058}</style>',
         '<small>Does It Hold Up?</small><h1>'+h(record["paper"])+'</h1><p>'+notice+'</p>',
         '<p>Scope · '+h(record["scope"])+' &nbsp; · &nbsp; '+count+'</p>']
    if audit_date and version:
        s.append("<p>Audit date · " + h(audit_date) + " &nbsp; · &nbsp; Method version · " + h(version) + "</p>")
    for r in record["occurrences"]:
        label = ", ".join(r["claims"]) or "Additional detail"
        tag = label + " · " + r["status"]
        if not reader:
            tag = r["id"] + " · " + tag + " " + (r["issue"] or "")
        s.append('<article><h2>'+h(r["location"])+'</h2><small>'+h(tag)+'</small>')
        # Fork: a qualitative record compares the page with its source, not with a rerun.
        first, kept = ("Source as found", "Corrected text") if track == "qualitative" else ("Original run", "Maintained")
        fields = (("printed", "Printed"), ("original", first), ("maintained", kept),
                  ("independent", "Independent check"), ("why", "Explanation"),
                  ("belief", "What still holds?"), ("reuse", "What changes for reuse?"))
        if not reader:
            fields += (("evidence", "Check"),)
        for key, title in fields:
            if r[key] is not None or key in ("original", "maintained"):
                s.append("<p><b>"+title+"</b> &nbsp;"+h(r[key])+"</p>")
        s.append("</article>")
    return "\n".join(s)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    subs=ap.add_subparsers(required=True,dest="action")
    imp=subs.add_parser("import")
    imp.add_argument("table"); imp.add_argument("out",type=Path); imp.add_argument("--errata")
    freeze=subs.add_parser("freeze")
    freeze.add_argument("plan",type=Path)
    build=subs.add_parser("compare")
    build.add_argument("plan",type=Path); build.add_argument("run",type=Path); build.add_argument("out",type=Path)
    args=ap.parse_args()
    if args.action=="freeze":
        print(digest(read(args.plan)))
        raise SystemExit(0)
    if args.action=="import":
        record=from_coppock(args.table,args.errata)
    else:
        plan=read(args.plan)
        record=compare(plan,read(args.run))
    args.out.mkdir(parents=True,exist_ok=False)
    if args.action=="compare":
        save_record(args.out,record,plan)
        (args.out/"index.html").write_text(render(record),encoding="utf8")
        if record["open"]:
            print("Open checks remain. Inspect the record.")
            raise SystemExit(1)
    else:
        (args.out/"record.json").write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding="utf8")
