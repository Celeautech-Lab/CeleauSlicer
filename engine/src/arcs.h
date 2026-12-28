// Short straight moves of a curve written as one arc, G2 or G3 (extras/arcs).
#pragma once
#include <algorithm>
#include <cmath>
#include <vector>

namespace csl {
struct Arc { size_t count = 0; double cx = 0, cy = 0; bool ccw = false; };       // moves it replaces, centre

// Longest arc that starts with the move k, before `end`. Move: x, y, z, v, a, e, w, role, fan, slot, inst, hang.
template <class M> Arc find_arc(const std::vector<M>& mv, size_t k, size_t end, double tol) {
    Arc best; if (k == 0) return best;
    const M& f = mv[k]; const double x0 = mv[k - 1].x, y0 = mv[k - 1].y, z0 = mv[k - 1].z;
    auto len = [&](size_t i) { return std::hypot(double(mv[i].x) - mv[i - 1].x, double(mv[i].y) - mv[i - 1].y); };
    const double l0 = len(k); if (l0 < 1e-3 || std::abs(f.z - z0) > 1e-4) return best;
    const double per = f.e / l0;
    double turn = 0, total = l0; int side = 0;
    for (size_t i = k + 1; i < end && i < k + 400; ++i) {
        const M& m = mv[i]; const double l = len(i);
        if (m.role != f.role || m.fan != f.fan || m.slot != f.slot || m.inst != f.inst || m.a != f.a || std::abs(m.z - f.z) > 1e-4 || std::abs(m.v - f.v) > 0.004 * f.v ||
            std::abs(m.w - f.w) > 0.004 || l < 1e-3 || !(m.e > 0) || std::abs(m.e / l - per) > 0.03 * per + 1e-5 / l) break;
        double ux = double(mv[i - 1].x) - mv[i - 2].x, uy = double(mv[i - 1].y) - mv[i - 2].y, wx = double(m.x) - mv[i - 1].x, wy = double(m.y) - mv[i - 1].y;
        double t = std::atan2(ux * wy - uy * wx, ux * wx + uy * wy);
        if (std::abs(t) > 0.8) break;                                // a corner
        int s = t > 0 ? 1 : t < 0 ? -1 : 0; if (side && s && s != side && std::abs(t) > 1e-3) break; if (!side) side = s;
        turn += t; total += l; if (std::abs(turn) > 4.2) break;     // a bit more than half a turn
        const size_t n = i - k + 1; if (n < 3) continue;
        // Circle through both ends and the vertex closest to the middle.
        size_t mid = k; double run = 0; for (size_t q = k; q < i && run < total / 2; ++q) { run += len(q); mid = q; }
        double ax = mv[mid].x - x0, ay = mv[mid].y - y0, bx = m.x - x0, by = m.y - y0, d = 2 * (ax * by - ay * bx);
        if (std::abs(d) < 1e-9) continue;
        double cx = (by * (ax * ax + ay * ay) - ay * (bx * bx + by * by)) / d, cy = (ax * (bx * bx + by * by) - bx * (ax * ax + ay * ay)) / d, r = std::hypot(cx, cy);
        if (r > 2000 || r < 0.05) { if (n > 6 && best.count) break; continue; }
        bool ok = true;
        for (size_t q = k; q <= i && ok; ++q) {
            double px = mv[q - 1].x - x0, py = mv[q - 1].y - y0, qx = mv[q].x - x0, qy = mv[q].y - y0;
            ok = std::abs(std::hypot(qx - cx, qy - cy) - r) <= tol && std::abs(std::hypot((px + qx) / 2 - cx, (py + qy) / 2 - cy) - r) <= tol;
        }
        if (!ok) { if (best.count && i > k + best.count + 4) break; continue; }
        if ((d > 0) != (turn > 0)) continue;
        if (total * total / (8 * r) < tol) continue;                 // as good as straight
        best = {n, x0 + cx, y0 + cy, turn > 0};
    }
    return best;
}
}  // namespace csl
