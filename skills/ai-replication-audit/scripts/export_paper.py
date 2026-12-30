"""Export one paper from final review decisions and checked, contextual prose."""
import argparse
from datetime import date
import json
from pathlib import Path
import re
import stat
from tempfile import TemporaryDirectory

from check_package import checked_root, inventory, pairs, relative, require, strings, text
from check_trace import digest, regular_file
from native_package import package_folder, write_native
from read_review import IMPACT_LABEL, review
from receipts import checksum, receipt, reviewed_scripts, snapshot

SECTIONS = {"Major issue": "Major issues", "Minor issue": "Minor issues",
            "Labeling error": "Labeling issues"}
DIMENSIONS = ("R1", "R2", "R3")


def read(path):
    require(stat.S_ISREG(checked_root(path).st_mode), "Use a regular local file")
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=pairs)


def eligible(spec, root):
    """Read decisions separately. No response text goes into either document."""
    if "review" in spec:
        relative(spec["review"])
        source = root / spec["review"]
        checked_root(source)
        doc = review(source, only=spec["paper"], include=True, identity=True)
        paper = doc["papers"][spec["paper"]]
        from bind_review import check_bound
        check_bound(source, spec["paper"], paper["responses"])
        require(doc["revision"] == spec["revision"], "Review changed. Reconcile decisions first")
        require(paper["doi"] == spec["doi"] and paper["title"] == spec["title"],
                "Check the review title and DOI")
        return {row["item"]: (IMPACT_LABEL[row["impact"]], row) for row in paper["responses"]
                if (row["agreed_edit"] or (row["impact"] == "label" and row.get("autoLog") is True
                                          and row.get("required") is False))
                and not row.get("flag") and not row.get("withheld")
                and row.get("correction", {}).get("state") != "pending"}

    # For a previously reconciled audit, use only entries with a final disposition.
    relative(spec["checks"])
    doc = read(root / spec["checks"])
    require(doc["as_of"] == spec["as_of"] and doc["doi"] == spec["doi"]
            and doc.get("paper", spec["paper"] if spec["doi"] else None) == spec["paper"],
            "Wrong audit, date or DOI")
    rows = doc["checks"]
    strings([row["id"] for row in rows])
    selected = {}
    for row in rows:
        entry = row.get("erratum")
        if not entry or entry.get("status") not in ("agreed", "automatic"):
            continue
        require(row["category"] in SECTIONS and text(entry["text"])
                and entry.get("id", row["id"]) == row["id"], "Check the final correction")
        require(entry["status"] != "automatic" or row["category"] == "Labeling error",
                "Only verified labeling errors can be automatic in a final record")
        require(not row.get("flag") and row.get("correction", {}).get("state") != "pending",
                "Resolve flagged or pending corrections in the audit first")
        selected[row["id"]] = (row["category"], row)
    return selected


def issue_dimensions(entry, sources):
    """Tag the problem, which may concern fewer dimensions than the audit tested."""
    evidence = [strings(row.get("dimensions", [])) for row in sources]
    available = set().union(*evidence)
    require(available and available <= set(DIMENSIONS) and all(evidence),
            "Identify the checked dimensions in the source record for every issue")
    if "dimensions" in entry:
        chosen = strings(entry["dimensions"])
    else:
        require(len(available) == 1, "Choose the dimensions affected by this issue")
        chosen = available
    require(chosen and chosen <= available and all(chosen & checked for checked in evidence),
            "Choose a verified dimension for each issue in this entry")
    return [key for key in DIMENSIONS if key in chosen]


def major_summary(parts, selected):
    """Check the private evidence links. The reviewer verifies the substantive consequence."""
    major = {key: row for key, (category, row) in selected.items() if category == "Major issue"}
    if not major:
        # An empty list or legacy free text cannot establish what the paper found.
        if isinstance(parts, dict):
            if selected:
                require(set(parts) == {"ids", "text"} and strings(parts["ids"]) == set(selected),
                        "Link the main-finding summary to the exact set of included issues")
            else:
                require(set(parts) == {"ids", "text", "approved"} and parts["ids"] == []
                        and parts["approved"] is True,
                        "Get separate author approval for a summary with no listed issues")
            require(text(parts["text"]) and not re.search(r"[\r\n]", parts["text"]),
                    "State which main findings hold and any qualification")
            return parts["text"].strip()
        require(parts == [] or isinstance(parts, str), "No major issues qualify for this summary")
        if not selected:
            return "No issues are listed here."
        return "The issues listed here leave the main findings unchanged."

    require(isinstance(parts, list), "Link each summary point to the affected main claims and checks")
    used, sentences = set(), []
    for part in parts:
        require(isinstance(part, dict) and set(part) == {"ids", "claims", "dimensions", "text"},
                "Give the correction IDs, main claims, affected checks and consequence")
        ids, claims, dims = (strings(part[k]) for k in ("ids", "claims", "dimensions"))
        require(ids and ids <= major.keys() and ids.isdisjoint(used),
                "Only final major corrections belong in the summary, each once")
        require(claims and claims == {major[key].get("claim") for key in ids},
                "Match the affected main claims to the corrections")
        available = [set(major[key].get("dimensions", [])) for key in ids]
        require(dims and dims <= {"R1", "R2", "R3"} and dims <= set().union(*available)
                and all(dims & checks for checks in available), "Identify a relevant check for every correction")
        require(text(part["text"]) and not re.search(r"[\r\n]", part["text"]),
                "Explain what changes for the main finding")
        sentences.append(part["text"].strip())
        used.update(ids)
    require(used == major.keys(), "Explain every major correction or review its classification")
    return " ".join(sentences)


def prepare(spec, root):
    fields = {"paper", "as_of", "title", "author", "journal", "doi", "summary", "entries", "replication"}
    require(set(spec) - {"data_credit", "track"} == fields | ({"review", "revision"} if "review" in spec else {"checks"}),
            "Use the handoff fields and exactly one decision source")
    require(spec.get("track", "quantitative") in ("quantitative", "qualitative"), "Unknown track")
    for name in ("paper", "title", "author", "journal"):
        require(text(spec[name]) and not re.search(r"[\r\n]", spec[name]), "Check " + name)
    require(date.fromisoformat(spec["as_of"]).isoformat() == spec["as_of"], "Use YYYY-MM-DD")
    require(spec["doi"] == "" or re.fullmatch(r"10\.\d{4,9}/[^\s<>]+", spec["doi"]),
            "Supply the bare DOI or an empty string")
    selected = eligible(spec, root)
    entries, seen = [], set()
    for entry in spec["entries"]:
        require(set(entry) - {"tables", "dimensions"} == {"ids", "heading", "location", "body"},
                "Supply source IDs, dimensions, heading, location, contextual correction and optional tables")
        ids = strings(entry["ids"])
        require(ids and ids <= selected.keys() and ids.isdisjoint(seen),
                "An entry is repeated, unresolved or absent from the final decisions")
        seen.update(ids)
        categories = {selected[key][0] for key in ids}
        require(len(categories) == 1, "Group only corrections of the same kind")
        for name in ("heading", "location", "body"):
            require(text(entry[name]) and (name == "body" or "\n" not in entry[name]),
                    "Check the correction " + name)
        for rows in entry.get("tables", []):
            require(isinstance(rows, list) and len(rows) >= 2 and rows[0] and
                    all(isinstance(row, list) and len(row) == len(rows[0]) and
                        all(isinstance(cell, str) and "\n" not in cell for cell in row) for row in rows),
                    "Use a rectangular table of formatted strings, including a header and data")
        dims = issue_dimensions(entry, [selected[key][1] for key in ids])
        entries.append((SECTIONS[categories.pop()], dict(entry, dimensions=dims)))
    require(seen == selected.keys(), "Cover every final correction exactly once")
    entries.sort(key=lambda item: list(SECTIONS.values()).index(item[0]))
    return major_summary(spec["summary"], selected), entries


def freeze_handoff(path):
    """Save the checked draft and native file fingerprints privately before export."""
    return _stage(Path(path), None)


def export(path, destination):
    """Install only the three deliverables on success."""
    _stage(Path(path), Path(destination))


def _stage(path, destination):
    spec = read(path)
    freezing = destination is None
    require(not freezing or "review" in spec, "Freeze a handoff linked to a saved review")
    if "review" in spec:
        relative(spec["review"])
        source = path.parent / spec["review"]
        frozen = snapshot(source)
    summary, entries = prepare(spec, path.parent)
    ids = {key for _, entry in entries for key in entry["ids"]}
    replication = spec["replication"]
    require(isinstance(replication, dict), "Specify a replication package")
    replication = dict(replication)
    inputs = path.parent
    if "source" in replication:
        name = replication.pop("source")
        relative(name)
        inputs = inputs / name
    if "review" in spec or "manual" in replication or any(
            "items" in row or "technical" in row for row in replication.get("scripts", [])):
        replication = reviewed_scripts(replication, ids)
    # Older handoffs always used the updated folder, even for an unchanged script.
    folder = package_folder(replication.get("kind", "updated"))
    parent = path.parent if freezing else destination.parent
    require(stat.S_ISDIR(checked_root(parent).st_mode), "Use an existing parent folder")
    if not freezing:
        relative(destination.name)
        require(not destination.exists() and not destination.is_symlink(), "Choose a new paper folder")
    from render_errata import render
    with TemporaryDirectory(dir=parent) as tmp:
        package = Path(tmp) / "paper"
        package.mkdir(mode=0o700)
        write_native(replication, inputs, package / folder)
        render(spec, summary, entries, package)
        if "review" in spec:
            from disclosure import check_package_disclosure
            check_package_disclosure(source, spec["paper"], package)
            # Hash only the permitted copies. Never follow an excluded original or hash
            # an entire private source folder. Rendered PDF bytes can vary across systems.
            files = {name: checksum(package / folder / name) for name in inventory(package / folder)}
            record = dict(handoff_sha256=digest(spec), files=files, **frozen)
            prefix = path.stem + ".reviewed-"
            sidecar = path.with_name(prefix + digest(record) + ".json")
            if freezing:
                require(snapshot(source) == frozen and digest(read(path)) == record["handoff_sha256"],
                        "The review or handoff changed during preparation. Check the revised draft.")
                if not sidecar.exists():
                    with sidecar.open("x", encoding="utf-8") as out:
                        json.dump(record, out, indent=2, sort_keys=True)
            if (freezing or (source.parent.parent / "claims.json").exists()
                    or any(p.name.startswith(prefix) for p in path.parent.iterdir())):
                require(sidecar.is_file() and read(regular_file(sidecar)) == record,
                        "Missing or stale handoff. Review the text and package files, then run --freeze.")
            if freezing:
                return sidecar
            receipt(source, frozen, package, spec["paper"], spec["revision"],
                    replication.get("kind", "updated"), ids, as_of=spec["as_of"], save=True)
        package.rename(destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", action="store_true", help="Record the checked draft privately")
    parser.add_argument("handoff", type=Path, help="Private JSON beside the prepared input files")
    parser.add_argument("destination", type=Path, nargs="?", help="Fresh folder under Papers")
    args = parser.parse_args()
    try:
        if args.freeze:
            if args.destination:
                parser.error("Omit the destination when freezing the reviewed handoff")
            freeze_handoff(args.handoff)
            print("Recorded the reviewed draft and package files beside the private handoff.")
        else:
            if not args.destination:
                parser.error("Choose a fresh destination for the export")
            export(args.handoff, args.destination)
            print("Prepared the errata and replication folder. Verify both documents and test the package separately.")
    except ImportError as error:
        parser.error(f"Check the local skill dependencies, including ReportLab. {error}")
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))
