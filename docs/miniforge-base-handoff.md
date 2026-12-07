# Update the loaded Miniforge base

Copy `patch_miniforge_trust.py` and this `README.md` together from the shared
handoff folder. This directory only needs those two files. Confirm the script
prints revision 51 or newer with `python3 patch_miniforge_trust.py --version`.
Contact Ravon directly for a fresh copy or the detailed retrieval guide.
Load the intended site/compiler and Miniforge module. Run with Python 3.8+ as the
maintenance account (`cse` group), not root. The existing Miniforge installation
and other environments are kept. The same commands apply to systems waiting for
their first rollout and systems already updated.

**1. Review/approve the plan.**

Choose one supported Python series for this base. Prefer 3.12 or newer.
A plain `--promote` defaults to 3.12. To select Python 3.15, explicitly run:

```bash
python3 patch_miniforge_trust.py --promote --python 3.15
```

Use `--python 3.11`, `3.12`, `3.13`, or `3.14` to select another series.
The script stages the review in a new private directory. Conda selects a stable
patch within the chosen series, at or above the eMudhra fix minimum (3.11.18,
3.12.16, 3.13.18, 3.14.10, or 3.15.2). Check the selected Python version and
dependent changes in `comparison.csv`.
By default, every installed Conda package name is retained, including former dependencies
such as `mpi4py`, unless explicitly omitted or replaced by a documented migration.
Package versions/builds may change together. Conflicts stop the review; packages
are not silently dropped. Every new review refreshes packages, even after an
earlier rollout. No old stage directory is needed.
Run a fresh review with revision 51 and require **Review READY** before continuing.
The review checks the candidate's running Python against its package record.

**2. Apply that review.**

```bash
python3 patch_miniforge_trust.py --promote --apply
```

It automatically finds the saved review for this installation and uses its
Python choice. Apply installs the exact reviewed package set, merges OS CAs into native Miniforge PEMs through
the incident certificate/key filter, and normalizes eligible base/link permissions.
RHEL and SUSE certificate paths are detected locally. Known eMudhra incident
certificates/keys are filtered before writing; OS trust files stay unchanged.
Check the final status and the `Installed base Python verified` line. Read any
owner/access notes. The rollout covers Conda-managed packages in base. Review
tools installed separately with pip for compatibility with the chosen series.

Reviews default to `~/.cse-trust-reviews/`, separated by host and installation.
Each review/apply gets a new directory; existing records are preserved. Optional
`--log-dir PATH` chooses a location; an existing path gets a new suffixed sibling.
If the base or CA sources changed after review, rerun step 1, then step 2.
Use the normal maintenance window/recovery arrangements and stop concurrent base
updates/jobs before applying. Repeat for each distinct GCC/Intel installation.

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

**Find what was installed before an earlier update.** Run as the account that
performed that update:

```bash
python3 patch_miniforge_trust.py --find-records mpi4py
```

This reads saved inventories under `~/.cse-trust-reviews/` and
`~/.cse-trust-logs/`, showing the base, recorded status, package version/build
before and after, and full inventory paths. Add `--log-dir PATH` to search another
saved location. `absent` means the captured inventory lacks that package;
`not captured` means no inventory was saved for that side. A private candidate
does not establish that it was applied. These are metadata snapshots, not full
copies of the old installation. Conda inventories do not cover pip-only packages.

**Compare the original installation request with the updated base.**

If you have the original YAML or text file listing what was requested for the old
installation, that file alone is enough. No original installed-package inventory
or second requirements file is needed. With the intended current base loaded:

```bash
python3 patch_miniforge_trust.py --compare-spec /saved/original-environment.yml
```

For a Conda text package list, use `--compare-spec /saved/original-packages.txt`.
Every named Conda package in the original file is required in this check. A
missing `mpi4py` is reported as `missing-required` if it is listed there, and the
report prints a candidate-review command requesting it. Dependencies the solver
pulled in automatically do not need to match an old inventory. Current packages
outside the original list are `not-listed`, not presumed newly added.

Add `--comparison-output /new/report` to save JSON/CSV/Markdown output. To target
an installation explicitly, put its prefix before `--compare-spec`. An original
YAML `prefix:` does not select or modify the current installation. YAML parsing
uses safe ruamel.yaml/PyYAML locally, or the selected Miniforge's existing parser;
it does not install a parser. Pip subsections require a separate audit.

This is a presence check, with requested exact version/build differences shown
separately. Version ranges, imports, and MPI compatibility are not checked.
Conda's native `conda compare --prefix /current/base original-environment.yml`
also checks the file's version/build constraints when that stricter comparison
is wanted. Missing names do not establish repository unavailability; the new
candidate solve tests joint installability. No base changes occur during compare.

**Optional: compare a saved installed-package inventory.** This is a different
input type, useful only if such a snapshot exists:

```bash
python3 patch_miniforge_trust.py --compare-baseline /saved/source-packages.json
```

This only reads inventories. It accepts saved script inventories, `conda list
--json` output, environment JSON exports, and `@EXPLICIT` package URL lists.
To compare two saved files, add `--current-inventory /saved/current.json`.
To save private JSON/CSV/Markdown reports, add `--comparison-output /new/report`.
Saved comparisons do not establish what is installed now.

Use `--required-packages /saved/required-packages.txt` to declare the application
contract: one Conda package name/spec per line, or a JSON name/spec list or
from-history environment JSON. Names such as `mpi4py` are required even if they
were also dependencies of another package. Other missing baseline names remain
visible as `missing-not-required`; that does not prove they were dependencies.
Without a required-name manifest, missing packages are `missing-unclassified`
and need review. An `@EXPLICIT` inventory includes dependencies and cannot serve
as the required-name manifest. Pip-only records/sections need a separate audit.

A new known-good environment can export its recorded requests using
`conda export --from-history --format=environment-json`. Review that list before
adopting it as the CSE contract: bulk installers and all-package updates can put
dependency names into request history. Exporting the current environment after
loss is not a substitute for the original baseline. A curated required-name list
is the clearest record of the applications CSE intends to supply.

The comparison reports presence and version/build changes, not satisfiability of
version constraints or repository availability. It prints a candidate review
command for missing required names. Use the normal staged review to test their
joint installability; MPI runtime compatibility still needs target-system checks.
Comparison exit codes: 0 = no missing required names (or, without a manifest, no
missing baseline names); 1 = missing required/unclassified names; errors exit 2.
This optional comparison does not relax the updater's conservative retention
policy or automatically change any package.

If `mpi4py` was already removed, it cannot be inferred from the current base.
Request it explicitly in a new review, then apply only after reviewing the plan:

```bash
python3 patch_miniforge_trust.py --promote --add-package mpi4py
python3 patch_miniforge_trust.py --promote --apply
```

The additional request is saved with the review and solved with the other
packages through the approved Conda channels. An unavailable or incompatible
package stops review. Confirm the selected MPI implementation matches the
intended user setup before applying. `--repair-curl` remains a focused repair;
it is not the full refresh command.

**User check in the SCSC environment (after apply).**

Open a fresh shell, load the same normal site/compiler and Miniforge modules
that users load, and run from this script's folder. Prefer a representative
ordinary user account; the maintenance account can also run this check. It does
not need shared write access or change base permissions.

```bash
cse_check="$HOME/cse-user-check-$(date +%Y%m%d-%H%M%S)-$$"
python3 patch_miniforge_trust.py --verify-user "$cse_check"
python3 patch_miniforge_trust.py --report "$cse_check"
```

The test directory must be new; keep it and its reports if anything fails. This
checks curl HTTPS access, Conda creation/install in a private environment, pip
HTTPS download/install and a small wheel build, activation/imports, and private
write/rename/delete access. Test packages and caches stay under that private
directory. It does not update base packages, rewrite base certificates or change
shared permissions. It also audits base files (including Jedi/Typeshed stubs), ownership, modes and
file metadata before/after. Unexpected changes fail `base-unchanged`; inspect
`base-file-changes.json`. Other environment/package-cache trees are excluded
from that file walk; the test uses its own private caches. Package downloads/environment creation can take a few minutes.

Require **User verification: PASSED** in the output. In `verification.md`,
require the `base-unchanged` row to show `passed`. The report covers the account and operations tested; repeat
with an ordinary user to check their actual access. No live incident sites are
contacted. Other checks/repairs remain optional when troubleshooting.

**One-time repair for older Miniforge permissions (or whenever needed).** Load the affected
Miniforge setup and run as the account that owns the affected files. Confirm the
printed `Base` path matches that installation before applying:

```bash
python3 patch_miniforge_trust.py --version  # require revision 51 or newer
python3 patch_miniforge_trust.py --permissions-only
python3 patch_miniforge_trust.py --permissions-only --apply
```

Revision 41 sweeps the **entire selected Miniforge tree**, including `envs/`,
`pkgs/`, older nested Conda environments, dotfiles, `.git` and the hidden
`share/X11/.cse-trust-path-backups` tree. No filename/backup exclusion is applied.
It sets group `cse` and matching owner/group read/write/execute permissions.
It makes no package transactions or certificate-content changes. Already compliant
paths are skipped; hardlinks contained within the tree are updated once in place.
Credential/config files and keys also receive `cse` group read/write access:
files 0660, directories 2770, executables 0770, with no access for other users.
Public Python directories named `credentials`, `tokens` or `secrets` (including
Jedi/Typeshed Docker stubs) use ordinary shared modes: files 0664, directories
2775, executables 0775. X11 recovery backups use the group-only modes too.
POSIX group ACL entries/masks are repaired with `setfacl` when needed, retaining
named entries. A missing ACL tool or filesystem refusal is reported. Directory
links are not followed outside the tree. Other owners' paths cannot be changed
by group membership alone; review the printed skip report for owner/admin action.
It keeps owner UIDs: a maintainer's owner name can remain while group `cse` has
shared access. Changing the owner account itself is a separate owner/admin action. No `--promote` rerun is needed for this.

**Copy/archive as a group member.** The reader needs read access to files and
read/search access to directories; writing the archive requires write access only
in its destination. Use `.` to include dotfiles and backups; a shell `*` misses
dotfiles. Git ignore rules do not affect tar. Write the archive outside the source:

```bash
tar -cf /outside/path/miniforge.tar -C /path/to/miniforge .
```

**Pip install fails in the post-build user check.** Read its existing report
first; no rebuild or reinstall is needed to inspect the saved failure:

```bash
python3 patch_miniforge_trust.py --report "$cse_check"
```

Use the test directory printed earlier if `cse_check` is no longer set. Revision
38 shows the failed pip command, exit status and actual saved error. Give Ravon
that error and the failed check name; it distinguishes certificate/download,
package/build and Python/launcher failures without guessing.

**Additional startup checks for a PATH-selected Miniforge (no module required).**
If pip itself will not start, keep the failing setup selected and collect these
read-only checks in a new private directory. They install nothing and make no
shared permission changes:

```bash
cse_pip_check="$(mktemp -d "$HOME/cse-pip-check.XXXXXX")"
(
  cd "$cse_pip_check" || exit 1
  export PYTHONDONTWRITEBYTECODE=1 PIP_DISABLE_PIP_VERSION_CHECK=1
  type -a conda python python3 pip pip3
  conda info --base
  python -B -c 'import sys; print("Python:", sys.executable); print("Prefix:", sys.prefix)'
  python -B -m pip --version
  python -I -B -m pip --version
  pip --version
) > "$cse_pip_check/startup.txt" 2>&1
printf 'Pip startup report: %s\n' "$cse_pip_check/startup.txt"
```

If `python -m pip` works but `pip` fails, focus on the selected launcher/PATH and
its interpreter. If only `python -I -m pip` works, check `PYTHONPATH`/user-site
interference. If both fail, send Ravon the exact error from `startup.txt`; the
installer's age alone does not identify a repair. If startup succeeds but a
package download/install fails, run the private user check above and send its
failed check/report. Keep these reports private; do not reinstall or upgrade
shared packages merely to make this diagnostic pass.

`--approve` is an alias for `--promote`. The two maintenance commands above stay
the same; the user check is a separate validation after applying.
For the detailed base guide, **contact Ravon directly**. If a step fails, give
Ravon the failing command and printed review/test/log directory.
Keep those records. The promotion log's `000-user-changes/README.md` and CSV/JSON
files provide the user-facing package change list; private logs are not for publication.
