# Independent teaching audits and card audits run in forked subagents

The **teaching audit** (`study-teach-audit`) and card audit (`study-cards-audit`) run with `context: fork` in a subagent that does not share the conversation context, going back to the source independently instead of trusting the coverage checklist or cards produced by the writer. In environments without subagent support, they run in the current context and tell the user that this audit is not independent.

## Considered Options

- Have the teaching or card skill self-check: the writer checks its own work with the same understanding and misses the same blind spots; rejected.
- Only run independent audits when the user asks: the audits are gates before quizzes and consolidation and cannot depend on the user remembering; rejected.

## Consequences

- Parameters must be self-contained (`root`, `source`, `unit`, etc. passed every time), because forked skills cannot see the conversation.
- Fork capabilities differ across agents; the fallback path must be stated in the report.
- Two extra subagent calls per unit increase cost.
