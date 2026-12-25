/* Samples the calling thread with SIGPROF.
   The buffer is allocated before the timer starts. The handler stores
   the interrupted instruction. The destructor writes it on exit. */

#define _GNU_SOURCE

#include <sched.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/time.h>
#include <sys/ucontext.h>
#include <unistd.h>

enum { kDepth = 32, kCapacity = 100000, kIntervalUs = 1000 };

struct Sample {
  int depth;
  void *ip[kDepth];
};

static struct Sample *samples;
static volatile sig_atomic_t filled;
static volatile sig_atomic_t dropped;

static void on_prof(int signo, siginfo_t *info, void *context) {
  ucontext_t *here;
  struct Sample *sample;
  (void)signo;
  (void)info;
  if (samples == NULL || filled >= kCapacity || context == NULL) {
    dropped++;
    return;
  }
  here = (ucontext_t *)context;
  sample = &samples[filled];
  /* The interrupted instruction only. A frame-pointer walk from the
     signal context faults when a saved register is not a frame. */
  sample->ip[0] = (void *)here->uc_mcontext.gregs[REG_RIP];
  sample->depth = 1;
  filled++;
}

static void write_maps(FILE *out) {
  FILE *maps = fopen("/proc/self/maps", "r");
  char line[512];
  if (maps == NULL) return;
  fputs("maps\n", out);
  while (fgets(line, sizeof line, maps) != NULL) fputs(line, out);
  fputs("endmaps\n", out);
  fclose(maps);
}

static void dump_samples(void) {
  const char *path = getenv("PROF_SAMPLE_OUT");
  FILE *out;
  int index;
  int slot;
  if (path == NULL || path[0] == '\0' || samples == NULL) return;
  out = fopen(path, "w");
  if (out == NULL) return;
  write_maps(out);
  fprintf(out, "count %d\n", (int)filled);
  fprintf(out, "dropped %d\n", (int)dropped);
  for (index = 0; index < (int)filled; ++index) {
    const struct Sample *sample = &samples[index];
    for (slot = 0; slot < sample->depth; ++slot) {
      if (slot > 0) fputc(' ', out);
      fprintf(out, "%p", sample->ip[slot]);
    }
    fputc('\n', out);
  }
  fclose(out);
}

__attribute__((constructor)) static void start_sampler(void) {
  struct sigaction action;
  struct itimerval timer;
  if (getenv("PROF_SAMPLE_OUT") == NULL) return;
  /* Pin here. A taskset wrapper would reset this handler on exec and
     leave the timer armed, so the next signal would stop the process. */
  {
    cpu_set_t cores;
    CPU_ZERO(&cores);
    CPU_SET(0, &cores);
    sched_setaffinity(0, sizeof cores, &cores);
  }
  samples = (struct Sample *)calloc((size_t)kCapacity, sizeof(struct Sample));
  if (samples == NULL) return;
  memset(&action, 0, sizeof action);
  action.sa_sigaction = on_prof;
  action.sa_flags = SA_SIGINFO;
  sigemptyset(&action.sa_mask);
  sigaddset(&action.sa_mask, SIGPROF);
  sigaction(SIGPROF, &action, NULL);
  timer.it_interval.tv_sec = 0;
  timer.it_interval.tv_usec = kIntervalUs;
  timer.it_value = timer.it_interval;
  setitimer(ITIMER_PROF, &timer, NULL);
  atexit(dump_samples);
}
