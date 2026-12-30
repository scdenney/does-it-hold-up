"""Fictional qualitative examples. Run with python -B scripts/test_qualitative.py."""
from copy import deepcopy
import unittest

from check_designs import CATALOG, assess

QUALITATIVE = ("source", "quotation", "citation", "interview", "document", "chronology", "case")
# The paper's side and the source's side agree in the clean record.
PAIRS = {
    "source.locate": 3,
    "source.content": "The report says the plan will be finished by spring",
    "source.weight": "Two newspaper reports and one interview",
    "quotation.wording": "The plan will be finished by spring",
    "quotation.context": "Minister to the assembly on 3 March",
    "citation.attribution": "Finds lower turnout in border districts",
    "citation.standing": "No correction or retraction found",
    "interview.count": [24, 3],
    "interview.selection": "Recruited through two associations, four refusals",
    "interview.attribution": "Municipal official, transcript 7",
    "document.provenance": "Second edition, 4 March",
    "document.translation": "finished",
    "chronology.dates": ["2019-03-03", "2019-04-10"],
    "chronology.sequence": "Speech precedes the vote",
    "case.selection": "Both towns were chosen before the vote",
    "case.rival": "Budget cuts would predict the same vote in the inland town, which did not occur",
}


def example():
    plan = dict(paper="Fiction Q", version="1", revision=1, date="2026-12-24", track="qualitative",
                main_claims=["C1"],
                tests=[dict(id="speech", claims=["C1"], input="Newspaper report of the speech",
                            rule="The quoted sentence appears in the report as printed",
                            designs=["source", "quotation", "document"]),
                       dict(id="fieldwork", claims=["C1"], input="Interview log",
                            rule="Counts and roles in the paper match the log", designs=["interview"]),
                       dict(id="argument", claims=["C1"], input="Dated events and cited studies",
                            rule="The order of events supports the account",
                            designs=["chronology", "case", "citation"])])
    record = assess(plan)
    checks = [dict(id=key, case=case, status="verified", finding="Agreement",
                   independent="Second reading of the source", evidence="reading log",
                   pair=[deepcopy(PAIRS[case]), deepcopy(PAIRS[case])])
              for key, cases in record["required"].items() for case in cases]
    trace = dict(plan_sha256=record["plan_sha256"], checks=checks, attempts=[], anomalies=[],
                 starting_point="Fictional report, interview log and event list",
                 favorable_review="Reread the quoted passage in the original",
                 consequential_review="Searched for a rival account in the same sources")
    return plan, trace


def case(trace, name):
    return next(r for r in trace["checks"] if r["case"] == name)


def faulty(name, printed):
    """The paper prints something the source does not hold."""
    plan, trace = example()
    case(trace, name)["pair"][0] = printed
    return plan, trace


def repaired(plan, trace, name):
    row = case(trace, name)
    row.update(status="repaired", issue="E1", paired="Printed and source passages",
               effect="The claim is weaker than printed.")
    trace["anomalies"].append(dict(id="E1", test=row["id"], status="resolved", signal="Paper and source differ",
                                   resolution="Use the source wording", evidence="reading log"))
    return plan, trace


class QualitativeTests(unittest.TestCase):
    def test_catalog_has_each_qualitative_rule(self):
        for tag in QUALITATIVE:
            self.assertGreaterEqual(len(CATALOG["rules"][tag]["cases"]), 2, tag)
        self.assertEqual(set(PAIRS), {f"{tag}.{name}" for tag in QUALITATIVE
                                      for name in CATALOG["rules"][tag]["cases"]})

    def test_clean_record(self):
        plan, trace = example()
        result = assess(plan, trace)
        self.assertEqual((result["status"], result["open_judgments"], result["changes"]), ("covered", [], []))
        self.assertEqual(set(assess(plan)["required"]["speech"]),
                         {k for k in PAIRS if k.split(".")[0] in ("source", "quotation", "document")})

    def test_each_rule_catches_a_fault(self):
        faults = {
            "source.content": "The report says the plan was finished",
            "source.weight": "Three newspaper reports",
            "quotation.wording": "The plan was finished by spring",
            "quotation.context": "Minister to reporters on 3 March",
            "citation.attribution": "Finds lower turnout everywhere",
            "citation.standing": "Corrected in 2021",
            "interview.count": [27, 3],
            "interview.selection": "Random sample of residents",
            "interview.attribution": "Mayor, transcript 7",
            "document.provenance": "First edition, 3 March",
            "document.translation": "promised",
            "chronology.dates": ["2019-04-10", "2019-03-03"],
            "chronology.sequence": "Vote precedes the speech",
            "case.selection": "Both towns were chosen after the vote",
            "case.rival": "No rival account considered",
        }
        self.assertEqual(set(faults) | {"source.locate"}, set(PAIRS))
        for name, printed in faults.items():
            with self.subTest(name):
                plan, trace = faulty(name, printed)
                # A difference cannot pass as agreement.
                self.assertRaisesRegex(ValueError, "Unequal", assess, plan, trace)
                # Recorded as a correction, it stays in the record as a change.
                result = assess(*repaired(plan, trace, name))
                self.assertEqual((result["status"], len(result["changes"])), ("covered", 1))

    def test_unretrieved_source_stays_open(self):
        plan, trace = example()
        row = case(trace, "source.locate")
        row["pair"] = [3, 2]
        self.assertRaisesRegex(ValueError, "Unequal", assess, plan, trace)
        row["pair"] = [2, 3]
        self.assertRaisesRegex(ValueError, "cited and the number retrieved", assess, plan, trace)
        row["pair"] = [3.0, 3.0]
        self.assertRaisesRegex(ValueError, "cited and the number retrieved", assess, plan, trace)
        row.update(pair=[3, 2], status="open", issue="lost", follow_up="Ask the archive for the 1998 bulletin")
        trace["anomalies"].append(dict(id="lost", test="speech", status="open", signal="One source not found",
                                       resolution="Ask the archive for the 1998 bulletin"))
        result = assess(plan, trace)
        self.assertEqual(result["status"], "unfinished")
        self.assertEqual(result["open_judgments"], ["C1/reproducibility", "C1/rigor", "C1/robustness"])
        # The author can narrow the gap to traceability with a recorded reason.
        plan["tests"][0]["dimensions"] = ["reproducibility", "robustness"]
        trace["plan_sha256"] = assess(plan)["plan_sha256"]
        trace["anomalies"][0].update(open_dimensions=["reproducibility"],
                                     scope_reason="Two retrieved reports carry the same sentence.")
        self.assertEqual(assess(plan, trace)["open_judgments"], ["C1/reproducibility"])

    def test_evidence_must_match_its_kind(self):
        for name, pair, message in (
                ("quotation.wording", [12, 12], "as printed and as found"),
                ("document.translation", [["finished", 1], ["finished", 1]], "as printed and as found"),
                ("interview.count", ["24 interviews", "24 interviews"], "fieldwork record"),
                ("interview.count", [[24, 3], [24]], "fieldwork record"),
                ("interview.count", [[-1], [-1]], "fieldwork record"),
                ("chronology.dates", ["2019-03-03", "2019-03-03"], "same order"),
                ("chronology.dates", [["2019-03-03"], ["2019-03-03", "2019-04-10"]], "same order")):
            with self.subTest(name=name, pair=pair):
                plan, trace = example()
                case(trace, name)["pair"] = pair
                self.assertRaisesRegex(ValueError, message, assess, plan, trace)
        plan, trace = example()
        case(trace, "interview.count")["pair"] = [24, 24]
        self.assertEqual(assess(plan, trace)["status"], "covered")

    def test_base_rule_follows_the_track(self):
        plan, _ = example()
        plan["tests"][0]["designs"] = ["quotation", "document"]
        self.assertRaisesRegex(ValueError, "Include source", assess, plan)
        plan, _ = example()
        del plan["track"]
        self.assertRaisesRegex(ValueError, "Include core", assess, plan)
        plan["track"] = "mixed"
        self.assertRaisesRegex(ValueError, "Unknown track", assess, plan)
        plan, _ = example()
        plan["tests"] = plan["tests"][:1]
        plan["tests"][0]["designs"] = ["source"]
        self.assertRaisesRegex(ValueError, "custom check", assess, plan)

    def test_numerical_plan_can_add_qualitative_rules(self):
        plan = dict(paper="Fiction", version="1", revision=1, date="2026-12-24", main_claims=["C1"],
                    tests=[dict(id="survey", claims=["C1"], input="Survey and follow-up interviews",
                                rule="Estimate and quoted respondents", designs=["core", "interview", "quotation"])])
        cases = assess(plan)["required"]["survey"]
        self.assertTrue({"core.sample", "interview.count", "quotation.wording"} <= set(cases))


if __name__ == "__main__":
    unittest.main()
