# Independent teaching audits and card audits run in forked subagents

> Status: partly superseded by [ADR 0007](0007-one-study-skill.md) (the `context: fork` mechanism and skill names); the independence principle and the no-subagent fallback remain.

The **teaching audit** (`teach-audit` stage) and card audit (`cards-audit` stage) run in a subagent that does not share the conversation context, going back to the source independently instead of trusting the coverage checklist, teaching record or cards produced by the writer. In environments without subagent support, they run in the current context, write `Independent: no`, double their sample size, and tell the user that this audit is not independent.

## Considered Options

- Have the teaching or card skill self-check: the writer checks its own work with the same understanding and misses the same blind spots; rejected.
- Only run independent audits when the user asks: the audits are gates before quizzes and consolidation and cannot depend on the user remembering; rejected.

## Consequences

- Parameters must be self-contained (`root`, `source`, `unit`, etc. passed every time), because forked skills cannot see the conversation.
- Fork capabilities differ across agents; the fallback path must be stated in the report.
- Two extra subagent calls per unit increase cost.
