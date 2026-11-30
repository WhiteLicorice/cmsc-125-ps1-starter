#!/usr/bin/env python3
"""
check_invariants.py: checks the invariants outside the published case corpus.

These checks are part of the check. `check.sh` runs them after the public
corpus. Each one exercises a claim that the case corpus cannot state on its
own:

1. A worker killed by a signal is a fault, and nothing survives it.
2. A fork that fails after one child exists is a fault, and nothing survives
   it. The check loads a small shim through LD_PRELOAD. The shim prints a load
   marker when any process loads it, and a refusal marker when it refuses a
   second `fork`. A refusal marker proves that a `fork` call reached the shim. A
   load marker alone does not, because the shim refuses only the second call.
   When no refusal marker appears, the exit code decides. A run with no load
   marker reports a skip, whatever its exit code. Nothing could interpose the
   call, and a loader may abort the run itself. A run with a load
   marker at exit 0 reports a skip, because it cannot test failure handling. A
   load marker with a nonzero exit reports a failure that names the exit code
   and the first line of standard error. A shim that fails to compile reports a
   failure with the compiler diagnostic. The reap shim loads in the same run,
   so a controller that ends the forked child without reaping it fails here.
3. The controller signals only its own children. An unrelated process is
   still alive after a run.
4. Each run of one workload follows the policy. Two runs can make different
   decisions. The overrun can consume a worker's remaining burst or move a later
   decision. The check therefore replays each run from its own traces. It
   confirms the decisions that run made. The replay is the published runner's,
   so the check and the corpus agree.
5. A SIGINT run ends every worker and leaves none behind. The check sends the
   signal mid-run and then looks for a surviving process in the run's group.
6. Every worker is reaped on the success, fault, and SIGINT paths. A second
   preload shim counts the controller's children and prints one summary line at
   exit. Any child still on the list at exit was never reaped.

Usage: python3 check_invariants.py <work directory with a built starter>
Exit code: 0 when every check passes, 1 otherwise.
"""

import importlib.util
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

TIMEOUT = 30
PROCESS_NAME = "cmsc-125-ps1"
# The student program can print any bytes. A byte that is not UTF-8 is replaced,
# so the checks still report their failures.
DECODE = {"encoding": "utf-8", "errors": "replace"}


class Skip:
    """A check that could not run. The reason prints under the [SKIP] line."""

    def __init__(self, reason):
        self.reason = reason


def run(command, cwd, timeout=TIMEOUT):
    result = subprocess.run(command, cwd=cwd, capture_output=True,
                            timeout=timeout, **DECODE)
    return result.stdout, result.stderr, result.returncode


def processes_named(pgid):
    """Returns the PIDs of matching processes in this run's group.

    A separate run, in another checkout or another terminal, has its own
    group and stays out of this check.
    """
    result = subprocess.run(["ps", "-A", "-o", "pid=,pgid=,comm="],
                            capture_output=True, text=True, timeout=10)
    found = []
    for line in result.stdout.splitlines():
        fields = line.split(None, 2)
        if len(fields) == 3 and fields[1] == str(pgid) and PROCESS_NAME in fields[2]:
            found.append(int(fields[0]))
    return found


def children_of(pid):
    result = subprocess.run(["ps", "-A", "-o", "pid,ppid"], capture_output=True,
                            text=True, timeout=10)
    found = []
    for line in result.stdout.splitlines()[1:]:
        fields = line.split()
        if len(fields) == 2 and fields[1].isdigit() and int(fields[1]) == pid:
            found.append(int(fields[0]))
    return found


def kill_leftovers(pgid):
    """Removes what this run left behind. Other runs keep their processes."""
    try:
        os.killpg(pgid, signal.SIGKILL)
    except OSError:
        pass


def trace_has_event(trace_dir):
    """True once any trace file holds an event, so the run is under way."""
    for path in trace_dir.glob("*.trace"):
        for line in path.read_text(**DECODE).splitlines():
            if line.strip() and not line.lstrip().startswith("#"):
                return True
    return False


def check_killed_worker(work):
    """A worker killed by SIGKILL is reported as a fault, and nothing survives."""
    with tempfile.TemporaryDirectory(prefix="ps1-killed-") as scratch:
        traces = Path(scratch) / "traces-killed"
        process = subprocess.Popen(
            ["./run", "--policy", "fifo", "--trace-dir", str(traces),
             "cases/cleanup/sigint_mid_run.work"],
            cwd=work, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            start_new_session=True, **DECODE)

        # A fixed delay cannot serve here. A faster compiler turns the same
        # workload into a shorter run. A check that kills nothing tests nothing.
        # Wait for the first event, then give the run a moment to keep going.
        # The check waits for the first trace line. The controller creates the
        # trace file before any event.
        deadline = time.time() + 5.0
        while time.time() < deadline and process.poll() is None:
            if trace_has_event(traces):
                break
            time.sleep(0.005)
        time.sleep(0.02)

        killed = 0
        for pid in children_of(process.pid):
            try:
                os.kill(pid, signal.SIGKILL)
                killed += 1
            except ProcessLookupError:
                pass
        if killed == 0:
            process.kill()
            return "the runner found no worker to kill"

        try:
            stdout, stderr = process.communicate(timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            os.killpg(os.getpgid(process.pid), signal.SIGKILL)
            stdout, stderr = process.communicate(timeout=10)
            return "the controller did not exit after a worker was killed"

        problems = []
        if process.returncode != 70:
            problems.append(f"exit code: expected 70, got {process.returncode}")
        if "signal 9" not in stderr:
            problems.append(f"stderr does not name the signal: '{stderr.strip()}'")
        if "result faulted" not in stdout:
            problems.append("the report does not end in 'result faulted'")
        time.sleep(0.05)
        survivors = processes_named(process.pid)
        if survivors:
            problems.append(f"{len(survivors)} process(es) survived the fault")
            kill_leftovers(process.pid)
        return "\n       ".join(problems)


def check_unrelated_process(work):
    """A process the controller did not fork is still alive after a run."""
    with tempfile.TemporaryDirectory(prefix="ps1-bystander-") as scratch:
        traces = Path(scratch) / "traces-bystander"
        bystander = subprocess.Popen(["sleep", "4"], start_new_session=True)
        try:
            time.sleep(0.1)
            if bystander.poll() is not None:
                return "the bystander exited before the run"
            stdout, stderr, code = run(
                ["./run", "--policy", "stcf", "--trace-dir", str(traces),
                 "cases/normal/stcf_simultaneous.work"], work)
            if code != 0:
                return f"the run failed: exit {code}, stderr '{stderr.strip()}'"
            if bystander.poll() is not None:
                return "the controller signaled a process it did not fork"
            return ""
        finally:
            bystander.kill()
            bystander.wait(timeout=10)


def check_interrupt_cleanup(work):
    """A SIGINT run ends every worker and leaves none behind."""
    with tempfile.TemporaryDirectory(prefix="ps1-interrupt-") as scratch:
        scratch = Path(scratch)
        workload = scratch / "interrupt.work"
        workload.write_text("A 0 2048\n", encoding="utf-8")
        traces = scratch / "traces"
        process = subprocess.Popen(
            ["./run", "--policy", "fifo", "--trace-dir", str(traces),
             str(workload)],
            cwd=work, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            start_new_session=True, **DECODE)

        deadline = time.time() + 5.0
        while time.time() < deadline and process.poll() is None:
            if trace_has_event(traces):
                break
            time.sleep(0.005)
        time.sleep(0.02)
        if process.poll() is not None:
            return "the run ended before the signal"
        process.send_signal(signal.SIGINT)
        try:
            stdout, stderr = process.communicate(timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            kill_leftovers(process.pid)
            return "the controller did not exit after SIGINT"

        problems = []
        if process.returncode != 130:
            problems.append(f"exit code: expected 130, got {process.returncode}")
        if "result interrupted" not in stdout:
            problems.append("the report does not end in 'result interrupted'")
        time.sleep(0.05)
        survivors = processes_named(process.pid)
        if survivors:
            problems.append(f"{len(survivors)} process(es) survived the interrupt")
            kill_leftovers(process.pid)
        return "\n       ".join(problems)


def load_checker(work):
    """Loads the published case runner from the work copy."""
    path = work / "tools" / "check_cases.py"
    spec = importlib.util.spec_from_file_location("check_cases", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check_policy_validity(work):
    """Each run of one workload follows the policy.

    Two runs of one workload do not have to make the same decisions. The
    overrun can consume a worker's remaining burst, move a later decision, or
    shift a round-robin slice end. A comparison of two runs therefore proves
    nothing about a third. This check replays each run from its own traces with
    the published runner. It confirms the decisions that the policy of that run
    made.
    """
    with tempfile.TemporaryDirectory(prefix="ps1-policy-") as scratch:
        scratch = Path(scratch)
        workload = scratch / "reproducible.work"
        workload.write_text("A 0 100\nB 0 150\n", encoding="utf-8")
        checker = load_checker(work)
        workers = [w for w in checker.parse_work(workload) if w is not None]
        policy = "rr"
        quantum = 50

        for index, target in enumerate((scratch / "traces-repro-1",
                                        scratch / "traces-repro-2"), 1):
            stdout, stderr, code = run(
                ["./run", "--policy", policy, "--quantum", str(quantum),
                 "--trace-dir", str(target), str(workload)], work)
            if code != 0:
                return f"run {index} failed: exit {code}, stderr '{stderr.strip()}'"
            problems = []
            traces = checker.load_traces(target, workers, problems)
            if traces:
                checker.replay(workers, policy, quantum, traces, problems)
            if problems:
                return (f"run {index} does not follow the policy:\n       "
                        + "\n       ".join(problems))
    return ""


# The shim makes the second `fork` fail with EAGAIN, after one child already
# exists. It prints two markers. The load marker comes from a constructor, so
# it appears whenever any process of the run loads the library. The refusal
# marker appears only when the shim refuses the second `fork`. A first `fork`
# passes through unrefused, so a missing refusal marker does not show that no
# call reached the shim. A missing load marker means no process loaded the
# library. The exit code decides the two cases of a missing refusal. Exit 0
# means a run that finished with no refusal observed. A nonzero exit means a run
# that failed for its own reason.
FORK_SHIM_SOURCE = """
#define _GNU_SOURCE
#include <errno.h>
#include <dlfcn.h>
#include <stdio.h>
#include <unistd.h>

__attribute__((constructor))
static void ps1_fork_shim_loaded(void)
{
    fprintf(stderr, "ps1-fork-shim: loaded\\n");
}

pid_t fork(void)
{
    static int calls;
    pid_t (*real_fork)(void) = (pid_t (*)(void))dlsym(RTLD_NEXT, "fork");

    if (++calls == 2) {
        fprintf(stderr, "ps1-fork-shim: refusing fork\\n");
        errno = EAGAIN;
        return -1;
    }
    return real_fork();
}
"""

FORK_SHIM_MARKER = "ps1-fork-shim: refusing fork"
FORK_SHIM_LOAD_MARKER = "ps1-fork-shim: loaded"

# The reap shim counts every child the controller forks and every child it
# reaps. The controller exits through the C library, so the destructor runs and
# prints one summary line. That line holds the forks it made and the children it
# never reaped. A worker that leaves by `_exit` skips the destructor. A worker
# that returns from `main` prints a summary of its own. The check therefore reads
# the entry with the most forks, which is the controller's.
REAP_SHIM_SOURCE = """
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdio.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

#define PS1_SHIM_MAX_CHILDREN 64

static pid_t children[PS1_SHIM_MAX_CHILDREN];
static int child_count;
static int forks;

static void forget(pid_t pid)
{
    int i;

    for (i = 0; i < child_count; i++) {
        if (children[i] == pid) {
            children[i] = children[--child_count];
            return;
        }
    }
}

__attribute__((constructor))
static void ps1_reap_shim_loaded(void)
{
    fprintf(stderr, "ps1-reap-shim: loaded\\n");
}

__attribute__((destructor))
static void ps1_reap_shim_report(void)
{
    fprintf(stderr, "ps1-reap-shim: forked %d unreaped %d\\n",
            forks, child_count);
}

pid_t fork(void)
{
    static pid_t (*real_fork)(void);
    pid_t pid;

    if (real_fork == NULL) {
        real_fork = (pid_t (*)(void))dlsym(RTLD_NEXT, "fork");
    }
    pid = real_fork();
    if (pid > 0) {
        forks++;
        if (child_count < PS1_SHIM_MAX_CHILDREN) {
            children[child_count++] = pid;
        }
    } else if (pid == 0) {
        /* The child starts with no children of its own. */
        child_count = 0;
        forks = 0;
    }
    return pid;
}

pid_t waitpid(pid_t pid, int *status, int options)
{
    static pid_t (*real_waitpid)(pid_t, int *, int);
    pid_t got;

    if (real_waitpid == NULL) {
        real_waitpid = (pid_t (*)(pid_t, int *, int))dlsym(RTLD_NEXT, "waitpid");
    }
    got = real_waitpid(pid, status, options);
    if (got > 0) {
        forget(got);
    }
    return got;
}

pid_t wait(int *status)
{
    static pid_t (*real_wait)(int *);
    pid_t got;

    if (real_wait == NULL) {
        real_wait = (pid_t (*)(int *))dlsym(RTLD_NEXT, "wait");
    }
    got = real_wait(status);
    if (got > 0) {
        forget(got);
    }
    return got;
}
"""

REAP_SHIM_LOAD_MARKER = "ps1-reap-shim: loaded"
REAP_SHIM_SUMMARY = "ps1-reap-shim: forked "


def build_shim(directory, name, source):
    """Compiles one shim. Returns its path, or raises when it cannot build."""
    source_path = directory / f"{name}.c"
    source_path.write_text(source, encoding="utf-8")
    suffix = "dylib" if sys.platform == "darwin" else "so"
    library = directory / f"{name}.{suffix}"
    command = [os.environ.get("CC", "cc"), "-shared", "-fPIC", "-o",
               str(library), str(source_path)]
    if sys.platform != "darwin":
        command.append("-ldl")
    result = subprocess.run(command, capture_output=True, text=True, timeout=60)
    if result.returncode != 0:
        diagnostic = result.stderr.strip() or result.stdout.strip()
        if diagnostic:
            raise RuntimeError(diagnostic)
        raise RuntimeError(f"the compiler exited with status {result.returncode}")
    return library


def build_fork_shim(directory):
    """Compiles the fork-refusal shim."""
    return build_shim(directory, "fork_refusal", FORK_SHIM_SOURCE)


def build_reap_shim(directory):
    """Compiles the reap-counting shim."""
    return build_shim(directory, "reap_count", REAP_SHIM_SOURCE)


def reap_problem(stderr, expected_forks):
    """The verdict for one run under the reap shim.

    The shim prints a load marker when it loads and a summary at exit. A
    missing load marker is a skip, because nothing counted the children. The
    summary with the most forks belongs to the controller. A run that forked
    no worker never exercised the reap, so it fails.
    """
    if REAP_SHIM_LOAD_MARKER not in stderr:
        return Skip("the platform did not load the reap shim, so the check "
                    "cannot run")
    summaries = []
    for line in stderr.splitlines():
        if not line.startswith(REAP_SHIM_SUMMARY):
            continue
        # The rest of the line is "<forked> unreaped <unreaped>".
        fields = line[len(REAP_SHIM_SUMMARY):].split()
        if len(fields) == 3 and fields[1] == "unreaped":
            try:
                summaries.append((int(fields[0]), int(fields[2])))
            except ValueError:
                continue
    if not summaries:
        return ("the shim wrote no exit summary, so the controller did not "
                "exit through the C library")
    forked, unreaped = max(summaries)
    if forked == 0:
        return "the run forked no worker, so the check never exercised the reap"
    if forked < expected_forks:
        return (f"the run forked {forked} worker(s), fewer than the "
                f"{expected_forks} the case starts")
    if unreaped > 0:
        return f"{unreaped} child(ren) not reaped at exit"
    return ""


def reap_run(work, environment, arguments):
    """Runs one path under the shim. Returns its stderr, code, and process group."""
    process = subprocess.Popen(
        ["./run", *arguments],
        cwd=work, env=environment, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        start_new_session=True, **DECODE)
    try:
        stdout, stderr = process.communicate(timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        stdout, stderr = process.communicate(timeout=10)
        return stderr, None, process.pid
    return stderr, process.returncode, process.pid


def check_reap_all(work):
    """Every worker is reaped on the success, fault, and SIGINT paths.

    The success path reaps each worker as it finishes. The fault path reaps the
    rest after one worker dies. The interrupt path reaps every worker after
    SIGINT. The shim reports any child the controller never reaped.
    """
    directory = Path(tempfile.mkdtemp(prefix="ps1-reap-shim-"))
    try:
        try:
            library = build_reap_shim(directory)
        except (OSError, subprocess.SubprocessError, RuntimeError) as error:
            return f"the shim did not compile: {error}"
        environment = preload_environment(library)
        problems = []

        paths = (
            ("success", ["--policy", "fifo",
                         "--trace-dir", str(directory / "traces-success"),
                         "cases/normal/fifo_three.work"], 0, 3),
            ("fault", ["--policy", "rr", "--quantum", "2",
                       "--trace-dir", str(directory / "traces-fault"),
                       "cases/fault/crash_mid_burst.work"], 70, 2),
        )
        for name, arguments, expected_exit, expected_forks in paths:
            stderr, code, pgid = reap_run(work, environment, arguments)
            kill_leftovers(pgid)
            problem = reap_problem(stderr, expected_forks)
            if isinstance(problem, Skip):
                return problem
            if code is None:
                problems.append(f"the {name} path did not exit")
                continue
            if code != expected_exit:
                problems.append(f"the {name} path exited {code}, expected "
                                f"{expected_exit}")
                continue
            if problem:
                problems.append(f"the {name} path: {problem}")

        traces = directory / "traces-interrupt"
        process = subprocess.Popen(
            ["./run", "--policy", "rr", "--quantum", "25",
             "--trace-dir", str(traces), "cases/cleanup/sigint_mid_run.work"],
            cwd=work, env=environment, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, start_new_session=True, **DECODE)
        deadline = time.time() + 5.0
        while time.time() < deadline and process.poll() is None:
            if trace_has_event(traces):
                break
            time.sleep(0.005)
        time.sleep(0.02)
        if process.poll() is not None:
            _, stderr = process.communicate()
            problem = reap_problem(stderr, 4)
            if isinstance(problem, Skip):
                return problem
            problems.append("the interrupt path ended before the signal")
        else:
            process.send_signal(signal.SIGINT)
            try:
                _, stderr = process.communicate(timeout=TIMEOUT)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.communicate(timeout=10)
                stderr = ""
                problems.append("the controller did not exit after SIGINT")
            else:
                if process.returncode != 130:
                    problems.append(f"the interrupt path exited "
                                    f"{process.returncode}, expected 130")
                else:
                    problem = reap_problem(stderr, 4)
                    if isinstance(problem, Skip):
                        return problem
                    if problem:
                        problems.append(f"the interrupt path: {problem}")
        kill_leftovers(process.pid)
        return "\n       ".join(problems)
    finally:
        shutil.rmtree(directory, ignore_errors=True)


def preload_environment(*libraries):
    """Both preload variables are set. Each platform reads the one it knows.

    The value holds every given library, in order. Both loaders separate
    entries with a colon.
    """
    environment = os.environ.copy()
    paths = os.pathsep.join(str(library) for library in libraries)
    environment["LD_PRELOAD"] = paths
    environment["DYLD_INSERT_LIBRARIES"] = paths
    return environment


def check_fork_failure(work):
    """A failed fork after one child starts is a fault. The check must find no
    worker process left alive, and the child that was forked must be reaped.

    The branches are decided in this order. A refusal marker runs the ordinary
    checks. No load marker is a `Skip`, whatever the exit code, because nothing
    could interpose a `fork` and a loader can abort the run itself. A load
    marker with exit 0 is a `Skip`, because the run cannot test failure
    handling. A load marker with a nonzero exit is a failure. The refusal marker
    proves a refusal. Its absence does not prove that no `fork` reached the
    shim, because the shim refuses only the second call.

    The fork shim and the reap shim load together. The failed-fork path is the
    fifth exit path, so its reap needs its own count.
    """
    directory = Path(tempfile.mkdtemp(prefix="ps1-fork-shim-"))
    try:
        try:
            fork_library = build_fork_shim(directory)
            reap_library = build_reap_shim(directory)
        except (OSError, subprocess.SubprocessError, RuntimeError) as error:
            return f"the shim did not compile: {error}"
        traces = directory / "traces"
        process = subprocess.Popen(
            ["./run", "--policy", "fifo", "--trace-dir", str(traces),
             "cases/normal/fifo_three.work"],
            cwd=work, env=preload_environment(fork_library, reap_library),
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            start_new_session=True, **DECODE)
        try:
            stdout, stderr = process.communicate(timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            os.killpg(os.getpgid(process.pid), signal.SIGKILL)
            stdout, stderr = process.communicate(timeout=10)
            return "the controller did not exit after a fork failed"

        if FORK_SHIM_MARKER in stderr:
            return fork_refused_outcome(process.returncode, stdout, stderr,
                                        process.pid)

        # No process loaded the shim, so nothing could interpose the
        # controller's `fork`. That holds whatever the exit code, because a
        # loader that refuses the inserted library can abort the run itself.
        if FORK_SHIM_LOAD_MARKER not in stderr:
            return Skip("the platform did not load the shim, so the check "
                        "cannot run")

        # The shim reached a process but saw no refusal. A run at exit 0 cannot
        # test failure handling. Neither case shows that no `fork` call reached
        # the shim, because the shim refuses only the second call.
        if process.returncode == 0:
            return Skip("the shim loaded, but no fork refusal was observed at "
                        "exit 0, so the run cannot test failure handling")

        return failed_run_outcome(process.returncode, stderr)
    finally:
        shutil.rmtree(directory, ignore_errors=True)


SHIM_PREFIXES = ("ps1-fork-shim:", "ps1-reap-shim:")


def first_controller_line(stderr):
    """The controller's first stderr line. The shims' own markers go first."""
    lines = [line for line in stderr.splitlines()
             if line.strip() and not line.startswith(SHIM_PREFIXES)]
    return lines[0] if lines else "no output"


def failed_run_outcome(returncode, stderr):
    """A run that exited nonzero with no refused fork failed for its own
    reason. The message reports that, and claims nothing about forking."""
    return ("the run failed before any fork was refused: "
            f"exit code {returncode}, "
            f"first stderr line '{first_controller_line(stderr)}'")


def fork_refused_outcome(returncode, stdout, stderr, pgid):
    """The ordinary path: a fork was refused, so every claim applies."""
    problems = []
    if returncode != 70:
        problems.append(f"exit code: expected 70, got {returncode}")
    if "result faulted" not in stdout:
        problems.append("the report does not end in 'result faulted'")
    if "cannot fork worker" not in stderr:
        problems.append("stderr does not name the fork failure: "
                        f"'{stderr.strip()}'")
    problem = reap_problem(stderr, 1)
    if isinstance(problem, Skip):
        problems.append("the reap shim did not load, so the failed-fork path's "
                        "reap is unproven")
    elif problem:
        problems.append(f"the failed-fork path: {problem}")
    time.sleep(0.05)
    survivors = processes_named(pgid)
    if survivors:
        problems.append(f"{len(survivors)} process(es) survived the fault")
        kill_leftovers(pgid)
    return "\n       ".join(problems)


CHECKS = [
    ("a killed worker is a fault, and it cleans up", check_killed_worker),
    ("a failed fork is a fault, and it cleans up", check_fork_failure),
    ("the controller signals only its own children", check_unrelated_process),
    ("each run follows the policy", check_policy_validity),
    ("a SIGINT run leaves no worker behind", check_interrupt_cleanup),
    ("every worker is reaped on every exit path", check_reap_all),
]


def main():
    if len(sys.argv) != 2:
        print("usage: python3 check_invariants.py <work directory>", file=sys.stderr)
        return 1
    work = Path(sys.argv[1]).resolve()
    if not (work / "run").exists():
        print(f"'{work}' holds no run entry point.", file=sys.stderr)
        return 1

    failures = 0
    skipped = 0
    for title, check in CHECKS:
        try:
            problem = check(work)
        except Exception as error:  # one broken check must not hide the rest
            problem = f"the check could not run: {error}"
        if isinstance(problem, Skip):
            skipped += 1
            print(f"[SKIP] {title}\n       {problem.reason}")
        elif problem:
            failures += 1
            print(f"[FAIL] {title}\n       {problem}")
        else:
            print(f"[PASS] {title}")
    ran = len(CHECKS) - skipped
    summary = f"\n{ran - failures}/{ran} invariant checks passed"
    if skipped:
        summary += f", {skipped} skipped"
    print(summary + ".")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
