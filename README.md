<!--no-pdf-->
# CMSC 125 Problem Set 1 Starter

This C17 project (the 2017 edition of C) is the starter for the CMSC 125 Problem
Set 1 controller. The controller forks worker processes and decides which one
runs. It asks the running worker to stop with `SIGTSTP`. Each child starts the
same program again in worker mode, with `execvp`, and reports its ticks on
descriptor 1. The child waits for a release byte on descriptor 0 at birth and
after each stop.

In round robin, the controller requests preemption at the quantum if the worker
has ticks left. The worker may report additional ticks before it honors the stop
request.

This README gives the repository map, the commands, the starting state, and the
three host routes.

This project runs on Linux and macOS. On Windows, use WSL2 Ubuntu. The
controller uses POSIX calls only.

## Pair

Enter two names below. An assigned trio adds one entry.

- Full Name (`@github-username`)
- Full Name (`@github-username`)

## Files You May Change

You may change only these files and folders:

- `src/workload.c`
- `src/controller.c`
- `src/worker.c`
- `src/report.c`
- `ANALYSIS.md`, which you create
- The Pair section of `README.md`
- `student-cases/`, which holds the one case of your own

Everything else is fixed. The starter gives you `include/ps1.h`, `src/main.c`,
`src/clock.c`, and `src/trace.c` complete. `cases/`, `tools/check_cases.py`, and
the workflow are the grading corpus and its runner. The manual states every
rule these files follow.

## Layout

```
include/ps1.h       fixed interface: limits, codes, structures, prototypes
src/main.c          complete: the command line, the worker mode, and the exit codes
src/clock.c         complete: the CLOCK_MONOTONIC reading
src/trace.c         complete: the per-worker trace writer
src/workload.c      yours: read and validate a workload file
src/controller.c    yours: fork, dispatch, preempt, reap
src/worker.c        yours: the CPU-bound child
src/report.c        yours: response time, turnaround time, averages
cases/              the complete public corpus
student-cases/      the one boundary or failure case of your own
examples/           the worked examples, named by subtopic
tools/check_cases.py  the runner that grades the corpus
tools/check_invariants.py  the checker for claims the cases can't state
tools/check_parallel_test.py  the checker that a second run stays separate
ANALYSIS.md         the joint analysis that you create
Makefile run check.sh  the run contract
```

## Commands

```bash
make                # build build/cmsc-125-ps1
make clean          # remove the build directory
./run --policy rr --quantum 5 cases/normal/rr_two.work
./check.sh          # build, then run every published case in cases/
./check.sh student-cases  # build, then run the cases in student-cases/
```

`./run` passes its arguments to the binary. `--trace-dir DIR` writes the trace
files to `DIR` and defaults to `traces`.

`check.sh` is the complete public automated check. No hidden suite exists. Read
`tools/check_cases.py` before you trust a green run. The rubric separately
assesses Implementation Correctness, Structure and Cleanup, Joint Analysis, and
Collaboration.

## Exit Codes

| Code | Meaning |
|---|---|
| 0 | Every worker ran every tick of its burst and exited with status 0. |
| 65 | The program refused the command line or the workload file. |
| 70 | A worker failed, a system call did, the worker image couldn't start, or the program couldn't write the report. |
| 130 | `SIGINT` ended the run. The report is partial. |

## The First Run

A fresh clone builds without warnings. It passes 8 of the 59 cases and exits 1.
The 8 passing cases test nothing you wrote. They check command-line refusals.
`src/main.c` is complete, so it refuses a bad option before your code runs.

The same run reports no passing invariant check. The failed-fork check gives the
cause: `workload.c` isn't implemented, so the run fails at exit 65 before any
fork attempt.

That check loads two shims, small libraries the dynamic loader inserts into a
process. Each prints one line when it loads, the load line. One
shim interposes on `fork`: it replaces the library's `fork` with a version that
fails the second call. The other counts the forked child, so the check fails when
the path never reaps it.

A check reports a skip instead in two cases. With no fork load line it skips,
whatever the exit code, because nothing could interpose a `fork`. With a load
line and exit 0 it skips too, since it can't test failure handling.

The other 51 cases need `src/workload.c`, `src/controller.c`, `src/worker.c`,
and `src/report.c`. The workflow in the Actions tab is red for the same reason.
That state is correct for a starter. Your fork passes after you implement the
four files.

Enable workflows in the Actions tab after you fork the repository. GitHub
disables them on forks. The workflow run is part of the submission.

## Hosts

### Linux

These commands are for Ubuntu and Debian. `sudo` runs the next command with
administrator rights, and `-y` answers the confirmation prompts automatically.

```bash
sudo apt update
sudo apt install -y build-essential make git python3
```

On another Linux distribution, install a C compiler, `make`, `git`, and Python
3.9 or newer.

### macOS

Work on your Mac directly. Install the Command Line Tools, which provide the
C compiler, `make`, and `git`:

```bash
xcode-select --install
```

Check the Python version:

```bash
python3 --version
```

If it prints 3.9 or newer, you have what you need. If it is older, install
Python 3 with Homebrew:

```bash
brew install python3
```

Clone this repository and run every command on your Mac.

### Windows Through WSL2 Ubuntu

Check that you're running Windows 10 version 2004 or later, or Windows 11.
Press the Windows key and R, type `winver`, and press Enter. On Windows 10, the
**OS Build** number must be 19041 or higher.

Check that **virtualization** is on. WSL 2 runs Linux inside a **virtual machine**,
a computer that runs as a program, so the processor must allow it. Press Ctrl,
Shift, and Esc to open Task Manager. If the window is small, select **More
details**. Open **Performance**, then **CPU**. The **Virtualization** line must
say **Enabled**. If it says **Disabled**, turn it on in your laptop's **BIOS**
or **UEFI** settings, the setup screens your laptop can open before Windows
starts. The setting often goes by **Intel VT-x**, **AMD-V**, or **SVM Mode**.
Change that setting only.

Open PowerShell as an administrator, then install the Ubuntu 24.04 release.

```powershell
wsl --install -d Ubuntu-24.04
```

The `-d` flag selects the release, so this installs Ubuntu 24.04.

Restart Windows when the installer asks. After restart, **Ubuntu 24.04 LTS**
opens from the Start menu for the first launch. Create the Linux account and
password it asks for. On later days, start the same distribution from
PowerShell.

```powershell
wsl -d Ubuntu-24.04
```

A shell that you start this way opens in the Windows folder. Run `cd ~` first.

If `wsl` stops with the error code `0x80370102`, the virtual machine can't start.
Check the **Virtualization** line again. If it says **Disabled**, turn it on. If
it says **Enabled**, search the Start menu for **Turn Windows features on or
off** and check that **Virtual Machine Platform** is ticked. Restart Windows,
then run the command again.

`sudo` runs the next command with administrator rights. The `-y` flag
answers the confirmation prompts automatically.
Install the tools inside the Ubuntu terminal.

```bash
sudo apt update
sudo apt install -y build-essential make git python3
```

Work in the Ubuntu file system under your home directory. A checkout
under `/mnt/c` works but it's slower.

### Check

```bash
cc --version
make --version
git --version
python3 --version
```

`check.sh` needs Python 3.9 or newer. Ubuntu 24.04 ships Python 3.12, which
meets the floor.

## The Corpus

The 59 cases under `cases/` are the cases the instructor grades with. One
`.work` file holds a workload. One `.args` file holds the command line.
Each `.expect` file holds the expected exit code. A refusal or a fault also
states its diagnostic. A finished run states its paper schedule, which shows
the dispatch order without an overrun.

The one case your group writes lives under `student-cases/`. That folder holds a
short README and an example in the same three-file form. Run it with
`./check.sh student-cases`.

The runner replays each run from its traces and checks the policy decisions.
It checks the round-robin preemption decision at exactly `quantum` bytes. The
worker may report more ticks before it honors the stop request. A stopped worker
gains no tick before its next dispatch. Reported tick counts and averages must
match the run's trace.

The runner checks each reported millisecond value against its own trace, within
1 millisecond. It checks each millisecond average against the mean of those
trace values, within 1 millisecond. The runner also checks every rate against a
stated window. Host conditions change the cost of each tick, so the window is
wide, and a rate above its ceiling only asks for a rerun. An overrun moves ticks
between runs. The manual states the window and explains the overrun.

`check.sh` runs three checks in order: the public cases, the six invariant
checks, and the two parallel-run checks. The invariant checks cover signal
cleanup, a failed fork, unrelated processes, policy replay, an interrupt
cleanup, and the reap of every worker. No hidden suite exists.

The parallel-run checks keep two runs apart. One starts a separate run. Its
process must survive the checker. The other runs two checkers at once. Both must
agree.
