"""The current State decides which operation is legal and what evidence it needs."""


class New:
    action = "Start investigation"
    prompt = "What will you check first?"

    def advance(self, note):
        return "Investigating", note or "Investigation started."


class Investigating:
    action = "Mark contained"
    prompt = "What stopped the incident?"

    def advance(self, note):
        if not note:
            raise ValueError("Record a containment action first.")
        return "Contained", note


class Contained:
    action = "Resolve incident"
    prompt = "How did you verify recovery?"

    def advance(self, note):
        if not note:
            raise ValueError("Describe the recovery check first.")
        return "Resolved", note


class Resolved:
    action = None
    prompt = None

    def advance(self, note):
        raise ValueError("This incident is already resolved.")


STATES = {"New": New(), "Investigating": Investigating(),
          "Contained": Contained(), "Resolved": Resolved()}
