# Refactor specification index

Use one row per proposed refactor. Link the ID to its specification and
summarize the behavior or responsibility that needs to change. Read the
[authoring guide](README.md) before adding the first entry.

| ID and specification | Purpose | Finding references | Status | Independent review and reviewed revision | Draft implementation and verification | Owner approval and merge |
|---|---|---|---|---|---|---|
| [RF-001](RF-001-runtime-and-framework.md) | Supported Python, web framework and data layer, with two packages replaced | Audit of 737672e8: Python 3.10, Werkzeug, Flask, PyJWT, SQLAlchemy, gevent | **Proposed** | Passed in round 2 (Claude Opus) at revision 969fd658ac496048a9d31466f38c5888631555f9 | Drafts [#8](https://github.com/zazzcode/Damn-Vulnerable-GraphQL-Application-test/pull/8), [#9](https://github.com/zazzcode/Damn-Vulnerable-GraphQL-Application-test/pull/9), [#10](https://github.com/zazzcode/Damn-Vulnerable-GraphQL-Application-test/pull/10) and [#11](https://github.com/zazzcode/Damn-Vulnerable-GraphQL-Application-test/pull/11). The checks are in their texts | Pending |

Use **Proposed**, **Accepted**, **In progress**, **Verified**, **Deferred**
or **Superseded**. For deferred work, record the owner and retry condition
in the specification. Link a replacement when a design is superseded.
Pin the independently reviewed revision, including its review-unit plan, and
link each authorized draft to it.
A PR stays in draft through independent agent review, fixes and re-review.
Link the passing review of the final head. Only the owner, once satisfied,
can mark the PR ready.

A draft remains a proposal until approved and merged. Record owner approval,
signed decisions and merge separately. For mutually exclusive drafts from the
same parent, link each draft with its verification evidence and pros and cons.
