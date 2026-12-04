# Backend history and mainline policy — ATENA Coach Runtime

**Date:** 4 December 2026  
**Status:** controlled stabilization plan; no production release.

## Decision

The AI digital-trainer coach runtime is maintained on a dedicated integration line. It is not safe to merge the current coach candidate directly into repository `main` as a routine merge.

The repository's `main` branch currently documents and deploys the ATENA decision-intelligence API (`/health`, `/capabilities`, `/decision`) at `https://atena-mvp.onrender.com`. The coach runtime is a separate Flask blueprint/API surface (`/coach/**`) used by the ATENA AI trainer Preview. The fact that both live in one Git repository does not make their release histories or Render services interchangeable.

## Confirmed references

- Decision-engine `main`: `d5deb444451fdf63cf345fbaf49872d0a040874d`.
- Coach Preview candidate: `feat/strict-six-pattern-program-gate-20261203`, commit `c89282efc6209cf98d309ea1f04aa110ef9f2545`.
- Candidate's immediate integration base: `fix/atena-phase1-contract-tests-20261202`, commit `9df7ac8f9268f5951c78da53ea6af50069a0a369`.
- Existing coach PR: [#182](https://github.com/shrek9999/atena-mvp/pull/182), currently a draft targeting the integration base above.
- Render Preview service: `atena-phase1-preview`, currently configured to deploy from the strict-six-pattern candidate branch.
- Main Render service: `atena-mvp`, currently configured to deploy from `main`.

## What the history comparison means

The candidate is 216 commits ahead of its immediate integration base and is not behind it. This is the expected stacked-branch relationship for the existing PR #182.

The candidate and `main` have diverged substantially (the GitHub compare endpoint reports 1,171 commits on the candidate side and 4 commits on the `main` side from their merge base). The file comparison shows that the coach runtime surface and its tests are present on the candidate side, while `main` retains its distinct decision-engine role. Therefore, a direct merge or force-push to `main` would be an unsafe way to "clean up" the history.

The correct strategy is **separate, explicit release lines**, not a mass rebase or a forced consolidation:
1. Keep `main` as the decision-engine release line and leave its Render service untouched.
2. Keep the six-pattern coach runtime on the dedicated Preview line.
3. Use `stabilization/coach-runtime-mainline` as the named long-lived coach-runtime integration line. It is anchored to the exact currently tested Preview candidate commit; it does not rewrite history.
4. Keep PR #182 as the reviewable implementation delta from its immediate integration base. Do not retarget it to `main`.
5. Only after C1 live integration and regression verification, promote the tested coach-runtime head into the stabilization line and configure a future dedicated release process. Do not repoint Render during this preparatory step.

## Branch policy

- One canonical frontend Preview branch and one canonical backend Preview branch per integration cycle.
- The stabilization branch is the long-lived coach-runtime line; short-lived feature branches must be merged into it through reviewed PRs.
- No force-push, mass rebase, mass branch deletion, or blanket PR closure.
- Branches with unique camera, movement-assessment, safety, or learning work remain preserved until their commits are reviewed and either integrated or explicitly archived.
- Duplicate-head branches may be archived only after checking PR references and confirming the surviving branch.
- A change to the Render service's watched branch requires a separate deployment and rollback review.

## C1 integration gate

Before the coach runtime can be considered stable:
1. Render `/health` must return HTTP 200 repeatedly after deployment/restart.
2. Cloudflare Preview proxy routes must reach the configured Render Preview backend.
3. Verify chat, learning-demonstration registry, movement assessment, and program generation.
4. Verify the negative program gate: incomplete, missing, excluded, or mismatched patterns must not generate a program.
5. Verify the six C1 movement modules and their approved Slovenian copy.
6. Verify camera permission, capture, orientation/framing, and mobile behavior in the authenticated Preview browser session.
7. Keep profile/history storage disabled; use synthetic data only.
8. Keep production domains, production services, and the decision-engine `main` deployment unchanged.

## Current blockers / evidence

- The Render control plane reports the Preview deployment for commit `c89282e` as successful and the service as not suspended.
- Two initial external fetches of `/health` returned HTTP 503 during the deployment/restart window. Render logs then recorded a browser health request returning HTTP 200 at 18:56 UTC; after the later process restart at 19:11–19:12 UTC, two subsequent direct fetches returned HTTP 200 with `status: ok`. The queried Render request logs contained no 503 entries. The endpoint is currently responding, but repeated stability after idle/restart still needs confirmation before C1 sign-off.
- The frontend Playwright suite now passes 3/3 E2E tests, including a synthetic local-camera capture test that verifies one-view capture completion, camera-track shutdown, and no video upload. This uses a mocked camera/model in CI; it does not certify a physical phone camera.
- Cloudflare Pages Preview deployment `6b02a1e4` completed successfully for frontend branch `feat/c1-demo-registry-ui-20261203`, commit `4f6eb92`. The branch alias remains protected by the private-access gate; production deployments are disabled for this Pages project and were not changed.
- The frontend Preview route resolves to the private-access screen. The actual C1 UI, physical camera, and authenticated proxy flow cannot be certified until an authorized browser session is available.
- The frontend CI candidate has a successful latest run; backend candidate CI has passed 1,506 tests in the preceding validation. The new stabilization documentation branch itself has not yet been CI-validated.

## Non-goals

This stabilization plan does not:
- merge into decision-engine `main`;
- change production Render services or Cloudflare production configuration;
- enable database/profile/history storage or run migrations;
- delete branches, PRs, or Render services;
- claim camera or complete C1 integration success before browser verification.
