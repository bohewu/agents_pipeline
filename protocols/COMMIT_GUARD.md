# Commit Guard

Commit Guard is a deterministic first-screen for accidental credential,
personal-path, and sensitive-file commits. Ordinary checks are offline; only the
explicit existing-remote tag path below performs bounded Git remote reads. It is
not full SAST, a proof of secret absence, or a new agent role. Normal checks use no model tokens and never verify
credentials against a provider API.

## Commit-capable workflow contract

This contract applies to executor (including executor-strong through its shared
contract), peon, generalist, and orchestrator version-control helper actions.

1. Check that the user authorized the version-control operation. A no-commit or
   no-push instruction wins; a successful scan never grants permission.
2. Stage only explicitly intended files, when staging is authorized. Do not scan
   the working copy instead of the index. Do not stage additional files to make
   the guard pass.
3. Immediately before committing, run `node tools/commit-guard.js check --staged
   --format json` from the target repository, using the installed tool's absolute
   path when the tool belongs to the global support tree. Inspect the effective
   profile, engine, status, coverage, and findings.
4. Exit 1 (policy block), 2 (scan/runtime failure), or 3 (invalid policy/arguments)
   stops the commit. Never bypass with `--no-verify`, edit a hook, silently select
   audit, or suppress a required backend. Audit intentionally reports without
   blocking findings, but operational failures still stop the operation.
5. The check returns `tree_oid` and rechecks HEAD/index stability during scanning.
   Confirm `git write-tree` still equals that OID immediately before committing.
   After any index-changing formatter/hook/action, rerun the check. This is not an
   atomic lock against concurrent clients or later index-mutating hooks.
6. Before an authorized push, scan the exact outgoing range with
   `node tools/commit-guard.js check --range BASE..TIP`, or use the installed
   pre-push hook, which receives Git's actual ref-update input. Unknown remote
   boundaries are not a reason to skip checks. Never claim that all collaborators
   are enforced by a local hook.
7. Keep outputs redacted. Do not copy raw findings, credential values, full source
   lines, local scanner diagnostics, or credential-bearing remote URLs into
   agent traces, review reports, handoffs, or Git-tracked baseline files. Finding
   paths are also redacted when they contain a detected sensitive value.

The CLI path above is source-relative. Existing runtime-support installation
copies `tools/` and `protocols/` and materializes protocol references. Updating
source does not update an already installed global support tree; installation is
an explicit operator action. Do not reinstall globally as an incidental fix.

## Actual CLI

```sh
node tools/commit-guard.js check --staged --profile strict
node tools/commit-guard.js check --staged --profile legacy-ratchet --format json
node tools/commit-guard.js check --range BASE..TIP --profile strict
node tools/commit-guard.js check --range EMPTY..TIP --profile audit
node tools/commit-guard.js check --pre-push --profile legacy-ratchet < ref-input.txt
node tools/commit-guard.js prepare-remote-tag --help
node tools/commit-guard.js retire-remote-tag --binding-sha256 SHA256 --ack-retire-used
node tools/commit-guard.js install --profile legacy-ratchet --local-only
node tools/commit-guard.js doctor --format json
```

These are executable Node entry points, not hypothetical `agents-pipeline`
subcommands. Node.js 18+ and Git are required. There is no `--outgoing`, `--repo`,
TOML configuration parser, archive extraction, arbitrary allowlist, or implicit
engine download in this version. `EMPTY..TIP` is a bounded all-ancestry audit, not
an unlimited history crawler.

## Profiles and scope

| Profile | Existing finding in a changed file | New/replaced/copied occurrence |
| --- | --- | --- |
| audit | Report only | Report only |
| legacy-ratchet | Allow matching occurrence | Block high-confidence finding |
| strict | Block high-confidence finding | Block high-confidence finding |

No configured profile defaults to **audit + builtin**, explicitly reported as
`default-audit`. Known skipped content and low-confidence findings are warnings,
not silent success. Exit 0 can mean audit or warnings; inspect the result payload.

The staged scope scans complete final blobs of changed indexed files, not all
unchanged repository files or the working copy. Strict therefore does not claim
that an entire historic repository is clean. Deleted files introduce no content.
Legacy compares the same path, rule, matched value, and occurrence count against
HEAD, independent of line shifts and CRLF. Values are compared via per-run HMAC
identities in memory, never by persisted unsalted password hashes. Renames are
conservatively new paths and may require manual migration. Copies, extra
occurrences, and replacing an old hard-coded password are blocked.

For ranges, every commit reachable from TIP but not BASE is scanned against its
parents. A merge may allow only the smallest existing same-path count shared by
every parent; debt removed on one parent cannot be reintroduced from another.
Side-branch introductions within the range are still scanned independently. The
range's accepted BASE policy is fixed for that range. A secret added and then
removed before a push is still a finding in the intermediate commit.

Pre-push consumes each `local-ref local-oid remote-ref remote-oid` line. Deletions
introduce no content. Multiple refs are combined. A new tag at exactly the same
commit as a branch updated in the same push uses that branch's known remote base;
the branch's outgoing commits are scanned once. Other new remote refs fall back to
all ancestry of the tip: this can rediscover historical legacy debt and blocks
when limits are exceeded. There is no automatic trusted baseline for a first
push. For legacy adoption on a new remote branch, an operator must plan the
explicit audited boundary; the tool does not infer trust or silently exclude
local outgoing branches. Missing remote objects and shallow history fail closed
instead of scanning an incomplete range.

## Explicit acceptance of existing remote history for one tag

This opt-in path accepts existing remote history for exactly one new lightweight
tag at the live accepted branch tip. It does not fix or ignore historical findings,
change detectors, or certify full history clean. Without selection of this path,
the ordinary pre-push rules above, including new-ref full ancestry, are unchanged.
This initial path requires POSIX private-metadata permissions; Windows is refused.

Before creating the tag, use `prepare-remote-tag` with `--remote NAME`,
`--endpoint CANONICAL_URL`, `--accepted-ref refs/heads/BRANCH`, `--commit FULL_OID`
and `--tag refs/tags/TAG`. Require effective `strict` / `builtin`; explicit
`--profile strict --engine builtin` is supported. The commit must be a full Git
object ID, not a short SHA or floating ref. Omit `--accept-existing-history` for a
read-only `new-tag-plan` assessment. Only explicit `--accept-existing-history`
plus a complete PASS arms the private binding; assessment alone never arms or
consumes it. Preparation creates no tag, push, policy change or hook installation.

Preparation binds the normal local repository metadata identity, the actual
single effective push endpoint, accepted full branch ref/OID, exact new tag ref
and raw commit OID, and strict/builtin policy. The explicitly approved endpoint
must match Git's effective push destination, including pushurl and URL rewrites;
a remote alias or fetch URL alone is insufficient. Supported endpoint forms are
HTTPS URLs without userinfo and SSH URLs of the form `ssh://USER@HOST/PATH`,
without embedded secrets. SCP shorthand, percent escapes, query/fragment, ambiguous
paths, redirected HTTPS, custom SSH commands, proxy/alias routing and insecure
TLS/SSH verification are refused. Unsupported or ambiguous destinations and
multiple push endpoints stop. Bounded, noninteractive `git ls-remote` reads must return exactly the
accepted branch at that OID and no exact target tag. Failed, malformed or ambiguous
reads never prove absence. Local tracking refs are not remote evidence.

The repository-private `.git/commit-guard-remote-tag/` directory selects this
narrow path; its versioned `acceptance.json` binds pending/used state, and an
exclusive `consume.lock` serializes consumption. Missing, malformed, changed,
used or mismatched selected state stops rather than falling back. Records are
private and repository-bound; unsupported shared/linked layouts and unsafe paths
are refused. Preparation does not overwrite a pending record or automatically
rearm a used one.

The managed native pre-push hook forwards Git's actual remote name/location and
untouched stdin through `check --pre-push --native-pre-push --remote-name NAME
--remote-location URL`. Native mode rejects policy overrides.
It accepts exactly one new lightweight tag row with equal exact local/remote tag
refs, the accepted commit OID and a zero remote OID. It freshly verifies the raw
local tag object is that commit, live accepted branch OID, remote tag absence,
endpoint, local identity/history, policy and binding stability. Strict/builtin
engine initialization remains required even for zero outgoing commits. Only a
complete native PASS atomically consumes the exact binding once. Direct
`check --pre-push` calls never consume and fail closed while this path is selected;
hook-only switches are not an operator shortcut. Selected-scope failures stop without a broader fallback.

Results identify `new-tag-plan` or `pre-push`, `binding_state`
(`unarmed`, `pending` or `used`), `binding_written`, accepted/tag refs and OIDs,
and zero `outgoing_commits` / `checked_commits`. Coverage is
`operator-accepted-remote-history-first-screen`, not historical remediation,
full-history cleanliness or release qualification. A later transport failure leaves the binding used; inspect remote
state before any separately authorized new preparation. No automatic retry,
rearming, push or downstream build follows. Force options are not observable in
hook input; the separately authorized invocation must be reviewed. Fresh reads
retain a time-of-check/time-of-use window and trust local/remote administrators.
This path does not solve those limits or make local hooks unbypassable.

### Explicit retirement of consumed acceptance

An operator may retire a **used** record with `retire-remote-tag
--binding-sha256 HASH --ack-retire-used`. HASH is the lowercase SHA-256 of the
exact reviewed `acceptance.json` bytes, including whitespace and its trailing
newline. This is an explicit metadata transition, not a push check or renewed
history acceptance. The command accepts only these arguments and `--format`;
policy overrides are refused. The current automatic policy at HEAD must be
strict/builtin, and the builtin engine must initialize successfully.

Retirement uses the same standalone repository identity, private-path validation
and exclusive `consume.lock` as consumption. It refuses pending, missing,
malformed, changed, foreign, unsafe, shared, symlinked or locked state, incorrect
fingerprints, unexpected active files and archive collisions without removing
selection or changing the acceptance payload. It exclusively reserves a private
directory at `.git/commit-guard-remote-tag-retired/HASH/`, then atomically renames
the active directory to its `binding/` child. The archived `acceptance.json`
remains byte-identical and retains `state: used`; the digest supports inspection.
Successful retirement removes the active selection marker by that same rename,
so subsequent pushes receive ordinary full pre-push screening. A failed attempt
may leave an empty private archive root, but never silently deselects acceptance.

The result reports `binding_state: retired`, `archived_state: used`, the digest
and `metadata-only-no-push-approval` coverage, without endpoint or private paths.
It makes no remote calls, changes no refs or hooks, and does not verify push
success or remote tag absence. There is no automatic retirement, retry, replay
or rearming. Any fresh preparation still needs its own explicit acceptance and
all preparation checks. Retirement does not install or permanently enforce a
policy: ordinary checks retain their existing policy resolution and limits.
Private metadata still trusts the local administrator; a hash is an operator
assertion of reviewed bytes, not a signature against that administrator.

## Policy and local hooks

Tracked optional policy `.commit-guard.json` has this minimal form (see bounded GLB inspection for the optional field):

```json
{"version": 1, "profile": "strict", "engine": "builtin"}
```

Precedence is explicit CLI, Git config `commitguard.profile` / `commitguard.engine`,
local installation record, committed HEAD/accepted-base policy, then audit/builtin.
Unstaged policy edits are not used. A staged policy addition/change/removal under an
enforcing profile is blocked until an operator explicitly uses
`--ack-policy-change`; the old policy still governs that check. This acknowledgment
is not permission for an agent to weaken policy autonomously. A successful explicit
acknowledgment writes one local, one-time record bound to the exact HEAD, index tree,
and old/new policy identities. The managed pre-commit hook consumes that record;
changing the index or policy requires a new acknowledgment. Audit remains a
non-blocking adoption mode. A staged policy blob is schema-validated even when its
change is acknowledged.

For trusted CI, pass `--policy-source cli --profile strict --engine builtin` to
ignore candidate policies and local overrides completely. The CLI profile is an
operator authority boundary, not an authorization system against a malicious
local user.

`install --profile PROFILE --local-only` is opt-in. It writes only owned
`pre-commit`, `pre-push`, and `commit-guard-local.json` under the clone's Git metadata
directory. Absolute runtime/tool paths stay in this local metadata, never in
tracked policy. Installation does not stage files, change `.git/config`, or set a
global `core.hooksPath`. Doctor is read-only; its status distinguishes missing or
tampered hooks. On POSIX it also requires the recorded runtime to be executable;
it does not perform full engine execution.

Installation preflights both hooks, recognizes owned hooks by recorded hashes,
is idempotent, and rolls back completed writes on failure. Foreign/tampered hooks,
symlink paths, existing `core.hooksPath`, and shared/linked worktrees are refused
rather than overwritten. Use explicit checks or deliberate manual composition in
those configurations. Windows command quoting is implemented, but native Windows
installation must be separately validated before rollout. Hook-only protection is
bypassable; a server without hooks needs no upgrade for this local first-screen,
but cannot compel other machines to run it.

## Engines, privacy, and limits

`builtin` scans credential literals, common provider token formats, private-key
blocks, .NET-style Password/Pwd connection strings, credential URLs, selected dotenv
assignments, and personal/workspace path patterns. Exact known placeholders are
allowed; test/docs directories are never globally exempted. Some internal service
credentials and arbitrary formats will not match these rules.

`--engine gitleaks-required` adds the fixed **8.24.2** adapter contract. Install that
binary separately, then use PATH or `--gitleaks-path EXECUTABLE` (local Git config
`commitguard.gitleaksPath` also works). Missing/incompatible binaries, timeouts,
malformed reports, or backend failures exit 2 even in audit. No automatic download
or API credential verification occurs. The adapter suppresses subprocess stdout and
stderr, uses its own default-rule config and empty ignore file, clears GITLEAKS_*
environment overrides, and ignores inline allow directives. Its temporary report
contains rule IDs and coordinates only; matched spans remain in memory. Gitleaks
ratchet identity uses the returned matched span, so a changed surrounding match can
be conservatively treated as new. Contract tests with a fake binary are not proof
of real-engine integration.

The builtin engine reads UTF-8 and BOM-marked UTF-16. Unknown encodings/binaries,
submodule contents, and symlink targets are not traversed; output marks partial
coverage. Sensitive binary filenames such as PFX/P12 still block. Archives are not
expanded. UNC and generic drive paths are warnings; personal/current-workspace
paths are higher confidence. Encoded/obfuscated secrets and paths may escape a
pattern-based first-screen. Regular system deployment paths are not blanket-blocked.

Limits: 2 MiB per blob, 200 combined commits, 2,000 changed-file scan operations,
2,000 findings, 32 MiB subprocess output, 15 seconds per subprocess (10 seconds for
a Gitleaks scan), and 64 KiB pre-push ref input. Exceeding a hard limit exits 2
(or 3 for malformed/oversized input), never partial approval. Use smaller explicit
ranges for a one-time history audit; ordinary commits scan changed indexed files.

### Opt in to bounded GLB inspection

An accepted version-1 policy may include
`"glb": {"directories": ["apps/studio-web/src/assets"], "maxBytes": 8388608}`.
Use one to sixteen distinct canonical repository-relative directories made of
ASCII path segments; no dot segments, trailing dots, wildcards, or drive
prefixes. The per-file cap must be an integer above 2 MiB and at most 8 MiB.
Only regular non-executable lowercase `.glb` files below those directories
qualify, and only when the effective profile is strict. All other blobs retain
the 2 MiB cap and existing behavior.

This path checks the GLB 2 container, its UTF-8 glTF JSON (up to 2 MiB) and embedded buffer
lengths, requires an internal BIN chunk, and rejects external URIs and unsupported
container layouts. The selected detectors screen the embedded JSON; binary
payloads are not searched, so an otherwise clean GLB reports a partial-coverage
warning. This is not full glTF validation or a texture/binary secret scan.

The allowance comes only from the already accepted HEAD (staged scan) or BASE
(range/pre-push scan), never from the candidate or working copy. Land the policy
separately under normal policy-change checks, then use an accepted base containing
it for the asset batch. Explicit CLI-only policy ignores the GLB allowance.
The pinned reusable workflow defaults to CLI-only policy. Protected callers can
set `use_accepted_glb_policy: true` to read the accepted Git base policy while
still forcing strict/builtin. This requires an explicit, non-empty accepted base.

## GitHub consumer integration

`.github/workflows/commit-guard.yml` is a reusable workflow. It checks out the
candidate repository separately from a trusted scanner source pinned to an explicit
immutable commit. The workflow uses builtin-only screening with CLI policy by default. Its protected
opt-in reads only the accepted base GLB policy; it never reads candidate policy,
ignore configuration, or scanner code.
See `docs/commit-guard.md` for the caller template.

A reusable workflow and scanner SHA become usable remotely only after those files
have been reviewed and published. Required status checks must be configured by the
repository administrator; this implementation does not change repository rules.
Workflow and scanner-pin modifications themselves require trusted review.

GitHub Actions run after upload. Required checks can block merge, not the first
push's disclosure. Local pre-push is best-effort; GitHub's native push protection is
a separate feature with its own coverage and bypass rules. An internal remote is
not proof that existing credentials are safe: accepted legacy debt should still
have a planned migration and credential rotation when exposure warrants it.
