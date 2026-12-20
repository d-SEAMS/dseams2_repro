// Copyright (c) d-SEAMS developers
// SPDX-License-Identifier: MIT
// The binary stream contains local and neighbour-averaged Q_l in that order.
// Time only the call, keeping the same four-neighbour rows for each product.
#include <absOrientation.hpp>
#include <bop.hpp>
#include <neighbours.hpp>
#include <ozaki.hpp>
#include <seams_input.hpp>

#include <algorithm>
#include <array>
#include <chrono>
#include <cstdio>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
using Clock = std::chrono::steady_clock;
using Cloud = molSys::PointCloud<molSys::Point<double>, double>;
using namespace seams::product;
Cloud loadLikeCli(const std::string &path, int frame) {
  Cloud cloud;
  cloud = sinp::readLammpsTrjO(path, frame, cloud, 2);
  if (cloud.nop > 0) {
    return cloud;
  }
  Cloud again;
  return sinp::readLammpsTrjO(path, frame, again, 1);
}

void bench(const char *path) {
  auto cloud = loadLikeCli(path, 1);
  if (!cloud.nop)
    throw std::invalid_argument(path);
  const auto rows =
      nneigh::kNearestNeighbourList(cloud, 4, 5.0, cloud.pts[0].type, true);
  for (auto choice :
       {Mode::OzakiI, Mode::Fp64, Mode::Dot2, Mode::Repro, Mode::OzakiII}) {
    setMode(choice);
    setReduction(Reduction::Left);
    for (int l : {3, 12}) {
      auto ref = chill::steinhardtQl(cloud, rows, l);
      std::array<double, 11> samples{};
      for (auto &ms : samples) {
        auto t0 = Clock::now();
        auto r = chill::steinhardtQl(cloud, rows, l);
        ms = std::chrono::duration<double, std::milli>(Clock::now() - t0)
                 .count();
        if (r.ql != ref.ql || r.qlBar != ref.qlBar)
          throw std::runtime_error("alternate result");
      }
      std::sort(samples.begin(), samples.end());
      for (const auto *v : {&ref.ql, &ref.qlBar}) {
        if (v->size() != static_cast<std::size_t>(cloud.nop))
          throw std::runtime_error("count");
        if (std::fwrite(v->data(), sizeof(double), v->size(), stdout) !=
            v->size())
          throw std::runtime_error("output");
      }
      std::fprintf(stderr, "ORDER %s %d %s %d %.9g\n", path, cloud.nop,
                   modeName(choice), l, samples[5]);
    }
  }
}
} // namespace
int main(int argc, char **argv) {
  if (argc < 2)
    return 2;
  for (int i = 1; i < argc; ++i)
    bench(argv[i]);
}
