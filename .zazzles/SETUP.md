# Remediation setup

Start here for every audit, scan and repair in this project.

1. Read the [remediation guide](docs/remediation/SKILL.md) before you run anything. It
   holds the rules, what your request permits and the
   [order of a run](docs/remediation/SKILL.md#the-order-of-a-run).
2. Do [step 0, prepare the project's text](docs/remediation/references/prepare-text.md),
   also when the request does not mention it. Do not run Audit or a scan before the work
   record in `.zazzles/runs/` shows its result.
3. [Run Audit](docs/remediation/references/dependencies.md#run-audit) from the root of the
   repository. That section also says what to do when a package tool is missing.

```sh
./.zazzles/bin/audit tools
./.zazzles/bin/audit run --target . --out .zazzles/runs/audit-before \
  --scope all --remediation-facts --package-freshness --no-input
```

4. Remediate from that saved folder in the order of the guide:
   [working tests](docs/remediation/references/tests.md), unused packages,
   [end-of-life runtimes](docs/remediation/references/runtimes.md), then packages.
5. Open a [draft pull request](docs/remediation/references/stack.md#publish-and-maintain)
   for each unit as soon as it is ready for review. Only the owner marks a draft ready
   or merges it.

The team's own rules are in [standards](standards/README.md), and larger designs in
[specs](specs/README.md).

## Refresh

To refresh this bundle, set ZAZZLES_INSTALLER in your shell to the absolute
path of agent/install/install.sh in the trusted Zazzles checkout. Run this
command from the application directory that contains this .zazzles folder.

```sh
"${ZAZZLES_INSTALLER:?Set ZAZZLES_INSTALLER to the trusted installer path}" install --target .
```
