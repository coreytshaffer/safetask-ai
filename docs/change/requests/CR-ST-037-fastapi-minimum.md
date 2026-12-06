# CR-ST-037 — Set the FastAPI minimum to 0.163.2

**Status.** Corey Shaffer approved the design and all four acceptance criteria on December 6, 2026, and authorized a docs-only PR for review. Implementation and merge each await separate approval. Production exposure remains unverified. The separate ChromaDB dependency finding remains open.

## Basis

FastAPI `0.163.2` fixes excessive CPU use during request-parameter processing. SafeTask’s provenance manifest pins the affected `0.141.1` release, and the dashboard manifest has no version floor. Local Windows qualification on `master` at `d43594a` established that both profiles can use FastAPI `0.163.2` with embedded ChromaDB `1.5.9` on Python `3.12.16`. Both passed `pip check`. All 82 provenance tests and all 33 dashboard and retrieval tests passed. [Maintainer advisory](https://github.com/fastapi/fastapi/security/advisories/GHSA-f56c-v883-vx8r) · [Qualified source revision](https://github.com/coreytshaffer/safetask-ai/tree/d43594a7ae984724480515a80c1c36fc4385ba53)

## Proposed change

Set `fastapi==0.163.2` in `requirements-provenance.txt` and `fastapi>=0.163.2` in `requirements-safetask.txt`. Preserve the CR-ST-036 embedded-only ChromaDB configuration and qualify the dashboard at the exact FastAPI minimum. [Provenance manifest](https://github.com/coreytshaffer/safetask-ai/blob/d43594a7ae984724480515a80c1c36fc4385ba53/requirements-provenance.txt#L1-L7) · [Dashboard manifest](https://github.com/coreytshaffer/safetask-ai/blob/d43594a7ae984724480515a80c1c36fc4385ba53/requirements-safetask.txt#L1-L10) · [CR-ST-036](https://github.com/coreytshaffer/safetask-ai/blob/d43594a7ae984724480515a80c1c36fc4385ba53/docs/change/requests/CR-ST-036-chromadb-embedded-only.md#L3)

## Acceptance criteria

1. **Install compatibility.** Install provenance and dashboard plus FieldAware in separate clean environments from standard PyPI. Exercise exactly `fastapi==0.163.2` and `chromadb==1.5.9` in both. Record the Python and resolved package versions, pass `pip check`, and pass the existing provenance, dashboard API, and retrieval suites, including embedded-only enforcement and local index reopen. [Install profiles](https://github.com/coreytshaffer/safetask-ai/blob/d43594a7ae984724480515a80c1c36fc4385ba53/README.md#L44-L79)

2. **Authorization headers.** Add HTTP regression tests for all ten operations that use `require_auth`, across incidents, dispatch, lost-and-found, evidence, and evacuation. With otherwise valid inputs, each operation must return `401` for a missing header and for an invalid header. With a valid test credential, `GET /api/safetask/dispatch` must return `200` and a task list. [Shared header dependency and protected routes](https://github.com/coreytshaffer/safetask-ai/blob/d43594a7ae984724480515a80c1c36fc4385ba53/safetask/api/router.py#L25-L179)

3. **Evidence upload.** Exercise `POST /api/safetask/evidence/upload` with a valid test credential, a small synthetic file, `incident_id`, and `officer`. Verify the saved bytes and SHA-256, and verify that the recorded filename, incident ID, and uploader match the submission. Omitting each required part in turn must return `422` and identify the missing part. [Evidence upload handler](https://github.com/coreytshaffer/safetask-ai/blob/d43594a7ae984724480515a80c1c36fc4385ba53/safetask/api/router.py#L137-L167)

4. **Identification upload.** Exercise `POST /api/identify` with a small synthetic image and a stub vision analyzer. Verify that the analyzer receives the submitted bytes, the response contains its predictions, and the handler removes the temporary file after success. A request missing the file must return `422`. [Identification handler](https://github.com/coreytshaffer/safetask-ai/blob/d43594a7ae984724480515a80c1c36fc4385ba53/src/web/app.py#L131-L151)

These criteria establish dependency compatibility and ordinary request handling in local test environments. The deployed version and production reachability remain unverified.
