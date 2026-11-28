# p3c-flux-client

## Goal
Implement `pipeline/visuals/flux_cf.py` (Cloudflare Workers AI flux-1-schnell client, stdlib only) to its stub contract.

## Status
done (no heavy tests involved).

## What changed
- `pipeline/visuals/flux_cf.py`: `generate_image`, `image_size`, a no-redirect opener (same pattern as gemini.py), one retry on 429/5xx/timeout, `FluxQuotaError` on code 4006 or "daily free allocation" (4xx, no retry, also on the retry), response body read at most cap+1 bytes, strict base64, JPEG SOF parsing without decoding pixels. The token is redacted from error body excerpts and sent only in the Authorization header.

## Decisions made
- Quota test is a regex on the raw error body, not JSON parsing, so non-JSON bodies still match.
- An HTTPError whose stream is missing (test redirect case) yields no excerpt instead of crashing.
- Error body read is capped at FLUX_RESPONSE_MAX_BYTES.

## Tried and abandoned
none

## Known risks
- The host restriction relies on the fixed `FLUX_ENDPOINT` plus the 32-hex account id check; there is no separate host assertion.
- Security review for the new external API and secret is added by the orchestrator by hand (per the task YAML).

## Next step
Orchestrator: security review, merge, then wire into the painting stage.

## Docs
none inside paths_allowed. At close-out: CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID need to be listed as secrets (spec.md, docs/threat-model.md, docs/runbook.md) if not already.

## Evidence
- `pytest -q --tb=short tests` (repo tests preloaded as `sys.modules['tests']`): 1837 passed, 147 skipped; `tests/visuals/test_flux_cf.py` all pass including `test_acceptance`.
- `ruff check .` clean; `mypy --strict pipeline/` clean.
- `tests/scope_check.py task/p3c-flux-client main`: passed (run before the commit, so it saw 0 changed files; CI re-checks).
