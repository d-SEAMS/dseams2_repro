// Copyright (c) d-SEAMS developers
// SPDX-License-Identifier: MIT
// Use each engine's seams-core.pc and the same target flags as
// absOrientation.cpp. Eigen returns aligned dynamic storage across this ABI.
#include <absOrientation.hpp>
#include <bop.hpp>
#include <neighbours.hpp>
#include <ozaki.hpp>
#include <seams_input.hpp>

#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <map>
#include <numeric>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
using Clock = std::chrono::steady_clock;
using Cloud = molSys::PointCloud<molSys::Point<double>, double>;
using namespace seams::product;

template <typename Work, typename Value>
void measure(const char *name, int batch, Work work, Value value) {
  work();
  std::array<double, 11> samples{};
  for (double &sample : samples) {
    const auto start = Clock::now();
    for (int j = 0; j < batch; ++j) work();
    const auto end = Clock::now();
    sample = std::chrono::duration<double, std::nano>(end - start).count() / batch;
  }
  std::sort(samples.begin(), samples.end());
  const auto result = value();
  if (!std::isfinite(result)) throw std::runtime_error(name);
  std::printf("%s\t%s\t%s\t%.9g\t%.17g\n", name, modeName(mode()),
              reductionName(reduction()), samples[5], result);
}

void matrices() {
  constexpr int n = 48;
  constexpr int k = 64;
  std::vector<double> a(n * k), b(k * n), c(n * n);
  for (int i = 0; i < n * k; ++i) {
    a[i] = std::sin(0.01 * i);
    b[i] = std::cos(0.07 * i);
  }
  double dot = 0;
  measure("dot14", 20000, [&] { dot = realDotValue(a.data(), b.data(), 14, mode()); },
          [&] { return dot; });
  measure("gemm_48x64x48", 4, [&] {
    if (!gemm(n, n, k, a.data(), k, b.data(), n, c.data(), n, mode(), nullptr).ok)
      throw std::runtime_error("GEMM failed");
  }, [&] { return std::accumulate(c.begin(), c.end(), 0.0); });

  for (int size : {12, 128}) {
    const Eigen::MatrixXd ref = Eigen::Map<const Eigen::MatrixXd>(a.data(), size, 3);
    const Eigen::MatrixXd target = Eigen::Map<const Eigen::MatrixXd>(b.data(), size, 3);
    Eigen::MatrixXd s;
    measure(size == 12 ? "horn_12" : "horn_128", 200,
            [&] { s = absor::calcMatrixS(ref, target, size, 3); },
            [&] { return s.sum(); });
  }
}

void labels(const char *name, const Cloud &cloud) {
  // The full label string makes a class swap visible even at fixed counts.
  std::printf("labels_%s\t%s\t%s\t0\t", name, modeName(mode()), reductionName(reduction()));
  for (const auto &atom : cloud.pts) std::printf("%d,", static_cast<int>(atom.iceType));
  std::printf("\n");
}

void bonds(const Cloud &cloud, const std::vector<std::vector<int>> &rows,
           const std::vector<int> &offsets, const std::vector<int> &columns) {
  const auto rule = chill::chillPlusRule();
  Cloud copy = cloud;
  const auto sum = [&] {
    double total = 0.0;
    for (const auto &atom : copy.pts)
      for (const auto &bond : atom.c_ij) total += bond.c_value;
    return total;
  };
  measure("chill_rows", 2, [&] {
    chill::getCorrelPlus(copy, rows, false);
    chill::getIceTypePlusNoPrint(copy, rows, false);
  }, sum);
  labels("rows", copy);
  copy = cloud;
  measure("chill_csr", 2, [&] { chill::classifyBondsCsr(copy, offsets, columns, rule); }, sum);
  // Use the same row classifier for the untimed check of CSR correlations.
  chill::getIceTypePlusNoPrint(copy, rows, false);
  labels("csr", copy);
  copy = cloud;
  measure("chill_fused", 2, [&] { chill::chillPlusFromCsr(copy, offsets, columns, true); }, sum);
  labels("fused", copy);
  copy = cloud;
  std::vector<double> correlations;
  measure("q6_correlations", 1, [&] {
    correlations = chill::getq6(copy, rows, false);
  }, [&] {
    if (correlations.size() != cloud.pts.size()) throw std::runtime_error("Q6 size");
    return std::accumulate(correlations.begin(), correlations.end(), 0.0);
  });
  chill::SteinhardtQl q4, q6;
  measure("q4_q6", 1, [&] {
    q4 = chill::steinhardtQl(cloud, rows, 4);
    q6 = chill::steinhardtQl(cloud, rows, 6);
  }, [&] {
    if (q4.ql.size() != cloud.pts.size() || q6.ql.size() != cloud.pts.size())
      throw std::runtime_error("incomplete order parameters");
    return std::accumulate(q4.ql.begin(), q4.ql.end(), 0.0)
         + std::accumulate(q6.ql.begin(), q6.ql.end(), 0.0);
  });
}
} // namespace

int main(int argc, char **argv) {
  if (argc != 2) return 2;
  using namespace seams::product;
  Cloud cloud;
  cloud = sinp::readLammpsTrjO(argv[1], 1, cloud, 1);
  if (cloud.nop <= 0) throw std::runtime_error("no type-1 particles");
  const auto rows = nneigh::kNearestNeighbourList(cloud, 4, 5.0, 1, true);
  std::map<int, int> by_id;
  for (int i = 0; i < cloud.nop; ++i) by_id.emplace(cloud.pts[i].atomID, i);
  std::vector<int> offsets{0}, columns;
  for (const auto &row : rows) {
    if (row.empty()) throw std::runtime_error("neighbour row has no centre");
    for (std::size_t j = 1; j < row.size(); ++j) columns.push_back(by_id.at(row[j]));
    offsets.push_back(static_cast<int>(columns.size()));
  }
  if (offsets.size() != cloud.pts.size() + 1 || columns.empty())
    throw std::runtime_error("invalid neighbour list");
  std::setvbuf(stdout, nullptr, _IOLBF, 0);
  std::printf("kernel\tproduct\treduction\tmedian_ns\tvalue\n");
  for (const auto product : {Mode::Fp64, Mode::Dot2}) {
    setMode(product);
    setReduction(Reduction::Left);
    matrices();
    bonds(cloud, rows, offsets, columns);
  }
  std::vector<double> samples(65536);
  for (int i = 0; i < static_cast<int>(samples.size()); ++i)
    samples[i] = std::sin(i * 0.03);
  setMode(Mode::Fp64);
  for (const auto r : {Reduction::Left, Reduction::Neumaier, Reduction::Repro}) {
    setReduction(r);
    double result = 0;
    measure("mean_finite", 10, [&] {
      result = meanOfFinite(samples.data(), static_cast<int>(samples.size()), r);
    }, [&] { return result; });
  }
}
