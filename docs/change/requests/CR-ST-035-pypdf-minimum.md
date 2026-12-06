# CR-ST-035 — Require `pypdf>=7.1.1`

**Status.** Implementation merged and verified on `master`. Production exposure remains unverified.

**Approval and merge.** Corey Shaffer approved the design and all three acceptance criteria, then separately authorized implementation. After reviewing SafeTask PR #10, he explicitly approved merging commit `2f4ac1a`. PR #10 merged into `master` as `b0b166b`. The merge commit’s file tree exactly matched the approved commit. [PR #10](https://github.com/coreytshaffer/safetask-ai/pull/10) · [Merge commit](https://github.com/coreytshaffer/safetask-ai/commit/b0b166be1afdc619e944a0d0772c27f2ae393789)

**Verification on `master`.** Both the provenance and dashboard manifests require `pypdf>=7.1.1`. A fresh Windows provenance environment using Python 3.12.16 and exactly `pypdf 7.1.1` passed `python -m pip check`. All 17 retrieval tests passed against the merged file tree. The PDF regression verified two indexed pages, their expected text and page numbers, the source SHA-256, and the registered review identity. After the PDF was replaced at the same path without rebuilding the index, reviewed-only search returned zero pages. GitHub reported no hosted checks for the merge commit. [Provenance manifest](https://github.com/coreytshaffer/safetask-ai/blob/b0b166be1afdc619e944a0d0772c27f2ae393789/requirements-provenance.txt#L7) · [Dashboard manifest](https://github.com/coreytshaffer/safetask-ai/blob/b0b166be1afdc619e944a0d0772c27f2ae393789/requirements-safetask.txt#L4) · [PDF regression](https://github.com/coreytshaffer/safetask-ai/blob/b0b166be1afdc619e944a0d0772c27f2ae393789/tests/test_retrieval_boundary.py#L123-L150)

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
