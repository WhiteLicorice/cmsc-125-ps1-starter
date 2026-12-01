/*
 * mlfq.c
 *
 * A deterministic multilevel feedback queue scheduler.
 *
 * The program prints one workload's schedule and its metrics. The model is
 * the one this folder's README states:
 *
 *   - The time unit is 1 ms.
 *   - The scheduler has three queues, with Q1 at the top and Q3 at the bottom.
 *   - Each queue uses round-robin scheduling with slices of 2, 4, or 8 ms.
 *   - A job moves down when it uses its level's allotment across all runs at
 *     that level. A job in the bottom queue does not move down.
 *   - A new job enters at the tail of Q1.
 *   - A job that stops running returns to the tail of its queue. It starts
 *     a fresh slice when it runs again. A job that stopped at the end of the
 *     previous tick runs before a job that arrives on this tick.
 *   - The scheduler stops a running job before the end of its slice in four
 *     cases. Another job arrives in a strictly higher queue, the job reaches
 *     its allotment, the job yields, or a boost occurs. A same-queue arrival
 *     waits its turn.
 *   - A boost moves every unfinished job to Q1 at the end of each period.
 *   - Switching costs no time. The program prints each idle millisecond.
 *
 * The accounting option selects the demotion rule. "allotment" is the settled
 * rule. "slice" is the earlier rule, which demotes a job only when it uses a
 * whole slice in one run.
 *
 * Build:
 *   cc -std=c11 -Wall -Wextra -Werror mlfq.c -o mlfq
 *
 * Usage:
 *   ./mlfq --case learning
 *
 * The five cases are learning, gaming-old, gaming-new, boost-off, and
 * boost-on. Each one prints the schedule and the metrics for its workload.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MAX_JOBS   32
#define MAX_LEVELS 4

enum { NOT_ARRIVED, WAITING, FINISHED };

enum { ACCT_ALLOTMENT, ACCT_SLICE };

struct job {
    char id[8];
    int  arrival;
    int  cpu;
    int  yield_after;
    int  remaining;
    int  state;
    int  level;
    int  level_time;
    int  run_slice;
    int  run_since_yield;
    int  first_run;
    int  finish;
};

struct model {
    char name[64];
    int  levels;
    int  slice[MAX_LEVELS];
    int  allot[MAX_LEVELS];
    int  boost;
    int  accounting;
    int  njobs;
    struct job jobs[MAX_JOBS];
};

struct sim {
    struct model *m;
    int  queue[MAX_LEVELS][MAX_JOBS];
    int  count[MAX_LEVELS];
    int  current;
    int  ticks;
    int *tick_job;
    int *tick_level;
    int  cap;
};

static void push(struct sim *s, int level, int job)
{
    s->queue[level][s->count[level]++] = job;
}

static int pop(struct sim *s, int level)
{
    int job = s->queue[level][0];

    for (int i = 1; i < s->count[level]; i++)
        s->queue[level][i - 1] = s->queue[level][i];
    s->count[level]--;

    return job;
}

static int pick(struct sim *s)
{
    for (int level = 0; level < s->m->levels; level++)
        if (s->count[level] > 0)
            return pop(s, level);

    return -1;
}

/* Put the running job at the tail of its queue. It keeps its level time. */
static void stop(struct sim *s, int index)
{
    struct job *j = &s->m->jobs[index];

    j->run_slice = 0;
    j->run_since_yield = 0;
    j->state = WAITING;
    push(s, j->level, index);
    s->current = -1;
}

/* Move the running job one queue down, and reset its level time. */
static void demote(struct sim *s, int index)
{
    struct job *j = &s->m->jobs[index];

    if (j->level < s->m->levels - 1)
        j->level++;
    j->level_time = 0;
    stop(s, index);
}

/* Move every unfinished job to Q1. The running job joins the head of its
 * own queue first, and the queues merge in order from Q1 down. */
static void boost(struct sim *s)
{
    int merged[MAX_JOBS];
    int n = 0;

    if (s->current >= 0) {
        struct job *j = &s->m->jobs[s->current];

        for (int i = s->count[j->level]; i > 0; i--)
            s->queue[j->level][i] = s->queue[j->level][i - 1];
        s->queue[j->level][0] = s->current;
        s->count[j->level]++;
        j->state = WAITING;
        s->current = -1;
    }

    for (int level = 0; level < s->m->levels; level++)
        while (s->count[level] > 0)
            merged[n++] = pop(s, level);

    for (int i = 0; i < n; i++) {
        struct job *j = &s->m->jobs[merged[i]];

        j->level = 0;
        j->level_time = 0;
        j->run_slice = 0;
        j->run_since_yield = 0;
        push(s, 0, merged[i]);
    }
}

static void simulate(struct sim *s)
{
    struct model *m = s->m;
    int done = 0;
    int t = 0;

    s->current = -1;

    while (done < m->njobs) {
        if (t >= s->cap) {
            fprintf(stderr, "mlfq: the trace is longer than the buffer\n");
            exit(1);
        }

        for (int i = 0; i < m->njobs; i++) {
            struct job *j = &m->jobs[i];

            if (j->state == NOT_ARRIVED && j->arrival == t) {
                j->state = WAITING;
                j->level = 0;
                j->level_time = 0;
                j->run_slice = 0;
                j->run_since_yield = 0;
                push(s, 0, i);
            }
        }

        if (m->boost > 0 && t > 0 && t % m->boost == 0)
            boost(s);

        if (s->current >= 0) {
            int level = m->jobs[s->current].level;

            for (int lower = 0; lower < level; lower++) {
                if (s->count[lower] > 0) {
                    stop(s, s->current);
                    break;
                }
            }
        }

        if (s->current < 0)
            s->current = pick(s);

        if (s->current < 0) {
            s->tick_job[t] = -1;
            s->tick_level[t] = -1;
            t++;
            continue;
        }

        int index = s->current;
        struct job *j = &m->jobs[index];

        if (j->first_run < 0)
            j->first_run = t;
        j->remaining--;
        j->level_time++;
        j->run_slice++;
        j->run_since_yield++;
        s->tick_job[t] = index;
        s->tick_level[t] = j->level;

        if (j->remaining == 0) {
            j->state = FINISHED;
            j->finish = t + 1;
            s->current = -1;
            done++;
        } else if (j->run_slice == m->slice[j->level]) {
            if (m->accounting == ACCT_SLICE)
                demote(s, index);
            else if (m->allot[j->level] > 0 && j->level_time >= m->allot[j->level])
                demote(s, index);
            else
                stop(s, index);
        } else if (m->accounting == ACCT_ALLOTMENT
                   && m->allot[j->level] > 0 && j->level_time >= m->allot[j->level]) {
            demote(s, index);
        } else if (j->yield_after > 0 && j->run_since_yield == j->yield_after) {
            stop(s, index);
        }

        t++;
    }

    s->ticks = t;
}

static void print_list(char *out, size_t size, const int *values, int count)
{
    size_t used = 0;

    out[0] = '\0';
    for (int i = 0; i < count; i++) {
        int written = snprintf(out + used, size - used, "%s%d",
                               i == 0 ? "" : "/", values[i]);

        if (written < 0 || (size_t)written >= size - used)
            return;
        used += (size_t)written;
    }
}

static void report(struct sim *s)
{
    struct model *m = s->m;
    char slices[64];
    char allots[64];
    char average[2][16];

    print_list(slices, sizeof slices, m->slice, m->levels);
    print_list(allots, sizeof allots, m->allot, m->levels - 1);

    printf("case: %s\n", m->name);
    printf("model: queues %d, slice %s ms, allotment %s ms, boost ",
           m->levels, slices, allots);
    if (m->boost > 0)
        printf("every %d ms", m->boost);
    else
        printf("off");
    printf(", accounting %s, no switch cost\n",
           m->accounting == ACCT_SLICE ? "slice" : "allotment");

    printf("jobs:");
    for (int i = 0; i < m->njobs; i++) {
        struct job *j = &m->jobs[i];

        printf(" %s(arr %d cpu %d", j->id, j->arrival, j->cpu);
        if (j->yield_after > 0)
            printf(" yield %d", j->yield_after);
        printf(")");
    }
    printf("\n\n");

    printf("schedule\n");
    for (int i = 0; i < s->ticks;) {
        int job = s->tick_job[i];
        int level = s->tick_level[i];
        int last = i;
        char span[32];

        while (last + 1 < s->ticks
               && s->tick_job[last + 1] == job
               && s->tick_level[last + 1] == level)
            last++;

        snprintf(span, sizeof span, "%d-%d", i, last + 1);
        if (job < 0)
            printf("  %-8s idle\n", span);
        else
            printf("  %-8s %-4s Q%d\n", span, m->jobs[job].id, level + 1);

        i = last + 1;
    }

    printf("\nmetrics\n");
    printf("%-6s %4s %7s %11s %9s\n", "job", "arr", "finish",
           "turnaround", "response");

    double sum_turnaround = 0.0;
    double sum_response = 0.0;

    for (int i = 0; i < m->njobs; i++) {
        struct job *j = &m->jobs[i];
        int turnaround = j->finish - j->arrival;
        int response = j->first_run - j->arrival;

        sum_turnaround += turnaround;
        sum_response += response;
        printf("%-6s %4d %7d %11d %9d\n", j->id, j->arrival, j->finish,
               turnaround, response);
    }

    snprintf(average[0], sizeof average[0], "%.2f", sum_turnaround / m->njobs);
    snprintf(average[1], sizeof average[1], "%.2f", sum_response / m->njobs);
    printf("%-6s %4s %7s %11s %9s\n", "average", "", "", average[0], average[1]);
}

static const struct model cases[] = {
    {
        .name = "learning",
        .levels = 3, .slice = { 2, 4, 8 }, .allot = { 4, 8 },
        .boost = 0, .accounting = ACCT_ALLOTMENT,
        .njobs = 3,
        .jobs = {
            { .id = "A", .arrival = 0, .cpu = 20 },
            { .id = "B", .arrival = 5, .cpu = 3 },
            { .id = "C", .arrival = 6, .cpu = 3 },
        },
    },
    {
        .name = "gaming-old",
        .levels = 3, .slice = { 2, 4, 8 }, .allot = { 4, 8 },
        .boost = 0, .accounting = ACCT_SLICE,
        .njobs = 2,
        .jobs = {
            { .id = "G", .arrival = 0, .cpu = 20, .yield_after = 1 },
            { .id = "H", .arrival = 0, .cpu = 4 },
        },
    },
    {
        .name = "gaming-new",
        .levels = 3, .slice = { 2, 4, 8 }, .allot = { 4, 8 },
        .boost = 0, .accounting = ACCT_ALLOTMENT,
        .njobs = 2,
        .jobs = {
            { .id = "G", .arrival = 0, .cpu = 20, .yield_after = 1 },
            { .id = "H", .arrival = 0, .cpu = 4 },
        },
    },
    {
        .name = "boost-off",
        .levels = 3, .slice = { 2, 4, 8 }, .allot = { 4, 8 },
        .boost = 0, .accounting = ACCT_ALLOTMENT,
        .njobs = 4,
        .jobs = {
            { .id = "L", .arrival = 0, .cpu = 8 },
            { .id = "s1", .arrival = 4, .cpu = 4 },
            { .id = "s2", .arrival = 8, .cpu = 4 },
            { .id = "s3", .arrival = 12, .cpu = 4 },
        },
    },
    {
        .name = "boost-on",
        .levels = 3, .slice = { 2, 4, 8 }, .allot = { 4, 8 },
        .boost = 8, .accounting = ACCT_ALLOTMENT,
        .njobs = 4,
        .jobs = {
            { .id = "L", .arrival = 0, .cpu = 8 },
            { .id = "s1", .arrival = 4, .cpu = 4 },
            { .id = "s2", .arrival = 8, .cpu = 4 },
            { .id = "s3", .arrival = 12, .cpu = 4 },
        },
    },
};

static void usage(void)
{
    fprintf(stderr,
            "usage: mlfq --case NAME\n"
            "\n"
            "cases: learning gaming-old gaming-new boost-off boost-on\n");
}

/* Run one model. Print its schedule and its metrics. */
static int run_model(struct model *m)
{
    struct sim s;

    memset(&s, 0, sizeof s);
    s.m = m;
    s.cap = 16;
    for (int i = 0; i < m->njobs; i++) {
        s.cap += m->jobs[i].cpu + m->jobs[i].arrival;
        m->jobs[i].state = NOT_ARRIVED;
        m->jobs[i].level = -1;
        m->jobs[i].remaining = m->jobs[i].cpu;
        m->jobs[i].first_run = -1;
        m->jobs[i].finish = -1;
    }
    s.tick_job = calloc((size_t)s.cap, sizeof *s.tick_job);
    s.tick_level = calloc((size_t)s.cap, sizeof *s.tick_level);
    if (s.tick_job == NULL || s.tick_level == NULL) {
        free(s.tick_job);
        free(s.tick_level);
        fprintf(stderr, "mlfq: out of memory\n");
        return -1;
    }

    simulate(&s);
    report(&s);

    free(s.tick_job);
    free(s.tick_level);

    return 0;
}

int main(int argc, char **argv)
{
    if (argc != 3 || strcmp(argv[1], "--case") != 0) {
        usage();
        return 1;
    }

    for (size_t i = 0; i < sizeof cases / sizeof cases[0]; i++) {
        if (strcmp(cases[i].name, argv[2]) == 0) {
            struct model model = cases[i];
            return run_model(&model) == 0 ? 0 : 1;
        }
    }

    fprintf(stderr, "mlfq: no case named %s\n", argv[2]);
    return 1;
}
