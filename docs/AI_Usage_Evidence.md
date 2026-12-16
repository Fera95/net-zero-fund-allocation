# AI Usage Evidence

Full disclosure and the Tool x Phase x Task breakdown are in the Written Summary, Section 6.
This folder gathers the exportable evidence the brief asks for (Section 4a), where available.

## Primary evidence trail: the repository itself

Every GitHub Issue closes with a Claude-generated "What was done / Why / How" comment, and every
commit message documents what was built and for which issue. Both are timestamped and publicly
inspectable — this is the project's main AI-usage record, used in place of a separate exported
chat transcript (this submission's entire build ran as one continuous Claude Code session, so a
transcript export would just be the repo's own history restated):

- Issues (24 user stories, each closed with a summary comment): https://github.com/Fera95/net-zero-fund-allocation/issues?q=is%3Aissue+is%3Aclosed
- Commit history: https://github.com/Fera95/net-zero-fund-allocation/commits/main

## Claude Project/Artifact links

Four planning documents were produced with Claude before any code was written, and referenced
throughout the build (see the Senior Addendum, Sections 1 and 2, for how each one was actually
used against the real pipeline):

1. [Analytics Services Technical Assessment — TDD/SDD First Analysis](https://claude.ai/artifact/71nJjzUu8tT4K46iYPhn3c) —
   requirements read-through, used to confirm the shortlist size (10-20) and the lane-based £ split
   before any data work started.
2. [Solution BPMN — Proposed Technical Architecture](https://claude.ai/artifact/UVDkjeLVmrLwSN34ntaM1x) —
   the 3-swimlane pipeline design (Databricks medallion -> Tableau extract/publish ->
   Documentation/packaging) referenced in the Senior Addendum's Architecture section.
3. [Package Diagram — Solution Components](https://claude.ai/artifact/4zwWnYnRSkQvf3SE18Up1v) —
   the Clean Architecture package layout and the test-split strategy
   (`tests/test_use_cases/` vs `tests/test_adapters/`) that the QA & Governance section implements
   almost exactly as planned.
4. [Execution Plan — Kanban Backlog, Roadmap & First Steps](https://claude.ai/artifact/8egJQKuWr8MTLxYCPT3VTp) —
   the 24-story, 6-day backlog this repository's Issues were built from.

## What this folder does not contain

No saved Skills/reusable prompts or Copilot history were used — Claude Code was the only AI tool
for this project (confirmed and scoped in Written Summary, Section 6). No separate exported chat
transcript is included, for the reason stated above.
