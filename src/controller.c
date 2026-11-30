/*
 * controller.c: yours. The scheduler.
 *
 * The controller forks the workers and decides who runs from the work clock.
 * It asks a worker to stop with SIGTSTP and releases it with one byte on its
 * control pipe. It writes the traces and reaps every child on every exit path.
 * See "The Controller" and "The Run Contract" in the manual.
 */
#include "ps1.h"

ps1_status ps1_controller_run(const ps1_workload *wl, const ps1_options *opts,
                              ps1_run *run, ps1_diag *diag)
{
    /* TODO: Record each worker's arrival and burst in *run.
       Set its first dispatch tick and finish tick to -1 before the run.
       See "Its Bookkeeping, Per Worker" in the manual. */

    /* TODO: Install the SIGINT handler without SA_RESTART.
       An interrupted read returns -1 and sets errno to EINTR. The controller checks the handler's flag.
       Ignore SIGPIPE in the same setup with signal(SIGPIPE, SIG_IGN).
       See "Every Exit Path" and "The Signal Contract" in the manual. */

    /* TODO: Open the trace writer for opts->trace_dir.
       See "The Trace" in the manual. */

    /* TODO: Write one event for every dispatch, preemption, stop, and completion.
       cases/worked/rr.work
       See "The Trace" in the manual. */

    /* TODO: Create one progress pipe for each worker.
       cases/normal/fifo_single.work
       See "The Progress Pipe" in the manual. */

    /* TODO: Create one control pipe for each worker.
       The worker reads its release bytes from descriptor 0.
       See "The Progress Pipe" in the manual. */

    /* TODO: Fork every worker before the first dispatch.
       In the child, close the other workers' progress and control
       descriptors. Close this worker's control write end and progress read
       end. Point descriptor 0 at the control read end and descriptor 1 at the
       progress write end with dup2. Close each retained original after its
       dup2 succeeds. The worker writes its ticks to descriptor 1 and reads its
       releases from descriptor 0.
       Then replace the child with execvp. Pass ps1_self, "--worker", the
       index as text, and opts->path. The worker runs the same program.
       cases/normal/max_workers.work
       See "The Progress Pipe" and "Replacing the Program Image" in the manual. */

    /* TODO: Release a worker by writing one byte on its control pipe.
       No tick runs before the controller releases the worker. A byte written
       before the worker's read stays in the pipe, so the release is never
       lost. The worker may have ended already, and a write to a pipe with no
       reader raises SIGPIPE, which ends the controller by default. With
       SIGPIPE ignored, the write returns -1 with EPIPE, and you report
       "ps1: cannot continue worker '<name>'".
       See "Stopping and Continuing" and "The Signal Contract" in the manual. */

    /* TODO: Admit every worker whose arrival tick the clock has reached.
       Record its arrival time.
       Write its trace header.
       See "Its Loop" in the manual. */

    /* TODO: When nothing is running, pick a worker by the policy.
       Check that its progress pipe is empty, then release it with one byte.
       Record the dispatch time before the release. After the byte, the worker
       can run its whole slice before your next line.
       cases/normal/fifo_single.work
       See "The Policies" in the manual. */

    /* TODO: Read one byte from the running worker's progress pipe.
       Treat the byte as one finished tick on the work clock.
       See "Its Loop" in the manual. */

    /* TODO: Admit an arrival at the new clock before you preempt the runner.
       The arriving worker then stands ahead of the worker that you preempt.
       See "Its Loop" in the manual. */

    /* TODO: Complete a worker when its done count reaches its burst.
       Reap the worker.
       Write its complete event.
       cases/normal/fifo_one_tick.work
       See "When a Decision Is Due" in the manual. */

    /* TODO: Under fifo, never preempt the running worker.
       cases/normal/fifo_two.work
       See "First In, First Out" in the manual. */

    /* TODO: Under rr, preempt at the quantum-th byte.
       cases/normal/rr_two.work
       See "Round Robin" in the manual. */

    /* TODO: Under stcf, preempt only when an arrival has strictly less work left.
       A tie keeps the running worker.
       cases/arrival/stcf_preempts.work
       See "Shortest Time to Completion First" in the manual. */

    /* TODO: At a preemption, write the preempt event at the decision tick.
       Send SIGTSTP.
       Read the progress pipe until the worker writes PS1_STOP_BYTE. Each tick
       byte you read there is overrun.
       cases/arrival/rr_with_arrival.work
       See "Stopping and Continuing" in the manual. */

    /* TODO: Admit every arrival the overrun reached.
       Do this before you requeue the preempted worker.
       cases/arrival/rr_arrival_joins_tail.work
       See "Round Robin" in the manual. */

    /* TODO: Handle completion when the worker's total done count reaches its burst.
       Wait for the worker's exit, then record the complete event.
       A worker that leaves at the end of its burst writes no stop byte.
       Write the stopped event only for a worker still stopped with work left.
       Treat a worker that leaves short of its burst as a fault.
       See "Stopping and Continuing" in the manual. */

    /* TODO: Put a still-runnable preempted worker at the back of the queue.
       Do this after the overrun read and the completion or fault decision.
       Skip this step under stcf.
       The next dispatch of this worker follows the dispatch rule above.
       Record its new dispatch time before the release byte.
       See "Round Robin" in the manual. */

    /* TODO: Record a worker's response at its first dispatch.
       Record its turnaround when the worker finishes.
       cases/worked/fifo.work
       See "The Measurement Contract" in the manual. */

    /* TODO: On a worker fault, identify the worker.
       Stop dispatching.
       End the rest.
       Reap those workers.
       Return so the report prints and the exit is 70.
       cases/fault/crash_mid_burst.work
       See "Every Exit Path" in the manual. */

    /* TODO: On SIGINT, stop dispatching.
       A Ctrl-C in a terminal reaches the workers too.
       Check the handler's flag before you report a fault.
       End every worker.
       Reap those workers.
       Leave a partial report.
       Return so the exit is 130.
       cases/cleanup/sigint_mid_run.work
       See "Every Exit Path" in the manual. */

    /* TODO: End every child.
       Send SIGTERM.
       Wait PS1_TERM_GRACE_MS.
       Send SIGKILL.
       Reap whatever remains.
       A worker at its release barrier dies of SIGTERM. A running worker does
       too.
       See "Every Exit Path" in the manual. */

    /* TODO: On a failed fork, end the workers already forked.
       Reap those workers.
       See "Every Exit Path" in the manual. */

    (void)wl;
    (void)opts;
    (void)run;

    snprintf(diag->text, sizeof diag->text, "ps1: controller.c is not implemented");
    return PS1_ERR_FAULT;
}
