// Which thread of the process waits for a processor, and who holds that
// processor. Times the kernels of bench_ozaki on the first frame of every
// trajectory and reads the scheduler's account of each thread around each
// call: /proc/self/task/TID/schedstat holds the time on a processor and the
// time spent ready without one.
//
// waits [reset] [detail]
//   reset   after the first call, put the calling thread back on the cpus of
//           its own OpenMP place
//   detail  name the threads that waited in every slow call

#include <bop.hpp>
#include <neighbours.hpp>
#include <ozaki.hpp>
#include <rdf.hpp>
#include <seams_input.hpp>

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <functional>
#include <map>
#include <set>
#include <string>
#include <vector>

#include <dirent.h>
#include <dlfcn.h>
#include <fcntl.h>
#include <omp.h>
#include <pthread.h>
#include <sched.h>
#include <sys/syscall.h>
#include <unistd.h>

namespace {

// Threads this process starts, and those a caller bound to one cpu starts: a
// new thread inherits the mask of its maker.
std::atomic<int> made{0};
std::atomic<int> madeBound{0};

} // namespace

extern "C" int pthread_create(pthread_t *thread, const pthread_attr_t *attr, void *(*start)(void *),
                              void *arg) {
  using Make = int (*)(pthread_t *, const pthread_attr_t *, void *(*)(void *), void *);
  static const auto real = reinterpret_cast<Make>(dlsym(RTLD_NEXT, "pthread_create"));
  cpu_set_t set;
  CPU_ZERO(&set);
  sched_getaffinity(0, sizeof(set), &set);
  ++made;
  madeBound += CPU_COUNT(&set) == 1 ? 1 : 0;
  return real(thread, attr, start, arg);
}

namespace {

using Clock = std::chrono::steady_clock;
using Cloud = molSys::PointCloud<molSys::Point<double>, double>;

std::map<int, std::string> roles;

int threadId() { return static_cast<int>(syscall(SYS_gettid)); }

bool slurp(const char *path, char *buf, std::size_t cap) {
  const int fd = open(path, O_RDONLY);
  if (fd < 0) {
    return false;
  }
  const ssize_t got = read(fd, buf, cap - 1);
  close(fd);
  buf[got > 0 ? got : 0] = '\0';
  return got > 0;
}

struct Account {
  long long ran = 0;
  long long waited = 0;
  long long slices = 0;
  int cpu = -1;
};

std::map<int, Account> accounts(bool cpus) {
  std::map<int, Account> all;
  DIR *dir = opendir("/proc/self/task");
  char path[96];
  char buf[1024];
  while (const dirent *ent = readdir(dir)) {
    const int tid = std::atoi(ent->d_name);
    if (tid <= 0) {
      continue;
    }
    Account one;
    std::snprintf(path, sizeof(path), "/proc/self/task/%d/schedstat", tid);
    if (!slurp(path, buf, sizeof(buf))) {
      continue;
    }
    std::sscanf(buf, "%lld %lld %lld", &one.ran, &one.waited, &one.slices);
    if (cpus) {
      std::snprintf(path, sizeof(path), "/proc/self/task/%d/stat", tid);
      if (slurp(path, buf, sizeof(buf))) {
        const char *at = std::strrchr(buf, ')');
        for (int field = 2; at != nullptr && field < 39; ++field) {
          at = std::strchr(at + 1, ' ');
        }
        one.cpu = at != nullptr ? std::atoi(at + 1) : -1;
      }
    }
    all[tid] = one;
  }
  closedir(dir);
  return all;
}

std::string roleOf(int tid) {
  const auto at = roles.find(tid);
  return at != roles.end() ? at->second : "pool";
}

std::string kindOf(int tid) {
  const std::string role = roleOf(tid);
  return role == "caller" || role == "pool" ? role : "team";
}

std::string maskOf(int tid) {
  cpu_set_t set;
  CPU_ZERO(&set);
  if (sched_getaffinity(tid, sizeof(set), &set) != 0) {
    return "?";
  }
  std::string text;
  for (int cpu = 0; cpu < CPU_SETSIZE; ++cpu) {
    if (CPU_ISSET(cpu, &set)) {
      text += (text.empty() ? "" : ",") + std::to_string(cpu);
    }
  }
  return text;
}

// Seconds the cpus of the process were busy, for whoever ran there.
double busy(const cpu_set_t &cpus) {
  std::FILE *file = std::fopen("/proc/stat", "r");
  char line[512];
  long long sum = 0;
  while (file != nullptr && std::fgets(line, sizeof(line), file) != nullptr) {
    int cpu = -1;
    long long f[8] = {};
    if (std::sscanf(line, "cpu%d %lld %lld %lld %lld %lld %lld %lld %lld", &cpu, &f[0], &f[1],
                    &f[2], &f[3], &f[4], &f[5], &f[6], &f[7]) == 9 &&
        CPU_ISSET(static_cast<std::size_t>(cpu), &cpus)) {
      sum += f[0] + f[1] + f[2] + f[5] + f[6] + f[7];
    }
  }
  if (file != nullptr) {
    std::fclose(file);
  }
  return static_cast<double>(sum) / static_cast<double>(sysconf(_SC_CLK_TCK));
}

double own() {
  timespec ts{};
  clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &ts);
  return static_cast<double>(ts.tv_sec) + static_cast<double>(ts.tv_nsec) * 1.0e-9;
}

Cloud load(const std::string &path) {
  Cloud cloud;
  cloud = sinp::readLammpsTrjO(path, 1, cloud, 2);
  if (cloud.nop > 0) {
    return cloud;
  }
  Cloud again;
  return sinp::readLammpsTrjO(path, 1, again, 1);
}

struct Sum {
  double medians = 0.0;
  double minima = 0.0;
  int calls = 0;
  int slow = 0;
  int made = 0;
  int madeBound = 0;
  std::map<std::string, double> ran;
  std::map<std::string, double> waited;
  // Kind of the waiting thread, and the kinds last seen on its cpu.
  std::map<std::string, int> pairs;
};

bool detail = false;
bool reset = false;

void placeCaller() {
  const int place = omp_get_place_num();
  if (place < 0) {
    return;
  }
  std::vector<int> ids(static_cast<std::size_t>(omp_get_place_num_procs(place)));
  omp_get_place_proc_ids(place, ids.data());
  cpu_set_t set;
  CPU_ZERO(&set);
  for (const int cpu : ids) {
    CPU_SET(static_cast<std::size_t>(cpu), &set);
  }
  sched_setaffinity(0, sizeof(set), &set);
}

void measure(const char *kernel, const std::string &file, Sum &sum,
             const std::function<void()> &call) {
  call();
  if (reset) {
    placeCaller();
  }
  std::vector<double> took;
  std::vector<std::map<int, Account>> before(11), after(11);
  const int madeBefore = made, boundBefore = madeBound;
  for (int rep = 0; rep < 11; ++rep) {
    before[static_cast<std::size_t>(rep)] = accounts(false);
    const auto start = Clock::now();
    call();
    const auto end = Clock::now();
    after[static_cast<std::size_t>(rep)] = accounts(true);
    took.push_back(std::chrono::duration<double, std::milli>(end - start).count());
  }
  std::vector<double> order = took;
  std::sort(order.begin(), order.end());
  sum.medians += order[order.size() / 2];
  sum.minima += order.front();
  sum.made += made - madeBefore;
  sum.madeBound += madeBound - boundBefore;
  if (detail) {
    std::printf("  %s %s: median %.3f ms, least %.3f ms, threads started in 11 calls %d, by a bound "
                "caller %d\n",
                kernel, std::filesystem::path(file).filename().c_str(), order[order.size() / 2],
                order.front(), made - madeBefore, madeBound - boundBefore);
  }
  for (std::size_t rep = 0; rep < took.size(); ++rep) {
    ++sum.calls;
    const bool slow = took[rep] > order.front() + 0.7;
    sum.slow += slow ? 1 : 0;
    std::string text;
    for (const auto &[tid, end] : after[rep]) {
      Account start;
      const auto at = before[rep].find(tid);
      if (at != before[rep].end()) {
        start = at->second;
      }
      const double ran = static_cast<double>(end.ran - start.ran) * 1.0e-6;
      const double waited = static_cast<double>(end.waited - start.waited) * 1.0e-6;
      sum.ran[kindOf(tid)] += ran;
      sum.waited[kindOf(tid)] += waited;
      if (slow && waited > 0.5) {
        std::set<std::string> there;
        for (const auto &[other, theirs] : after[rep]) {
          const auto was = before[rep].find(other);
          const double their = static_cast<double>(
                                   theirs.ran - (was != before[rep].end() ? was->second.ran : 0)) *
                               1.0e-6;
          if (other != tid && theirs.cpu == end.cpu && their > 0.3) {
            there.insert(kindOf(other));
          }
        }
        std::string names;
        for (const auto &name : there) {
          names += (names.empty() ? "" : "+") + name;
        }
        ++sum.pairs[kindOf(tid) + " behind " + (names.empty() ? "nobody of ours" : names)];
        char line[160];
        std::snprintf(line, sizeof(line), " [%s cpu %d ran %.2f waited %.2f behind %s]",
                      roleOf(tid).c_str(), end.cpu, ran, waited, names.c_str());
        text += line;
      }
    }
    if (detail && slow) {
      std::printf("  %s %s call %zu %.2f ms (least %.2f)%s\n", kernel,
                  std::filesystem::path(file).filename().c_str(), rep, took[rep], order.front(),
                  text.c_str());
    }
  }
}

} // namespace

int main(int argc, char **argv) {
  for (int i = 1; i < argc; ++i) {
    reset = reset || std::strcmp(argv[i], "reset") == 0;
    detail = detail || std::strcmp(argv[i], "detail") == 0;
  }
  cpu_set_t all;
  CPU_ZERO(&all);
#pragma omp parallel
  {
    cpu_set_t mine;
    CPU_ZERO(&mine);
    sched_getaffinity(0, sizeof(mine), &mine);
#pragma omp critical
    CPU_OR(&all, &all, &mine);
#pragma omp critical
    roles[threadId()] =
        omp_get_thread_num() == 0 ? "caller" : "team" + std::to_string(omp_get_thread_num());
  }
  std::vector<std::string> files;
  for (const auto &ent : std::filesystem::directory_iterator("input/traj")) {
    if (ent.path().extension() == ".lammpstrj") {
      files.push_back(ent.path().string());
    }
  }
  std::sort(files.begin(), files.end());

  const auto began = Clock::now();
  const double busyBefore = busy(all), ownBefore = own();
  std::vector<std::pair<std::string, Sum>> sums{
      {"knn4", {}}, {"chill_plus", {}}, {"q3_q12", {}}, {"q3_q12_pairwise", {}}, {"rdf", {}}};
  for (const auto &file : files) {
    Cloud base = load(file);
    if (base.nop == 0) {
      continue;
    }
    const int typ = base.pts[0].type;
    Cloud cloud = base;
    seams::product::setMode(seams::product::Mode::Fp64);
    seams::product::setReduction(seams::product::Reduction::Left);
    auto rows = nneigh::kNearestNeighbourList(cloud, 4, 5.0, typ, true);
    measure("knn4", file, sums[0].second,
            [&] { rows = nneigh::kNearestNeighbourList(base, 4, 5.0, typ, true); });
    measure("chill_plus", file, sums[1].second, [&] {
      cloud = base;
      chill::getCorrelPlus(cloud, rows, false);
      chill::getIceTypePlusNoPrint(cloud, rows, false);
    });
    measure("q3_q12", file, sums[2].second, [&] {
      (void)chill::steinhardtQl(base, rows, 3);
      (void)chill::steinhardtQl(base, rows, 12);
    });
    seams::product::setReduction(seams::product::Reduction::Pairwise);
    measure("q3_q12_pairwise", file, sums[3].second, [&] {
      (void)chill::steinhardtQl(base, rows, 3);
      (void)chill::steinhardtQl(base, rows, 12);
    });
    seams::product::setReduction(seams::product::Reduction::Left);
    measure("rdf", file, sums[4].second,
            [&] { (void)rdf::partialRdf(base, typ, typ, 8.0, 80); });
  }

  const double wall = std::chrono::duration<double>(Clock::now() - began).count();
  const double used = own() - ownBefore;
  std::printf("%.1f s, processors used by this process %.2f, by others on its %d cpus %.2f\n", wall,
              used / wall, CPU_COUNT(&all), (busy(all) - busyBefore - used) / wall);
  std::printf("%-16s %9s %9s %6s %5s | %-26s | %-26s | %-26s\n", "kernel", "medians", "minima",
              "calls", "slow", "caller ran/waited", "team ran/waited", "pool ran/waited");
  for (const auto &[kernel, sum] : sums) {
    auto pick = [](const std::map<std::string, double> &from, const char *key) {
      const auto at = from.find(key);
      return at != from.end() ? at->second : 0.0;
    };
    std::printf("%-16s threads started in the calls %d, by a bound caller %d\n", kernel.c_str(),
                sum.made, sum.madeBound);
    std::printf("%-16s %9.2f %9.2f %6d %5d | %11.1f / %-12.1f | %11.1f / %-12.1f | %11.1f / %-12.1f\n",
                kernel.c_str(), sum.medians, sum.minima, sum.calls, sum.slow,
                pick(sum.ran, "caller"), pick(sum.waited, "caller"), pick(sum.ran, "team"),
                pick(sum.waited, "team"), pick(sum.ran, "pool"), pick(sum.waited, "pool"));
    for (const auto &[pair, count] : sum.pairs) {
      std::printf("    %4d x %s\n", count, pair.c_str());
    }
  }
  std::printf("masks at the end:");
  for (const auto &[tid, account] : accounts(true)) {
    std::printf(" %s=%s", roleOf(tid).c_str(), maskOf(tid).c_str());
  }
  std::printf("\n");
  return 0;
}
