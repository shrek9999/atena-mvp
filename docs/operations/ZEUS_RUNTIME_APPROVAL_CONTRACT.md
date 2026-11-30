# ZEUS Runtime Action Approval Contract

## Action descriptor

Every declared write/deploy action must include:

- \`operation\`: \`write\` or \`deploy\`
- \`environment\`: \`development\`, \`staging\`, or \`production\`
- \`reversible\`: explicit boolean
- \`resource\`: concrete resource identifier (maximum 300 characters)
- \`diff_sha256\`: 64-character hexadecimal SHA-256 fingerprint of the exact proposed change

Unknown fields and malformed values fail closed.

## Approval binding

When approval is required, ZEUS computes a SHA-256 digest over canonical JSON containing:

- task ID
- objective and domain
- acceptance criteria
- payload
- complete action descriptor

The approval window is 15 minutes. ZEUS recomputes and compares the digest and checks the expiry immediately before specialist dispatch. The approval is not a general permission and cannot be reused for a different task or change.\n\nIn this prototype, `diff_sha256` is a caller-supplied declaration. ZEUS does not yet retrieve the underlying resource diff and independently recompute this fingerprint. A future action adapter must compute the fingerprint from the normalized proposed change and compare it before any write.

## Current limitations

- The current coordinator still dispatches analysis specialists only; no external action executor is connected.
- The approval endpoint is protected by the shared ZEUS bearer token. The prototype does not yet identify individual approvers or bind approval to an individual account.
- Approval digest, expiry, and approval timestamp are process-local. A restart blocks active tasks; approvals are not restored or replayed.
- The durable ledger currently stores lifecycle metadata only. Persisting approval evidence requires a separate decision on the canonical store, access controls, audit retention, and identity provider.

## Production rule

Do not treat this prototype approval flow as production authorization. Production execution remains disabled until individual identity, durable audit evidence, policy enforcement at the action adapter, and independent security review are implemented.
