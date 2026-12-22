"""Trusted, server-selected synthetic grants. UI role choices have no authority."""

from dataclasses import dataclass
import re

from fleet_claims import ROUTES, REPORTERS, INDEPENDENT, OWNER
from fleet_results import UNITS

from .ledger import ensure

TEAMS = frozenset(UNITS)
DESKS = frozenset(
    name for groups in ROUTES.values() for name in groups if name != "Shift lead"
)
REPORT = dict(zip(("mechanic", "lead", "manager"), REPORTERS, strict=True))
READS = frozenset({"status", "changes", "dispatch", "decisions", "guide"})
PERMISSIONS = {
    "manager": READS | {"reasons", "submit", "results", "audit"},
    "mechanic": {
        "status",
        "dispatch",
        "decisions",
        "reasons",
        "submit",
        "results",
        "changes",
    },
    "lead": {
        "status",
        "dispatch",
        "decisions",
        "reasons",
        "submit",
        "results",
        "changes",
    },
    "desk": {"status", "reasons", "submit"},
    "reviewer": {"status", "reasons", "submit"},
    "consumer": READS,
}
SUBJECT = re.compile(r"[A-Za-z0-9._-]{1,80}")


@dataclass(frozen=True)
class Grant:
    role: str
    team: str = ""
    bemsid: str = ""
    desk: str = ""

    def __post_init__(self):
        ensure(self.role in PERMISSIONS, 403, "unsupported_role")
        ensure(
            (self.team in TEAMS if self.role in ("lead", "mechanic") else not self.team)
            and (self.desk in DESKS if self.role == "desk" else not self.desk)
            and (
                SUBJECT.fullmatch(self.bemsid)
                if self.role == "mechanic"
                else not self.bemsid
            ),
            403,
            "invalid_grant",
        )

    def authorize(self, operation, channel):
        ensure(operation in PERMISSIONS[self.role], 403, "forbidden")
        if channel in ("mcp", "acp"):
            ensure(
                operation in READS and self.role in ("manager", "consumer"),
                403,
                "agent_read_forbidden",
            )

    def sees(self, case):
        if self.role in ("manager", "reviewer"):
            return True
        if self.role == "desk":
            return self.desk in case["routed_to"]
        return self.team and (
            self.team == case["affected"]["team"]
            or (
                self.role == "lead"
                and case["source"]
                and self.team == case["source"]["team"]
            )
        )

    def can_report(self, assignment):
        return (
            self.role in REPORT
            and (not self.team or assignment.team == self.team)
            and (self.role != "mechanic" or self.bemsid in assignment.bemsids)
        )

    def actor(self, action, case):
        if action in ("report", "observe"):
            ensure(self.role in REPORT, 403, "report_forbidden")
            return REPORT[self.role]
        ensure(self.sees(case), 403, "case_forbidden")
        if action in ("approve", "deny", "reverse"):
            ensure(self.role == "reviewer", 403, "independent_review_required")
            return INDEPENDENT
        if action == "acknowledge":
            ensure(
                self.role == "lead"
                and case["source"]
                and self.team == case["source"]["team"],
                403,
                "owner_only",
            )
            return OWNER
        ensure(action in ("confirm", "decline"))
        if self.role == "lead" and self.team == case["affected"]["team"]:
            return "Shift lead"
        ensure(self.role == "desk", 403, "technical_review_required")
        return self.desk
