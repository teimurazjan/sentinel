# Sentinel design review

**Case study of a local, AI-generated teaching example**  
[Source at dashboard-v2](https://github.com/teimurazjan/sentinel/tree/dashboard-v2) · [Refactoring diff](https://github.com/teimurazjan/sentinel/compare/baseline...policies) · [Test suite](https://github.com/teimurazjan/sentinel/tree/dashboard-v2/tests)

An administrator enters a password on a fake sign-in page. Why does Sentinel mark this report **Critical** when submitting the same password on a standard account would produce **High**?

The demo makes two decisions. The evidence determines a base risk. The account policy then converts that risk to a final priority. Separating these decisions lets phishing, brute force, malware and unauthorized access use the same policy.

## One report through the system

In the initial demo data, INC-243 represents the administrator's report. To recreate it, choose **Phishing**, **Credentials submitted** and **Privileged account**. Use a fictional title. A new report gets its own ID.

| Evidence | Base risk | Standard account | Privileged account |
| --- | --- | --- | --- |
| Message received | Low | Low | Low |
| Link opened | Medium | Medium | High |
| Credentials submitted | High | High | Critical |

These levels are classroom assumptions. An analyst would need to validate them before operational use.

```mermaid
sequenceDiagram
    participant D as Desk
    participant I as Intake
    participant P as Risk policy
    participant DB as SQLite
    participant B as EventBus
    D->>I: Evaluate submitted credentials
    I->>I: Create Phishing and analyze evidence
    I->>P: Map High for a privileged account
    P-->>I: Critical
    I-->>D: Finding and priority
    D->>DB: Insert the New case
    D->>B: Publish the New event
    B->>DB: Timeline records the event
    B->>DB: DemoMail records a simulated alert
    B-->>D: Both listeners finish
    D->>DB: Commit
```

## Five decisions in the code

| Pattern | Category | Where to inspect | What can change independently |
| --- | --- | --- | --- |
| Factory Method | Creational | [Intake and its subclasses](https://github.com/teimurazjan/sentinel/blob/dashboard-v2/triage.py#L101-L155) | Each creator builds the appropriate incident. The parent keeps the evaluation sequence. The registry only picks a creator. |
| Strategy | Behavioral | [RiskPolicy, Standard and Privileged](https://github.com/teimurazjan/sentinel/blob/dashboard-v2/triage.py#L86-L98) | The same evidence can produce a different final priority when account privileges change. |
| Facade | Structural | [Desk](https://github.com/teimurazjan/sentinel/blob/dashboard-v2/service.py#L68-L111) | HTTP handlers can ask for report, advance or retry without coordinating each database write and listener. |
| State | Behavioral | [Investigating and Contained](https://github.com/teimurazjan/sentinel/blob/dashboard-v2/workflow.py#L12-L29) | Each stage owns its next action and the evidence that action requires. |
| Observer | Behavioral | [EventBus, Timeline and DemoMail](https://github.com/teimurazjan/sentinel/blob/dashboard-v2/service.py#L41-L65) | A new listener can subscribe without changing the publication loop. |

The difference between Strategy and State is visible in INC-243. The account policy decides priority at intake. As the same case moves forward, its state changes what the analyst is allowed to do. A Critical case can be Resolved without losing its original priority.

## What changed in the refactor?

The [baseline](https://github.com/teimurazjan/sentinel/blob/baseline/triage.py#L3-L21) mixed evidence parsing with account checks. The following branch handles a clicked link.

```python
if value == "clicked":
    return "High" if privileged else "Medium", "Review the affected session."
```

The [policies revision](https://github.com/teimurazjan/sentinel/blob/policies/triage.py#L71-L74) moved object creation into a factory method and handed the final decision to a strategy.

```python
def evaluate(self, value: str, policy: RiskPolicy):
    incident = self.create_incident(value)
    finding = incident.analyze()
    return finding, policy.priority(finding.base)
```

The first refactor changed one file, adding 104 lines and removing 19. That cost is visible when following a small case across several classes. The benefit appears when the privilege rule changes. A developer can edit a single mapping and test it against all incident types. Adding a type still requires a registry entry and tests.

## What the checks establish

| Check | Result in a local run on 18 December 2026 |
| --- | --- |
| Original regression suite | The same four tests passed at both baseline and policies. |
| Selected valid inputs | All 18 priority and advice pairs matched across baseline, policies and dashboard-v2. |
| Extra input with a plus sign | The baseline treated +10 as ten failed sign-ins. Both later versions rejected the format. |
| Current automated suite | All 21 tests passed at commit 71f2500. |

The 18 comparisons use the three phishing interactions and the failed sign-in counts 1, 9, 10, 49, 50 and 100000 under both policies. The extra format check shows why the selected inputs cannot establish full equivalence. Test counts do not measure performance or detection accuracy.

Run these commands in a clone with the project environment active. The diff and test commands leave the current branch in place.

```shell
git diff --stat baseline policies
git diff baseline policies -- triage.py
python -m unittest discover -v
```

To reproduce the comparison, run the following Python snippet from the root of each tagged checkout and compare the printed priority and advice pairs. The plus sign check is separate.

```python
from triage import assess

samples = {
    "phishing": ["received", "clicked", "submitted"],
    "brute_force": ["1", "9", "10", "49", "50", "100000"],
}
for kind, values in samples.items():
    for value in values:
        for privileged in (False, True):
            print(kind, value, privileged, assess(kind, value, privileged))

try:
    print("+10", assess("brute_force", "+10"))
except ValueError:
    print("+10 rejected")
```

## When a write fails

The analyst records an investigation, a containment action and a recovery check. Together with the original report, these produce **four timeline entries and one mail record**. Only the urgent New event meets both mail conditions.

- A missing containment note or stale page leaves the case unchanged.
- A simulated delivery failure is a stored status. In the initial demo, INC-241 shows Failed. One retry updates the row to Sent with two attempts. The service rejects another retry.
- An exception raised by a listener during a change of state rolls back both the status update and the new timeline entry. See the [transaction test](https://github.com/teimurazjan/sentinel/blob/dashboard-v2/tests/test_service.py#L53-L61).

## Trade-offs and a proposed extension

Direct calls are easier to trace for two fixed actions. The [Django signals guide](https://docs.djangoproject.com/en/5.2/topics/signals/#when-to-use-custom-signals) makes a similar point for components controlled by one project. Observer becomes more useful when a third listener, such as an audit exporter, is likely. Each synchronous listener also adds work to the same request.

The current demo only records mail locally. A future **Adapter** could translate a stored notification into the payload expected by an email provider. A separate worker should deliver it after the database commit and prevent duplicate sends during retries. The adapter handles translation. Delivery guarantees require their own design.

The local application has no authentication, automatic containment or live security monitoring. Only fictional reports belong in the demo.
