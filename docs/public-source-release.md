# Public source release

This is the reviewed public snapshot of Justin Swanson's **AI Shopping Assistant — Built in 24 Hours**, whose live interface is named **Personal Shopper**. It contains the app, fictional dataset, illustrative assets, tests, executed notebooks and saved evaluation evidence. No private development history or credential files are included.

## What the time claim covers

The original repository began on November 27, 2026 at 12:03 a.m. Eastern (05:03 UTC). The first application commit was at 12:26 a.m. Eastern; the hosted deployment was observed later the same day at approximately 4:34 p.m. Eastern. This supports a working prototype within one day. It is not an estimate of active labor, enterprise readiness or time to build a retail integration. Presentation improvements and this source release followed that milestone.

The work used AI coding assistance. Justin directed the shopping experience, reviewed examples, identified failures and made product decisions. The business article describes those decisions and their limits.

## Snapshot provenance

- Private-source snapshot: `0605dfc9863b022904090588c963a7b311f5c529`.
- All 110 source files were fetched at that exact revision and verified against their Git blob hashes before release edits.
- Release edits update README/setup/publication notes and add this provenance record and the companion article. Notebook changes are limited to presentation-status markdown; executable cells and saved outputs are preserved.
- Historical evaluation reports retain their timestamps, dataset hashes, source commit references and original failures. Those commit IDs refer to private development history, not commits available in this snapshot repository.
- The original app is still deployed from its private development repository. This public snapshot is not an automatic deployment source or a promise of ongoing synchronization.

## Validation scope

Before publication: credential-pattern scan, Python syntax compilation, JSON/notebook structure checks, preservation of recorded result files and notebook code/outputs, and bundled asset checks. The app's saved test logs are historical checks with their original scopes; they are not represented as newly run tests. No paid model calls were made for this release.

Runtime and API versions are pinned to the recorded build. Model access and package availability may differ in another environment; configure supported model IDs in private settings rather than committing credentials. The original development environment was Python 3.12; the observed hosted deployment used Python 3.14. This release does not claim an independent clean installation on every runtime.

The hosted assistant is public. The Pocket portfolio draft remains unpublished pending review. This release adds no new serving architecture, personalization, business ranking, checkout, durable spend cap or bot prevention.
