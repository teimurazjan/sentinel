"""Illustrative classroom rules for synthetic reports. No live data is collected."""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Finding:
    evidence: str
    base: str
    advice: str


class Incident(Protocol):
    def analyze(self) -> Finding: ...


@dataclass(frozen=True)
class Phishing:
    interaction: str

    def analyze(self):
        rules = {
            "received": Finding("Message received", "Low",
                                "Confirm that nobody interacted with the message."),
            "clicked": Finding("Link opened", "Medium", "Review the affected session."),
            "submitted": Finding("Credentials submitted", "High",
                                 "Review account activity and revoke affected sessions."),
        }
        if self.interaction not in rules:
            raise ValueError("Select what happened to the message.")
        return rules[self.interaction]


@dataclass(frozen=True)
class BruteForce:
    attempts: int

    def analyze(self):
        if not 1 <= self.attempts <= 100000:
            raise ValueError("Enter 1 to 100,000 failed sign-ins.")
        evidence = f"{self.attempts:,} failed sign-ins in 10 min"
        if self.attempts < 10:
            return Finding(evidence, "Low", "Check for typing errors or a stale password.")
        if self.attempts < 50:
            return Finding(evidence, "Medium", "Verify the login attempts with the owner.")
        return Finding(evidence, "High", "Review sign-ins and check for an unexpected success.")


@dataclass(frozen=True)
class Malware:
    signal: str

    def analyze(self):
        rules = {
            "blocked": Finding("File blocked before execution", "Low",
                               "Check the quarantine record and file origin."),
            "detected": Finding("Suspicious file detected", "Medium",
                                "Review the endpoint alert and verify file ownership."),
            "executed": Finding("Execution confirmed", "High",
                                "Request endpoint isolation and preserve the incident logs."),
        }
        if self.signal not in rules:
            raise ValueError("Select an endpoint observation.")
        return rules[self.signal]


@dataclass(frozen=True)
class UnauthorizedAccess:
    signal: str

    def analyze(self):
        rules = {
            "denied": Finding("Access denied", "Low",
                              "Check the access policy and the user's assigned role."),
            "unusual": Finding("Unrecognized sign-in", "Medium",
                               "Confirm the sign-in with the account owner."),
            "confirmed": Finding("Unauthorized access confirmed", "High",
                                 "Revoke unexpected sessions and review recent activity."),
        }
        if self.signal not in rules:
            raise ValueError("Select an access observation.")
        return rules[self.signal]


# Strategy: the same evidence can be assessed under either impact policy.
class RiskPolicy(Protocol):
    def priority(self, base: str) -> str: ...


class Standard:
    def priority(self, base):
        return base


class Privileged:
    def priority(self, base):
        return {"Low": "Low", "Medium": "High", "High": "Critical"}[base]


# Factory Method: subclasses decide which product the common workflow uses.
class Intake(ABC):
    @abstractmethod
    def create_incident(self, value: str) -> Incident:
        pass

    def evaluate(self, value: str, policy: RiskPolicy):
        incident = self.create_incident(value)
        finding = incident.analyze()
        return finding, policy.priority(finding.base)


class PhishingIntake(Intake):
    label = "Phishing"
    field = "interaction"
    prompt = "Interaction"
    choices = {"received": "Message received", "clicked": "Link opened",
               "submitted": "Credentials submitted"}

    def create_incident(self, value):
        return Phishing(value)


class BruteForceIntake(Intake):
    label = "Brute force"
    field = "attempts"
    prompt = "Failed sign-ins in 10 minutes"
    choices = {}

    def create_incident(self, value):
        if not value.isascii() or not value.isdecimal() or len(value) > 6:
            raise ValueError("Use a whole number of failed sign-ins.")
        return BruteForce(int(value))


class MalwareIntake(Intake):
    label = "Malware"
    field = "endpoint"
    prompt = "Endpoint observation"
    choices = {"blocked": "File blocked before execution", "detected": "Suspicious file detected",
               "executed": "Execution confirmed"}

    def create_incident(self, value):
        return Malware(value)


class AccessIntake(Intake):
    label = "Unauthorized access"
    field = "access"
    prompt = "Access observation"
    choices = {"denied": "Access denied", "unusual": "Unrecognized sign-in",
               "confirmed": "Unauthorized access confirmed"}

    def create_incident(self, value):
        return UnauthorizedAccess(value)


INTAKES = {
    "phishing": PhishingIntake(), "brute_force": BruteForceIntake(),
    "malware": MalwareIntake(), "unauthorized_access": AccessIntake(),
}


def evaluate(kind, value, privileged=False):
    if kind not in INTAKES:
        raise ValueError("Unknown category")
    policy = Privileged() if privileged else Standard()
    return INTAKES[kind].evaluate(value, policy)


def assess(kind, value, privileged=False):
    """Preserve the small baseline API to check the refactor."""
    finding, priority = evaluate(kind, value, privileged)
    return priority, finding.advice
