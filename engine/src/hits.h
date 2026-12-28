// Last look at the finished toolpath: does the nozzle ever go lower than something printed under its way?
#pragma once
#include <algorithm>
#include <cmath>
#include <vector>

namespace csl {
struct Hits { long moves = 0; double depth = 0; long worst = -1; };

// `m`: moves of 13 values, x0 y0 z0 x1 y1 z1 width height speed role…; roles from `travel` on print nothing.
inline Hits look_for_hits(const std::vector<float>& m, int travel, double bx, double by, double tolerance = 0.02) {
    const double C = std::max(0.2, std::max(bx, by) / 2500); const long nx = (long)(bx / C) + 2, ny = (long)(by / C) + 2;
    Hits out; std::vector<float> top((size_t)(nx * ny), 0.0f); const double per = 1 / C;
    for (size_t k = 0; k * 13 < m.size(); ++k) {
        const float* v = &m[k * 13]; const double x0 = v[0], y0 = v[1], z0 = v[2], dx = v[3] - x0, dy = v[4] - y0, dz = v[5] - z0;
        const int steps = std::max(1, (int)std::ceil(std::sqrt(dx * dx + dy * dy) * per)); const double one = 1.0 / steps; double low = 0;
        const bool prints = (int)v[9] < travel; const double r = 0.3 * v[6];         // the middle of the line only: its neighbours touch its edges
        if (k) for (int s = 0; s <= steps; ++s) {                                 // the first move comes from nowhere
            const double t = s * one; const long i = (long)((x0 + t * dx) * per), j = (long)((y0 + t * dy) * per);
            if (i >= 0 && j >= 0 && i < nx && j < ny) low = std::max(low, top[(size_t)(j * nx + i)] - (z0 + t * dz));
        }
        if (low > tolerance) { ++out.moves; if (low > out.depth) { out.depth = low; out.worst = (long)k; } }
        if (prints) for (int s = 0; s <= steps; ++s) {
            const double t = s * one, x = x0 + t * dx, y = y0 + t * dy; const float z = (float)(z0 + t * dz);
            const long i0 = std::max(0L, (long)std::ceil((x - r) * per - 0.5)), i1 = std::min(nx - 1, (long)std::floor((x + r) * per - 0.5));
            const long j0 = std::max(0L, (long)std::ceil((y - r) * per - 0.5)), j1 = std::min(ny - 1, (long)std::floor((y + r) * per - 0.5));
            for (long j = j0; j <= j1; ++j) for (long i = i0; i <= i1; ++i) { float& c = top[(size_t)(j * nx + i)]; if (c < z) c = z; }
        }
    }
    return out;
}
}  // namespace csl
