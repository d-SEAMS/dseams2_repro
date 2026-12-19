#include <ozaki.hpp>
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <vector>

static uint64_t sm64(uint64_t &s) {
  uint64_t z = (s += 0x9e3779b97f4a7c15ULL);
  z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
  z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
  return z ^ (z >> 31);
}

static uint64_t bits(double x) {
  uint64_t b = 0;
  std::memcpy(&b, &x, 8);
  return b;
}

static void bench(const char *tag, const char *cname, const std::vector<double> &xs,
                  int reps, int has_exact, double exact_val) {
  double ref = seams::product::reproSum(xs.data(), static_cast<int>(xs.size()));
  std::vector<double> times;
  times.reserve(static_cast<std::size_t>(reps));
  volatile double sink = 0.0;
  for (int r = 0; r < reps; ++r) {
    auto t0 = std::chrono::steady_clock::now();
    double v = seams::product::reproSum(xs.data(), static_cast<int>(xs.size()));
    auto t1 = std::chrono::steady_clock::now();
    sink += v;
    if (bits(v) != bits(ref)) {
      std::fprintf(stderr, "NON-DETERMINISTIC %s\n", cname);
      std::exit(3);
    }
    times.push_back(std::chrono::duration<double, std::milli>(t1 - t0).count());
  }
  std::sort(times.begin(), times.end());
  std::vector<double> rev(xs.rbegin(), xs.rend());
  double vrev = seams::product::reproSum(rev.data(), static_cast<int>(rev.size()));
  int rev_same = (bits(vrev) == bits(ref)) ? 1 : 0;
  double abs_err = has_exact ? std::fabs(ref - exact_val) : -1.0;
  std::printf("%s,%s,%zu,0x%016llx,%.17g,%.6e,%.6f,%d\n",
              tag, cname, xs.size(), (unsigned long long)bits(ref),
              ref, abs_err, times[times.size() / 2], rev_same);
  (void)sink;
}

int main(int argc, char **argv) {
  const char *tag = argc > 1 ? argv[1] : "run";
  for (size_t n : {size_t(65536), size_t(1000000)}) {
    int reps = (n <= 65536) ? 21 : 9;
    std::vector<double> u(n), ns(n), wide(n), adv(n), casc(n);
    uint64_t s = 0x123456789abcdef0ULL;
    for (size_t i = 0; i < n; ++i) {
      double r01 = double(sm64(s) >> 11) * (1.0 / double(1ULL << 53));
      u[i] = r01;
      ns[i] = (r01 - 0.5) * 100.0;
      int exp = int(sm64(s) % 1001) - 500;
      wide[i] = std::ldexp((r01 - 0.5) * 2.0, exp);
      adv[i] = (i % 4 == 0) ? 1e16 : (i % 4 == 1) ? -1e16 : (i % 4 == 2) ? 1.0 : 1e-8;
      switch (i % 8) {
        case 0: casc[i] =  1e30; break;
        case 1: casc[i] = -1e30; break;
        case 2: casc[i] =  1e16; break;
        case 3: casc[i] = -1e16; break;
        case 4: casc[i] =  1e4;  break;
        case 5: casc[i] = -1e4;  break;
        case 6: casc[i] =  1e-12; break;
        case 7: casc[i] =  0.0;  break;
      }
    }
    const double adv_exact = double(n / 4) * (1.0 + 1e-8);
    const double casc_exact = double(n / 8) * 1e-12;
    bench(tag, "uniform_0_1", u, reps, 0, 0.0);
    bench(tag, "narrow_signed", ns, reps, 0, 0.0);
    bench(tag, "wide_mixed_exp_500", wide, reps, 0, 0.0);
    bench(tag, "adversarial_cancel", adv, reps, 1, adv_exact);
    bench(tag, "hard_cancel_cascade", casc, reps, 1, casc_exact);
  }
  return 0;
}
