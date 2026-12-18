"""First pass: one function that chooses a response and assigns a priority."""

def assess(kind, value, privileged=False):
    if kind == "phishing":
        if value == "received":
            return "Low", "Confirm that nobody interacted with the message."
        if value == "clicked":
            return "High" if privileged else "Medium", "Review the affected session."
        if value == "submitted":
            return "Critical" if privileged else "High", "Review account activity and revoke affected sessions."
        raise ValueError("Unknown interaction")
    if kind == "brute_force":
        attempts = int(value)
        if not 1 <= attempts <= 100000:
            raise ValueError("Invalid count")
        if attempts < 10:
            return "Low", "Check for typing errors or a stale password."
        if attempts < 50:
            return "High" if privileged else "Medium", "Verify the login attempts with the owner."
        return "Critical" if privileged else "High", "Review sign-ins and check for an unexpected success."
    raise ValueError("Unknown category")
