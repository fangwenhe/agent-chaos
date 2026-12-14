---
name: Fault proposal
about: Propose a new production failure mode, ideally one you have actually seen
title: "[fault] "
labels: fault, good first issue
assignees: ""
---

**The failure mode**

One sentence a stranger can understand.

**Real incident behind it**

What did the tool return? What did the agent do? What should a resilient agent have done?
A trace or log excerpt is ideal. Faults without an incident behind them are usually not worth adding.

**How to simulate it**

- Which boundary does it hit (tool call / model response / context assembly)?
- What should the injected effect be (raise, replace payload, add latency)?
- Is it deterministic, or does it need a rate?

**Expected agent behaviour**

What does "recovered" look like for this fault?

**Ready to implement?**

- [ ] I can open a PR with the fault class + test
- [ ] I can only describe it, looking for someone to implement
