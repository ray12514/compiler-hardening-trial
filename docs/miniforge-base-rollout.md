# Miniforge base rollout: team handoff

Use the [short two-step README](miniforge-base-handoff.md) with revision 51 or newer.
Copy the updated script and README together; no repository checkout is needed on
the target system. Load the intended site/compiler and Miniforge module first.

## Required sequence: review/approve, then apply

```bash
python3 patch_miniforge_trust.py --promote --python 3.12  # select the supported series you want
python3 patch_miniforge_trust.py --promote --apply
```

Review the first command's planned changes and require **Review READY** before
running the second. No old stage path, separate staging command, or preliminary
package update is needed. `--approve` is an alias for `--promote`.

Use revision 51 on every system, including installations that ran an earlier
rollout. Start with a fresh review. Supported choices are 3.11 through 3.15,
with 3.12 as the default. To approve Python 3.15, start the review with
`--promote --python 3.15`, including on a base that already runs 3.15.
Conda stays within the chosen series and selects a stable release with the
eMudhra key block (CVE-2026-115557). The corresponding patch minimums are
3.11.18, 3.12.16, 3.13.18, 3.14.10, and 3.15.2. The private candidate and
applied base check the running interpreter. Apply reads and displays the saved
choice. To switch series, create a new review. The Python option also works
with `--stage NEW_DIR` for a manual private candidate.

Conda resolves Python and its dependent builds together. Review `comparison.csv`
for version and build changes when moving between Python series. The site must
have the compatible packages in its approved channels or offline mirror. Resolve
any reported conflicts before applying. For tools previously installed with pip,
review their compatibility with the chosen Python series separately.

By default, each review stages a full compatible refresh, including packages previously
installed as dependencies. Existing package names are required unless explicitly
omitted or replaced by a documented migration; their old versions/builds are not
frozen. A conflicting or unavailable requirement stops review rather than silently
dropping that package. This also applies to already maintained bases. The focused
`--repair-curl` command retains its narrower purpose.

Apply finds the saved review for the loaded installation. It uses the reviewed
package versions/builds/checksums, includes the filtered OS-to-native-PEM merge,
and normalizes eligible base/link permissions. OS bundle discovery covers RHEL
and SUSE. Known incident certificates/public keys are removed before writing and
native files are screened afterward. Administrator trust files remain unchanged.
No extra trust/merge/permissions command or `use-ca.sh` step is required.

Reviews live under `~/.cse-trust-reviews/`, separated by host and resolved base.
Every review and apply log gets a fresh directory. `--log-dir PATH` optionally
chooses a location; an existing name gets a new suffixed sibling without changing
its contents. The latest pointer selects a review; it does not overwrite review
artifacts. An unsuccessful new review cannot select an older ready review.

If the base, selected CA inputs, script revision or saved plan changes between
review and apply, the operation stops: run the same review command again, then
apply. After a successful apply, a later refresh starts with a new private
candidate and review. Installation-specific
records prevent a GCC review from being used for an Intel prefix or another host.
Different machines do not need identical package versions.

Use the normal maintenance account (`cse` group), maintenance window/recovery
arrangements, and stop concurrent base jobs/updates before apply. Read final
status and owner/access skips; group membership cannot change another owner's
files. Other environments and the Miniforge installer are kept. Shared prefixes
mounted on several machines should be maintained once, without competing updates.

## Find previous package inventories and restore a missing request

As the account that performed the earlier update, run:

```bash
python3 patch_miniforge_trust.py --find-records mpi4py
```

This read-only lookup searches `~/.cse-trust-reviews/` and `~/.cse-trust-logs/`.
It prints the recorded base and status, before/after package identities and full
inventory paths. Use `--log-dir PATH` to include a custom saved location. It does
not require a loaded module or maintenance group. An optional positional base
path filters the results to that installation.

Private stages save `source-packages.json` and `candidate-packages.json`.
Applied runs save `000-before-packages.json`, `000-before-explicit.txt`, a copy of
`conda-meta/history`, and a verified `000-after-packages.json` when the package
transaction succeeds. Under automatic reviews these are nested in the review's
`stage/`, `preview/`, and `apply-*/promotion/` directories. Earlier revisions and
failed runs may have incomplete evidence: `not captured` is different from
`absent`. These are inventories/configuration records, not complete binary
backups. Conda inventories do not establish which pip-only packages were present.

Revision 41 selected only graph roots and explicit history requests for a fresh
candidate; a package such as `mpi4py` could disappear if its old parent stopped
depending on it. It also switched maintained bases to version-preserving curl
maintenance. Revision 42 retains installed Conda names and performs a full refresh
for every new automatic review. An older unpromoted candidate that omits installed
names without recorded omissions/replacements is rejected.

If a package was already removed, explicitly add its name to a new reviewed solve:

```bash
python3 patch_miniforge_trust.py --promote --add-package mpi4py
python3 patch_miniforge_trust.py --promote --apply
```

Require **Review READY** and review the complete proposed package/MPI changes
between these commands. The addition is retained in the saved review; apply
checks that exact candidate. `--add-package` is repeatable and is also supported
with `--stage NEW_DIR`. It cannot amend an already staged plan. Review failures
do not trigger a pip fallback or a base transaction. A successful solve selects
compatible versions; it does not promise every independent upstream latest
release. The target system still needs its normal user/MPI runtime verification.

## Compare the original installation specification with the updated base

The original Conda YAML or text package request is sufficient. No historical
installed inventory and no separate required-name list are needed. With the
intended updated base loaded:

```bash
python3 patch_miniforge_trust.py \
  --compare-spec /saved/original-environment.yml \
  --comparison-output /new/private/request-comparison
```

For the original text package list, pass that file to `--compare-spec` instead.
The command treats each listed Conda package as required. If `mpi4py` is listed
but absent now, it reports `missing-required` and prints a new candidate-review
command using `--promote --add-package mpi4py`. Automatically resolved
dependencies can differ; packages not named in the original file are reported
as `not-listed`, not claimed to be new additions. The input YAML field named
`dependencies` contains the requested package specifications, not an enumeration
of all dependencies that the solver previously installed.

An optional positional prefix selects the actual current installation. The
YAML's old `name`, `prefix`, channels and variables do not select or configure
that current installation. Parsing uses safe ruamel.yaml/PyYAML in the running
Python, or an isolated read-only parser subprocess in the selected Miniforge if
needed. It downloads nothing. Conda pip subsections are rejected for separate
review rather than silently treated as Conda-managed packages.

The comparison checks package presence and reports exact requested version/build
identity differences separately. It does not enforce arbitrary version ranges
or test imports/MPI behavior. For checking the original file's complete version/
build constraints, Conda's native command is
`conda compare --prefix /current/base original-environment.yml`. A missing
package is not proof that it is unavailable; use the printed reviewed-candidate
command to test compatible installation before deciding whether to apply.

## Optional comparison using an installed-package inventory

Revision 43 adds an optional read-only control. For example, with the intended
base loaded:

```bash
python3 patch_miniforge_trust.py \
  --compare-baseline /saved/source-packages.json \
  --required-packages /saved/required-packages.txt \
  --comparison-output /new/private/baseline-report
```

The first input supplies original package identities. It may be the script's
`source-packages.json` or `000-before-packages.json`, a `conda list --json` export,
an environment JSON export, or an `@EXPLICIT` package URL export. A full inventory
does not establish which packages were requested as applications. An explicit
artifact export also contains dependencies; its name is not an intent claim.

The optional second input declares the package names CSE requires. It accepts one
Conda name/spec per line, a JSON array of name/spec strings, environment JSON
specifications, or an object containing `required_packages` or `explicit_requests`.
A full record inventory is rejected as a required-name list. A package can be
both explicitly required and a dependency; the explicit requirement wins.
The required-name list determines the comparison contract only; it does not
automatically relax update retention or authorize package removal.

| Observed condition | Comparison result |
| --- | --- |
| Required name absent | `missing-required`; exit 1 |
| Other baseline name absent with a required-name manifest | `missing-not-required`; visible for review |
| Baseline name absent with no manifest of required names | `missing-unclassified`; exit 1 |
| Name present with a different exact version/build | `changed-version` or `changed-build`; not itself a failure |

Without a required-name manifest, no missing original names is required for exit
0. `required_by` in the JSON report shows old dependency relationships where the
inventory contains them; graph position is not proof of application intent.
The comparison evaluates names and exact version/build identity differences, not
arbitrary MatchSpec constraints, channel equivalence, imports or MPI ABI behavior.
Pip-only entries are rejected with a separate-audit message rather than silently
treated as Conda requirements.

Use `--current-inventory /saved/current.json` instead of a live prefix to compare
two saved files without module or Conda access. A positional prefix selects a
specific current installation without loading a module. The report directory
must be new and outside Conda environments; files are private JSON, CSV and
Markdown. The comparison performs no package search, solve, installation or
base writes. Missing does not establish unavailable. For YAML environment files,
Conda also provides its native `conda compare --prefix /current/base original.yml`,
which checks the specifications in that file, including version/build constraints.

For future known-good baselines, retain both a full inventory and a reviewed
application contract. `conda export --from-history --format=environment-json`
exports recorded requests, but bulk installs and previous maintenance snapshots
can include every dependency in that history. Review it rather than treating the
history as a definitive CSE service contract. After a package has been lost, a
current export cannot replace original evidence of intended functionality.

The report prints a new `--promote --add-package ...` review command for missing
required names. Running that prepares a candidate under the normal channel and
review controls; it is the joint dependency solve, not the inventory comparison,
that tests installability. Review MPI selection and verify the target runtime
before claiming restored user functionality. Apply remains a separate step.

Primary references: [Conda compare](https://docs.conda.io/projects/conda/en/stable/commands/compare.html),
[Conda export and --from-history](https://docs.conda.io/projects/conda/en/stable/commands/export.html).

## 1. Retrieve the script and short README, then load the intended setup

Use your usual GitHub SSH access. Run this from the intended handoff directory,
including an existing export folder. The command checks the fetched revision
before replacing the two files.
It writes the standalone script and short guide (`README.md`) into that current
directory, along with their source commit record. No repository checkout is kept:

```bash
(
  set -e
  cse_fetch_dir="$(mktemp -d)"
  trap 'rm -rf -- "$cse_fetch_dir"' EXIT
  git clone --depth 1 --single-branch --branch main \
    --filter=blob:none --no-checkout \
    git@github.com:ray12514/compiler-hardening-trial.git \
    "$cse_fetch_dir/repo"
  git -C "$cse_fetch_dir/repo" show HEAD:scripts/patch_miniforge_trust.py \
    > "$cse_fetch_dir/patch_miniforge_trust.py"
  git -C "$cse_fetch_dir/repo" show HEAD:docs/miniforge-base-handoff.md \
    > "$cse_fetch_dir/README.md"
  cse_version="$(python3 "$cse_fetch_dir/patch_miniforge_trust.py" --version)"
  if ! test "${cse_version##* }" -ge 51; then
    echo "Expected Miniforge script revision 51 or newer. Fetched $cse_version." >&2
    exit 1
  fi
  git -C "$cse_fetch_dir/repo" rev-parse HEAD > "$cse_fetch_dir/patch_miniforge_trust.commit"
  cp "$cse_fetch_dir/patch_miniforge_trust.py" "$cse_fetch_dir/README.md" \
    "$cse_fetch_dir/patch_miniforge_trust.commit" .
  echo "$cse_version"
)
```

The script and README come from the same commit. Open `README.md` for the short
step-by-step sequence. If the target system lacks Git or repository access, run
retrieval on your workstation and transfer the script and README together via
your normal shared folder or SSH copy. The commit record is optional for the
teammate.

Omit `--filter=blob:none` if the site's Git is too old to support it. Load the
site's usual environment/compiler modules, then its intended Miniforge module.
Start with a fresh shell when switching between GCC and Intel setups so old
activation/export settings do not select the previous installation or CA file.

```bash
python3 patch_miniforge_trust.py --version  # revision 51 or newer
python3 patch_miniforge_trust.py --base-guide
```

The script discovers the base from `CONDA_EXE` or `conda` on `PATH` and reports
the path it selected. Confirm it is the intended installation. No system name
is needed. If the loaded setup is ambiguous, every operation also accepts an
explicit Miniforge path before its flags.

Private staging needs read access to base and write access in your home. Shared
promotion and native PEM maintenance require the maintenance account's effective
access and membership in the exact `cse` group. Do not run as root. Normal user
verification needs no maintenance write access or `cse` membership.

## If the Python 3.14 review cannot solve

Load the affected Miniforge. If you need to move the shared base to Python
3.14 and have no old package list, use this one command:

```bash
python3 patch_miniforge_trust.py --promote --python 3.14 --from-installed --apply
```

It uses the installed package records and any available Conda history. Old
logs, a YAML file and history entries are optional. Conda still needs the
`conda-meta/history` marker file in the base, even when it is empty. If the
file itself is missing, restore it from a backup of that installation.

The script solves, checks and applies a compatible set in one run. It keeps
top-level packages, recorded requests, installed `mpi4py` and the core security
packages. Conda may remove dependencies the selected packages no longer need.
If a package is essential to your team, include it with `--add-package PACKAGE`.
Omit `--apply` if you want to see the plan first.

If the previous review failed, print the full saved solver output without
rerunning the solve:

```bash
python3 patch_miniforge_trust.py --report /path/to/failed-review --verbose
```

Use the printed review folder. Look for the package that requires a different
Python series, ABI or library range and the parent package that requires it.
A mention of Boost, LLVM or libxml in the output can be part of a dependency
chain. If the actual blocker is a top-level request the team can drop, rerun
the installed-package command with `--stage-skip PACKAGE`. Conda can still include that
package when a retained application needs it. Use `--package-set FILE` instead
when you have the original Conda request list or a suitable pre-update
`source-packages.json` or `000-before-packages.json`. To find old snapshots,
run `python3 patch_miniforge_trust.py --find-records python` as the account
that ran the earlier update.

## Optional inspection and troubleshooting

The normal sequence already performs required checks. These are available when
needed; they are not additional mandatory rollout commands:

- `--report PRINTED_REVIEW_OR_RUN_DIR`: read saved review/run evidence without
  changes or network access. A saved review is not evidence of completed apply.
- `--inspect-trust`: inspect current native certificate files and configuration.
- `--check-curl --curl-url https://your-service.example/`: test the installed curl.
- `--verify-user NEW_HOME_DIR`: exercise private Conda/pip downloads, environment
  creation, activation, local wheel build and permissions as a representative user.
- `--trust-only`, `--repair-curl`, `--permissions-only`: independent focused repairs.

Fresh-shell/module reloads and normal application/user tests remain useful when
validating a rollout. Successful downloads do not prove rejection of every bad
chain. Optional `--chains-dir PATH` verifies supplied incident chains offline;
no live incident test sites are probed. If a step fails, give Ravon the failing
command and printed directory; do not repeatedly apply a failed/changed review.

### User check after apply

In a fresh shell, load the normal SCSC/site/compiler and Miniforge modules and
run from the script's folder, preferably as a representative ordinary user:

```bash
cse_check="$HOME/cse-user-check-$(date +%Y%m%d-%H%M%S)-$$"
python3 patch_miniforge_trust.py --verify-user "$cse_check"
python3 patch_miniforge_trust.py --report "$cse_check"
```

This checks curl HTTPS, private Conda creation/install, pip download/install and
wheel build, activation/imports and private write/rename/delete permissions.
It keeps packages/caches/test environments under that new home directory and
checks that base metadata/configuration/PEMs stayed unchanged. It does not update
base packages/certificates or normalize shared permissions. Require overall
`passed` status and a `passed` result for the `base-unchanged` row in
`verification.md`; preserve failure logs.
Downloads/environment creation may take a few minutes. These checks cover the
account exercised, so use an ordinary account to assess normal user access.
For the detailed base guide or help with a failure, contact Ravon directly.

Older explicit `--stage NEW_DIR`, `--report STAGE_DIR`, `--promote STAGE_DIR`,
`--promote STAGE_DIR --apply` workflows still work for existing operators. They
are an advanced/manual interface, not prerequisites for the two-step sequence.

## Record completion, then repeat for the next installation

### Generate the user-facing package change list

Revision 29 automatically saves `000-user-changes/README.md`, `packages.csv`,
`packages.json` and `manifest.json` in the printed private update log directory
after it verifies the installed package inventory. The list contains every
Conda-managed package: added, removed, changed version, changed build or unchanged,
with before/after versions and build identifiers. Version changes are not
necessarily upgrades. A package-only list does not certify permissions or TLS.

For an installation already updated, generate the same shareable files from its
saved **promotion/update** log directory, not a later certificate-only or user
test directory:

```bash
python3 patch_miniforge_trust.py --export-changes /path/to/completed-promotion-log \
  --changes-output "$HOME/miniforge-release-notes/base-update-1"
```

This reads saved files only: no module, shared write access, network, dependency
solve or rebuild is needed. The output directory must be new. Without
`--changes-output`, output goes into the saved run's new `user-changes` directory.

Evidence labels distinguish what can be recovered:

| Label | Available evidence |
| --- | --- |
| `verified-installed` | Full recorded installed inventories, or an older saved approval manifest matched to a recorded successful package promotion |
| `limited-installed-summary` | An older successful update summary lists some actual changes; build IDs and unchanged/unrecorded packages may be unavailable |
| `candidate-only` | A ready stage comparison, clearly headed **NOT INSTALLED**; it does not establish a completed rollout |

Older successful promotions retain both original versions/builds and the accepted
set in `approved-promotion-plan.json`; the original private candidate directory
does not have to remain available for that reconstruction. Missing or inconsistent
evidence is reported rather than replaced by assumptions about today's installed
base. Failed/incomplete candidates are not exported as completed package lists.

Review the output and rollout status before publication. Copy **only** these four
generated files into the approved user-readable documentation/storage location,
with a distinct machine/installation/date folder, and add its link to the
[Miniforge update index](miniforge-updates/README.md). Do not give users the private
run logs, raw inventory/explicit package URLs or permission-owner reports. The
export omits those details and credentials. Its files have readable modes, but
private home/log-directory parents can still prevent other users from reading
them; check access from an ordinary user account at the final published location.
No upload, publication, user notification or index entry is created automatically.

### Retain the maintenance record

Keep the script's source commit, selected base path, loaded setup, accepted stage
and comparison, promotion/permission reports, certificate results and user test
results together. Record remaining skips and any intentionally untested checks.
Keep these records with a Spack-installed base: its original DAG hash does not
change when Conda updates the contents.

Repeat the two commands after loading the next distinct GCC/Intel installation.
Do not use `--all-envs`, `--only`, remove other baseline environments or replace
the Miniforge installer in this rollout. Those other environments are a later
separate sweep.

For command details and failure-specific recovery, see the
[full maintenance reference](miniforge-trust-maintenance.md). The standalone
script's `--base-guide` prints the short ordered sequence without accessing an
installation, changing files or contacting the network.
