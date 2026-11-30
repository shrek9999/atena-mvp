# ZEUS Runtime Verification Contract

## Purpose

A specialist response is an execution result, not proof that a task met its acceptance criteria. ZEUS evaluates machine-checkable criteria after the specialist returns and reports verification separately from execution status.

## Supported criterion syntax

Criteria are strings using one of these exact forms:

- \`result.path exists\`
- \`result.path non_empty\`
- \`result.path == <JSON literal>\`
- \`result.path type string|number|boolean|object|array\`

Nested object paths use dot notation, for example \`result.decision.action exists\`. Array indexing is not supported in v1.

For exact comparisons, the expected value must be valid JSON. Examples:

- \`result.status == "completed"\`
- \`result.score == 0.9\`
- \`result.approved == false\`

## Verification outcomes

- \`verified\`: every supported criterion passed.
- \`failed\`: at least one criterion failed; the task execution is marked failed with \`acceptance_criteria_failed\`.
- \`needs_review\`: one or more criteria are unsupported or natural-language; ZEUS does not guess and flags human review.
- \`not_requested\`: no criteria were supplied. This is not a verified result.

## Safety boundaries

- The verifier is deterministic and separate from the specialist adapter output path.
- It does not make medical, investment, legal, or subjective quality judgments.
- Natural-language criteria are never silently treated as passed.
- A task with \`needs_review\` can have execution status \`completed\`; consumers must inspect \`verification_status\` before treating it as accepted.
- Current verification summary is returned on the immediate task response. The existing D1 ledger schema does not yet persist verification metadata. That persistence is deferred until the canonical durable store and data-retention policy are decided.

## Next version

A future contract may add typed JSON-schema assertions and independent domain-specific evaluators. Any model-based evaluator must be isolated from the producing specialist and must report evidence, uncertainty, and its own version.
