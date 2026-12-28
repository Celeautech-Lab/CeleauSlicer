// Overhangs printed in the air without support (extras/arc_overhangs): the area is filled by fronts that grow from
// one point of its supported edge. A front is always an arc that bulges outwards: when it cools, the thread pulls itself
// against the previous one, which a straight line would not do. Around a supported island, the fronts are rings.
#pragma once
#include "fill.h"

namespace csl {
// Where the fronts start: an island of the layer below, or the middle of the longest supported edge.
inline Paths64 front_seed(const Paths64& zone, const RegionIndex& below, double pitch) {
    double longest = 0; Pt at; Paths64 around;
    for (auto& path : zone) {
        Path64 p; std::vector<char> on; std::vector<double> s; double run = 0;
        for (size_t k = 0; k < path.size(); ++k) {
            const Pt &a = path[k], &b = path[(k + 1) % path.size()]; double l = dist(a, b); int m = std::max(1, (int)std::ceil(l / (0.3 * SC)));
            const double nx = l > 0 ? (b.y - a.y) / l : 0, ny = l > 0 ? -(b.x - a.x) / l : 0;       // out of the zone
            for (int j = 0; j < m; ++j) { Pt q(a.x + (int64_t)((b.x - a.x) * (double)j / m), a.y + (int64_t)((b.y - a.y) * (double)j / m)), c(q.x + (int64_t)((b.x - a.x) * 0.5 / m + nx * 0.1 * SC), q.y + (int64_t)((b.y - a.y) * 0.5 / m + ny * 0.1 * SC));
                p.push_back(q); on.push_back(below.inside(c)); s.push_back(l / m); run += l / m; }
        }
        const size_t n = p.size(); if (n < 3) continue;
        size_t from = 0; while (from < n && on[from]) ++from;
        if (from == n) {
            if (!IsPositive(path)) { Path64 q = path; std::reverse(q.begin(), q.end()); around.push_back(std::move(q)); }
            else if (run > longest) { longest = run; at = p[0]; }
            continue;
        }
        for (size_t k = 0; k < n;) {
            size_t j = k; double l = 0; while (j < n && on[(from + j) % n]) l += s[(from + j++) % n];
            if (l > longest) { longest = l; double half = 0; size_t q = k; while (q < j && (half += s[(from + q) % n]) < l / 2) ++q; at = p[(from + q) % n]; }
            k = std::max(j, k + 1);
        }
    }
    if (!around.empty()) return offs(uni(around), -1.2);              // the first rings lie on the island
    return longest < 1.5 * pitch * SC ? Paths64{} : Paths64{circle(at, pitch / 2, 24)};
}
// Fronts in the order of printing; empty when the area cannot be filled that way, or not before `most` mm.
inline std::vector<Paths64> grow_fronts(const Paths64& region, Paths64 from, double pitch, double most, const std::function<void()>& tick) {
    std::vector<Paths64> out; if (from.empty() || region.empty()) return out;
    const double whole = area_mm2(region); Paths64 have = inter(from, region); double got = area_mm2(have);
    for (int k = 1;; ++k) {
        if (k % 16 == 0) tick();
        Paths64 edge = SimplifyPaths(offs(have.empty() ? from : uni(have, from), pitch, JoinType::Round), 0.004 * SC), next = inter(edge, region);
        for (auto& p : edge) p.push_back(p.front());
        Paths64 lines;
        for (auto& p : clip_open(edge, region)) {                    // a ring is cut where its description starts: joined again
            bool joined = false;
            for (auto& q : lines) if (!q.empty() && dist(q.back(), q.front()) > 1) {
                if (dist(q.back(), p.front()) < 2) { q.insert(q.end(), p.begin() + 1, p.end()); joined = true; break; }
                if (dist(p.back(), q.front()) < 2) { p.insert(p.end(), q.begin() + 1, q.end()); q = std::move(p); joined = true; break; }
            }
            if (!joined) lines.push_back(std::move(p));
        }
        lines.erase(std::remove_if(lines.begin(), lines.end(), [&](auto& p) { double l = 0; for (size_t j = 1; j < p.size(); ++j) l += dist(p[j - 1], p[j]); return l < pitch * SC; }), lines.end());
        const double now = area_mm2(next);
        if (now - got < 1e-4 * whole + 1e-3 || k > 5000) break;
        if (most > 0 && k * pitch > most) return {};
        if (!lines.empty()) out.push_back(std::move(lines));
        have = std::move(next); got = now;
    }
    if (got < 0.9 * whole) return {};                                // a part of the area is out of reach
    return out;
}
}  // namespace csl
