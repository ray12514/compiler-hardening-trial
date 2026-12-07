# Compiler hardening trial

Maintaining the shared Miniforge base installations? Use the
[short two-file handoff README](docs/miniforge-base-handoff.md) for the normal
sequence, or the [detailed rollout guide](docs/miniforge-base-rollout.md). They cover private
staging, review, promotion, permissions, native PEM filtering and user checks;
the standalone script also prints the sequence with `--base-guide`.
User-facing package change lists are collected in the
[Miniforge update index](docs/miniforge-updates/README.md).

## Download the Miniforge handoff

On the target system, open the directory where you want to put the handoff.
Copy and run this block to download the current script and teammate README from `main`.

```bash
curl -fsSL https://raw.githubusercontent.com/ray12514/compiler-hardening-trial/main/scripts/patch_miniforge_trust.py -o patch_miniforge_trust.py &&
curl -fsSL https://raw.githubusercontent.com/ray12514/compiler-hardening-trial/main/docs/miniforge-base-handoff.md -o README.md &&
python3 patch_miniforge_trust.py --version
```

Give your teammate `patch_miniforge_trust.py` and the downloaded `README.md`.
They start with that README. The download works from any directory with curl and internet access.

## Standalone hardening trial

Standalone procedures for measuring the correctness and runtime effects of
compiler hardening on FFTW, HDF5 and LAPACK, including parallel FFTW/HDF5 with
Open MPI and UCX.

The experiment uses GCC 12.5.0, Open MPI 4.1.8 and UCX 1.16.0. The runbooks
include toolchain bootstrap, flag qualification, direct source builds, matched
benchmark callers, paired measurements, ReFrame execution and Slurm campaigns.
Connected preparation and offline compute-node execution are documented.

Start with the [installation and trial workflow](docs/standalone-hardening/README.md).
Keep the checkout inside the trial working root as described there; build
artifacts and results live beside the checkout.

Continuing after the 16 October campaign? Use the
[fixed-caller workflow and next-session plan](docs/standalone-hardening/README.md#next-session-fixed-caller-application-pattern-assessment).
It reuses the completed libraries, supports ReFrame, and keeps the optional OSU
baseline separate from FFTW/HDF5 measurements.
The [automated OSU follow-up](docs/standalone-hardening/12-osu-screen.md) stages
sources on the login node, supports offline compute-node builds, and runs after
that next workflow completes.

Start the next session with [build verification, the 20-node batch job and an
updateable team summary](docs/standalone-hardening/15-verification-and-batch.md).
The submission script regenerates a shareable one-page summary from paired records.
The [three-slide team briefing](output/team-summary-2026-10-21/compiler-hardening-briefing-3slides.pdf)
shows the provisional results, test definitions, time interpretation and coverage follow-up.

**Builds complete and MPI qualification passed?** Run the
[all-package pilot and CSV export](docs/standalone-hardening/README.md#builds-complete-and-mpi-qualified-run-the-package-pilot)
next, using the existing allocation.

Builds finished and already holding multiple nodes? Start with
[qualification in the existing allocation](docs/standalone-hardening/README.md#qualify-an-existing-multi-node-allocation-before-the-sweep)
before package pilots and the longer campaign.

Already building from the earlier Planning checkout? Use the
[existing trial handoff](docs/standalone-hardening/README.md#existing-trial-from-the-earlier-planning-checkout)
to keep the same environment, build state and results while switching sources.

- [Experiment design and measurement controls](docs/standalone_compiler_hardening_performance_trial_v1.md)
- [Published performance evidence and its limits](docs/standalone_compiler_hardening_performance_evidence_v1.md)
- [Interpreting and presenting results](docs/standalone-hardening/09-results-presentation.md)
- [Run dense MPI workloads with WEKA core exclusions and CSV/HTML analysis](docs/standalone-hardening/README.md#after-the-pilot-run-production-density-workloads)
- [Production workload assessment and acceptance plan](docs/standalone-hardening/14-production-workload-plan.md)

The [16 October 2026 session report](output/pdf/compiler-hardening-session-report-2026-10-16.pdf)
summarizes operator-reported build/qualification progress, the package pilot and
dense MPI measurements. Its figures use provisional screenshot transcriptions;
the original result archives still need review, and the eight-node campaign is
incomplete. The [transcribed evidence](reports/2026-10-16/evidence.json) and
[report generator](reports/2026-10-16/build_report.py) accompany the report.
The older reporting examples use illustrative data. Record the procedure
commit, source checksums, exact build identities and allocation conditions with
every actual result. The [session handoff](docs/standalone-hardening/14-production-workload-plan.md#8-session-handoff--2026-10-16)
records the next analysis and deployment-comparison steps.

For the UCX optional Go-binding build failure, see the
[update and retry instructions](docs/standalone-hardening/README.md#if-ucx-stops-while-building-go-bindings).

For HDF5's `Could NOT find MFU` configure failure, use the
[parallel HDF5 update and retry steps](docs/standalone-hardening/README.md#if-parallel-hdf5-configuration-cannot-find-mfu).

For parallel `h5diff` output mismatches containing `UCX_PREFIX` warnings, use the
[runtime environment fix and continuation steps](docs/standalone-hardening/README.md#if-parallel-h5diff-tests-fail-with-ucx_prefix-warnings).

For MPI/PML errors or Mellanox setup, use the
[copy-and-paste diagnostics and system settings](docs/standalone-hardening/README.md#collect-mpi-and-fabric-diagnostics).
It locates the saved trial installations and prints the exact local report path
to share. Keep using this README and its linked workflow for current procedures.

For a stalled FFTW MPI check or a UD QP permission error, follow
[the bounded MPI startup diagnostic](docs/standalone-hardening/README.md#fftw-mpi-check-hangs-or-reports-a-ud-qp-permission-error)
before retrying the package suite. It compares startup components without
changing completed builds or saved runtime settings.
After startup passes, use [the package continuation steps](docs/standalone-hardening/README.md#continue-package-builds-after-startup-passes)
to save the component selection, check installation state and finish both build arms.

If UCX is already installed without RDMA support, follow
[the MPI graph recovery](docs/standalone-hardening/README.md#recover-a-completed-tcp-only-mpi-build-for-rdma).
It preserves serial progress, archives the old MPI graph, saves the RDMA
selection and rebuilds through the existing full/reference driver workflow.

Maintainers can exercise the UCX configure/binding regression using the pinned
release archive and a locally available Linux Go/GCC Docker image:

```bash
python3 scripts/check_ucx_go_bindings.py /path/to/ucx-1.16.0.tar.gz
```

The check verifies the archive checksum, runs the actual recipe's configure
command and optional-binding target with Go installed, and uses a disposable
container with networking disabled. It does not run the target-system package
builds or performance campaign.

The parallel HDF5 configuration regression uses the pinned release archive and
a local Linux image with CMake 3.26+, GCC, Python 3 and system Open MPI under
`/usr` (no MFU, libcircle or DTCMP required):

```bash
python3 scripts/check_hdf5_mpi_configure.py /path/to/hdf5-2.1.0.tar.gz --image YOUR_LINUX_MPI_CMAKE_IMAGE
```

It configures the actual recipe for both arms with system compilers and neutral
flags in a disposable container with networking disabled, and checks that MPI,
parallel test targets and regular tools remain enabled. Target GCC hardening,
package builds/tests and fabric qualification remain separate checks.

## Miniforge certificate maintenance

For the standalone CSE Miniforge certificate-maintenance script, see
[SSH retrieval, preview, updates and cse permissions](docs/miniforge-trust-maintenance.md).
