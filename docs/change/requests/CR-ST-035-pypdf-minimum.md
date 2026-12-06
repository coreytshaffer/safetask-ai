# CR-ST-035 — Require `pypdf>=7.1.1`

**Status.** Corey Shaffer approved the design and acceptance criteria and authorized this documentation PR for review. Implementation and merge each await separate approval. Production exposure remains unverified.

**Reason for change.** Both SafeTask dependency manifests permit versions affected by CVE-2026-145060. The Windows smoke-test environment for `master` at `321b1eb` has `pypdf 7.1.0` installed. SafeTask uses `pypdf` to extract text during indexing and to reread source PDFs during retrieval. The maintainer identifies `7.1.1` as the first fixed release. [Maintainer advisory](https://github.com/py-pdf/pypdf/security/advisories/GHSA-5chg-c4f3-fw2p)

**Requested change.** Raise the minimum in both manifests and continue to allow later compatible releases.

| Manifest | Current entry | Proposed entry |
|---|---|---|
| [requirements-provenance.txt](https://github.com/coreytshaffer/safetask-ai/blob/321b1eb8ea501066799fbdc24d03d6adb8b32a5e/requirements-provenance.txt#L7) | `pypdf>=5` | `pypdf>=7.1.1` |
| [requirements-safetask.txt](https://github.com/coreytshaffer/safetask-ai/blob/321b1eb8ea501066799fbdc24d03d6adb8b32a5e/requirements-safetask.txt#L4) | `pypdf` | `pypdf>=7.1.1` |

## Acceptance criteria

1. **Install compatibility.** Install the provenance profile and the documented SafeTask dashboard profile in separate clean environments. For each, verify installation with `pypdf==7.1.1` supplied as a test constraint, then verify normal dependency resolution. Record the Python and `pypdf` versions and require `python -m pip check` to pass. [Dashboard installation instructions](https://github.com/coreytshaffer/safetask-ai/blob/321b1eb8ea501066799fbdc24d03d6adb8b32a5e/README.md#L45-L56)
2. **PDF indexing.** At the exact minimum version, run the existing two-page synthetic PDF through `DocumentIndexer.index_directory()`. Verify two indexed units, the expected text and page number for each, and a source hash matching the fixture bytes. [Existing PDF regression](https://github.com/coreytshaffer/safetask-ai/blob/321b1eb8ea501066799fbdc24d03d6adb8b32a5e/tests/test_retrieval_boundary.py#L122-L137)
3. **Retrieval and revalidation.** Verify that reviewed-only search returns both pages of the registered PDF with the correct provenance. Replace the fixture with a different ordinary PDF at the same path, without rebuilding the index, and verify that a second search returns neither stale page. Extend the existing retrieval tests for this PDF-specific case. [Retrieval revalidation](https://github.com/coreytshaffer/safetask-ai/blob/321b1eb8ea501066799fbdc24d03d6adb8b32a5e/src/rag/retriever.py#L59-L82)

**Evidence boundary.** Passing these checks would establish compatibility for the tested profiles. The deployed package version, document-directory writers, and enforced process memory limit remain unverified.
