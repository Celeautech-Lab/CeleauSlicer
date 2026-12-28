// CeleauSlicer engine - geometry helpers on top of Clipper2.
// Copyright (c) 2026 Antoine Navarro EI - PolyForm Noncommercial 1.0.0
#pragma once
#include <algorithm>
#include <array>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <exception>
#include <functional>
#include <mutex>
#include <string>
#include <thread>
#include <unordered_map>
#include <utility>
#include <vector>

#include "clipper2/clipper.h"

namespace csl {
using namespace Clipper2Lib;
using Pt = Point64;

constexpr double SC = 100000.0;  // integer units per millimetre (10 nm)
constexpr double PI_ = 3.14159265358979323846;
inline int64_t su(double mm) { return (int64_t)std::llround(mm * SC); }
inline double mm(double u) { return u / SC; }

struct V2 { double x = 0, y = 0; };
inline double dist(const Pt& a, const Pt& b) { return std::hypot(double(a.x - b.x), double(a.y - b.y)); }

inline Paths64 offs(const Paths64& p, double d_mm, JoinType jt = JoinType::Miter) {
    if (p.empty()) return {};
    if (std::abs(d_mm) < 1e-6) return p;
    return InflatePaths(p, d_mm * SC, jt, EndType::Polygon, 2.0, 0.01 * SC);
}
// Removes the zones narrower than 2r.
inline Paths64 opening(const Paths64& p, double r) { return offs(offs(p, -r), r); }
inline Paths64 uni(const Paths64& a) { return Union(a, FillRule::NonZero); }
inline Paths64 uni(const Paths64& a, const Paths64& b) {
    if (a.empty()) return b.empty() ? b : uni(b);
    if (b.empty()) return a;
    return Union(a, b, FillRule::NonZero);
}
inline Paths64 diff(const Paths64& a, const Paths64& b) {
    if (a.empty() || b.empty()) return a;
    return Difference(a, b, FillRule::NonZero);
}
inline Paths64 inter(const Paths64& a, const Paths64& b) {
    if (a.empty() || b.empty()) return {};
    return Intersect(a, b, FillRule::NonZero);
}
inline double area_mm2(const Paths64& p) { return Area(p) / (SC * SC); }

inline void append(Paths64& a, const Paths64& b) { a.insert(a.end(), b.begin(), b.end()); }

// Splits a clean polygon set into islands (one outer contour + its holes).
inline void collect_islands(const PolyPath64& node, std::vector<Paths64>& out) {
    for (const auto& child : node) {      // outer contours
        Paths64 isl{child->Polygon()};
        for (const auto& hole : *child) {
            isl.push_back(hole->Polygon());
            collect_islands(*hole, out);  // islands inside the hole
        }
        out.push_back(std::move(isl));
    }
}
inline std::vector<Paths64> islands(const Paths64& p) {
    std::vector<Paths64> out;
    if (p.empty()) return out;
    Clipper64 c;
    c.AddSubject(p);
    PolyTree64 tree;
    c.Execute(ClipType::Union, FillRule::NonZero, tree);
    collect_islands(tree, out);
    return out;
}
inline Paths64 drop_small(const Paths64& p, double min_mm2) {
    Paths64 r;
    for (auto& i : islands(p)) if (area_mm2(i) >= min_mm2) append(r, i);
    return r;
}

// Point-in-polygon and line-crossing queries, edges bucketed by row.
class RegionIndex {
    struct Edge { Pt a, b; };
    std::vector<Edge> edges_;
    std::vector<std::vector<int>> rows_;
    int64_t y0_ = 0, step_ = 1;
public:
    Paths64 around;                      // contours a travel may follow to stay inside
    RegionIndex() = default;
    explicit RegionIndex(const Paths64& p) { build(p); }
    bool empty() const { return edges_.empty(); }
    void build(const Paths64& p) {
        edges_.clear(); rows_.clear();
        int64_t lo = INT64_MAX, hi = INT64_MIN;
        for (auto& path : p)
            for (size_t i = 0, n = path.size(); i < n; ++i) {
                edges_.push_back({path[i], path[(i + 1) % n]});
                lo = std::min(lo, path[i].y); hi = std::max(hi, path[i].y);
            }
        if (edges_.empty()) return;
        y0_ = lo;
        int n = std::clamp<int>((int)std::sqrt((double)edges_.size()) * 4, 8, 4096);
        step_ = std::max<int64_t>(1, (hi - lo) / n + 1);
        rows_.resize((hi - lo) / step_ + 1);
        for (int i = 0; i < (int)edges_.size(); ++i) {
            auto [a, b] = std::minmax(edges_[i].a.y, edges_[i].b.y);
            for (int64_t r = (a - y0_) / step_; r <= (b - y0_) / step_; ++r) rows_[r].push_back(i);
        }
    }
    bool inside(const Pt& q) const {
        if (edges_.empty() || q.y < y0_) return false;
        int64_t r = (q.y - y0_) / step_;
        if (r >= (int64_t)rows_.size()) return false;
        bool in = false;
        for (int i : rows_[r]) {
            const Pt &a = edges_[i].a, &b = edges_[i].b;
            if ((a.y > q.y) != (b.y > q.y)) {
                double x = a.x + double(q.y - a.y) * double(b.x - a.x) / double(b.y - a.y);
                if (q.x < x) in = !in;
            }
        }
        return in;
    }
    // First edge met from p to q: relative distance t, and direction (dx, dy) of the edge.
    bool first_hit(const Pt& p, const Pt& q, double& t, double& dx, double& dy) const {
        if (edges_.empty()) return false;
        auto [lo, hi] = std::minmax(p.y, q.y);
        if (hi < y0_) return false;
        int64_t r0 = std::max<int64_t>(0, (lo - y0_) / step_), r1 = std::min<int64_t>((int64_t)rows_.size() - 1, (hi - y0_) / step_);
        double ux = double(q.x - p.x), uy = double(q.y - p.y); t = 2;
        for (int64_t r = r0; r <= r1; ++r)
            for (int i : rows_[r]) {
                const Pt &a = edges_[i].a, &b = edges_[i].b;
                double ex = double(b.x - a.x), ey = double(b.y - a.y), det = ux * ey - uy * ex;
                if (std::abs(det) < 1) continue;
                double wx = double(a.x - p.x), wy = double(a.y - p.y), s = (wx * ey - wy * ex) / det, v = (wx * uy - wy * ux) / det;
                if (s > 1e-9 && s <= 1 && v >= 0 && v <= 1 && s < t) { t = s; dx = ex; dy = ey; }
            }
        return t <= 1;
    }
    bool crosses(const Pt& p, const Pt& q) const {
        if (edges_.empty()) return false;
        auto [lo, hi] = std::minmax(p.y, q.y);
        int64_t r0 = std::max<int64_t>(0, (lo - y0_) / step_);
        int64_t r1 = std::min<int64_t>((int64_t)rows_.size() - 1, hi < y0_ ? -1 : (hi - y0_) / step_);
        auto side = [](const Pt& a, const Pt& b, const Pt& c) {
            double v = double(b.x - a.x) * double(c.y - a.y) - double(b.y - a.y) * double(c.x - a.x);
            return v > 0 ? 1 : v < 0 ? -1 : 0;
        };
        for (int64_t r = r0; r <= r1; ++r)
            for (int i : rows_[r]) {
                const Pt &a = edges_[i].a, &b = edges_[i].b;
                if (std::max(a.x, b.x) < std::min(p.x, q.x) || std::min(a.x, b.x) > std::max(p.x, q.x)) continue;
                if (side(p, q, a) * side(p, q, b) < 0 && side(a, b, p) * side(a, b, q) < 0) return true;
            }
        return false;
    }
};

inline Pt nearest_on(const Paths64& ps, const Pt& q, double* best_d = nullptr) {
    double bd = 1e300; Pt best = q;
    for (auto& p : ps)
        for (size_t i = 0, n = p.size(); i < n; ++i) {
            const Pt &a = p[i], &b = p[(i + 1) % n];
            double dx = double(b.x - a.x), dy = double(b.y - a.y), l2 = dx * dx + dy * dy;
            double t = l2 > 0 ? std::clamp((double(q.x - a.x) * dx + double(q.y - a.y) * dy) / l2, 0.0, 1.0) : 0;
            Pt c((int64_t)std::llround(a.x + t * dx), (int64_t)std::llround(a.y + t * dy));
            double d = dist(c, q);
            if (d < bd) { bd = d; best = c; }
        }
    if (best_d) *best_d = bd;
    return best;
}

struct Cancelled : std::exception { const char* what() const noexcept override { return "cancelled"; } };

inline void parallel_for(int n, const std::function<void(int)>& fn) {
    int workers = std::max(1u, std::thread::hardware_concurrency());
    workers = std::min(workers, std::max(1, n));
    std::atomic<int> next{0};
    std::exception_ptr err; std::mutex mu;
    auto run = [&] {
        for (int i; (i = next++) < n;) {
            try { fn(i); }
            catch (...) { std::lock_guard<std::mutex> l(mu); if (!err) err = std::current_exception(); next = n; }
        }
    };
    std::vector<std::thread> pool;
    for (int i = 1; i < workers; ++i) pool.emplace_back(run);
    run();
    for (auto& t : pool) t.join();
    if (err) std::rethrow_exception(err);
}
}  // namespace csl
