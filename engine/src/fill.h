// Infill patterns. Every function returns open polylines inside `region`.
#pragma once
#include "geom.h"

namespace csl {
inline Pt rot(const Pt& p, double c, double s) {
    return Pt((int64_t)std::llround(p.x * c - p.y * s), (int64_t)std::llround(p.x * s + p.y * c));
}

// Parallel lines linked into zigzags. `fit` adapts the pitch so that the lines fill
// the region exactly (solid surfaces); the pitch really used is returned in `used`.
inline Paths64 fill_lines(const Paths64& region, double angle_deg, double pitch, double shift,
                          bool fit, bool link, double* used = nullptr) {
    Paths64 out;
    if (used) *used = pitch;
    if (region.empty() || pitch <= 0) return out;
    double a = angle_deg * PI_ / 180, c = std::cos(a), s = std::sin(a);
    Paths64 r; r.reserve(region.size());
    int64_t lo = INT64_MAX, hi = INT64_MIN;
    for (auto& p : region) {
        Path64 q; q.reserve(p.size());
        for (auto& pt : p) { q.push_back(rot(pt, c, -s)); lo = std::min(lo, q.back().y); hi = std::max(hi, q.back().y); }
        r.push_back(std::move(q));
    }
    double y0, step; int rows;
    if (fit) {
        double h = double(hi - lo);
        int n = std::max(1, (int)std::ceil(h / (pitch * SC) - 0.02));
        step = h / n; rows = n + 1; y0 = (double)lo;
        if (h < 0.25 * pitch * SC) { rows = 1; y0 = (lo + hi) / 2.0; step = pitch * SC; }
        if (used) *used = std::min(pitch * 1.02, step / SC);
    } else {
        step = pitch * SC;
        double k = std::ceil((lo - shift * SC) / step);
        y0 = k * step + shift * SC;
        rows = std::max(0, (int)std::floor((hi - y0) / step) + 1);
    }
    std::vector<double> ys(rows);
    for (int i = 0; i < rows; ++i) ys[i] = std::clamp(y0 + i * step, lo + 60.0, std::max(lo + 60.0, hi - 60.0)) + 0.5;
    std::vector<std::vector<double>> xs(rows);
    for (auto& p : r)
        for (size_t i = 0, n = p.size(); i < n; ++i) {
            Pt u = p[i], w = p[(i + 1) % n];
            if (u.y == w.y) continue;
            if (u.y > w.y) std::swap(u, w);
            for (int k = int(std::lower_bound(ys.begin(), ys.end(), (double)u.y) - ys.begin()); k < rows && ys[k] < w.y; ++k)
                xs[k].push_back(u.x + (ys[k] - u.y) * double(w.x - u.x) / double(w.y - u.y));
        }
    struct Sg { double x0, x1; bool used = false; };
    std::vector<std::vector<Sg>> seg(rows);
    for (int k = 0; k < rows; ++k) {
        std::sort(xs[k].begin(), xs[k].end());
        for (size_t i = 0; i + 1 < xs[k].size(); i += 2)
            if (xs[k][i + 1] - xs[k][i] > 0.05 * SC) seg[k].push_back({xs[k][i], xs[k][i + 1]});
    }
    RegionIndex idx; if (link) idx.build(offs(r, 0.02));
    double reach = step * (fit ? 3.0 : 1.8);
    for (int k0 = 0; k0 < rows; ++k0)
        for (auto& s0 : seg[k0]) {
            if (s0.used) continue;
            Path64 p; Sg* cur = &s0; int k = k0; bool right = (k0 % 2) == 0;
            while (cur) {
                cur->used = true;
                double xa = right ? cur->x0 : cur->x1, xb = right ? cur->x1 : cur->x0;
                p.emplace_back((int64_t)xa, (int64_t)ys[k]); p.emplace_back((int64_t)xb, (int64_t)ys[k]);
                Sg* nx = nullptr;
                if (link && k + 1 < rows) {
                    double best = reach; bool nr = right;
                    for (auto& q : seg[k + 1]) {
                        if (q.used) continue;
                        for (bool from_left : {true, false}) {
                            double x = from_left ? q.x0 : q.x1;
                            double d = std::hypot(x - xb, ys[k + 1] - ys[k]);
                            if (d < best && !idx.crosses(Pt((int64_t)xb, (int64_t)ys[k]), Pt((int64_t)x, (int64_t)ys[k + 1]))) {
                                best = d; nx = &q; nr = from_left;
                            }
                        }
                    }
                    right = nr;
                }
                cur = nx; ++k;
            }
            for (auto& q : p) q = rot(q, c, s);
            out.push_back(std::move(p));
        }
    return out;
}

inline Paths64 clip_open(const Paths64& lines, const Paths64& region) {
    Clipper64 c; c.AddOpenSubject(lines); c.AddClip(region);
    Paths64 closed, open;
    c.Execute(ClipType::Intersection, FillRule::NonZero, closed, open);
    return open;
}

// Lines where f changes its sign, by marching squares; f: nx by ny values, the first one at (i0, j0) cells of the origin.
inline Paths64 contour(const std::vector<double>& f, int nx, int ny, int64_t i0, int64_t j0, double cell) {
    // Each grid edge crossed by the surface is a node joined to one node per adjacent cell.
    std::unordered_map<int64_t, std::array<int64_t, 2>> nb;
    auto hkey = [&](int i, int j) { return ((int64_t)j * nx + i) * 2; };
    auto vkey = [&](int i, int j) { return ((int64_t)j * nx + i) * 2 + 1; };
    auto join = [&](int64_t a, int64_t c) {
        for (auto [p, q] : {std::pair{a, c}, std::pair{c, a}}) {
            auto& n = nb.try_emplace(p, std::array<int64_t, 2>{-1, -1}).first->second;
            (n[0] < 0 ? n[0] : n[1]) = q;
        }
    };
    for (int j = 0; j + 1 < ny; ++j)
        for (int i = 0; i + 1 < nx; ++i) {
            double A = f[(size_t)j * nx + i], B = f[(size_t)j * nx + i + 1], C = f[(size_t)(j + 1) * nx + i + 1], D = f[(size_t)(j + 1) * nx + i];
            int64_t e[4]; int n = 0;
            if ((A > 0) != (B > 0)) e[n++] = hkey(i, j);
            if ((B > 0) != (C > 0)) e[n++] = vkey(i + 1, j);
            if ((C > 0) != (D > 0)) e[n++] = hkey(i, j + 1);
            if ((D > 0) != (A > 0)) e[n++] = vkey(i, j);
            if (n == 2) join(e[0], e[1]);
            else if (n == 4) {
                if (((A + B + C + D) > 0) == (A > 0)) { join(e[0], e[1]); join(e[2], e[3]); }
                else { join(e[3], e[0]); join(e[1], e[2]); }
            }
        }
    auto pos = [&](int64_t key) {
        int64_t q = key / 2; int i = int(q % nx), j = int(q / nx);
        double a = f[(size_t)q], bb = key % 2 ? f[(size_t)q + nx] : f[(size_t)q + 1], t = a / (a - bb);
        return Pt(su((i0 + i + (key % 2 ? 0 : t)) * cell), su((j0 + j + (key % 2 ? t : 0)) * cell));
    };
    Paths64 lines; std::unordered_map<int64_t, char> seen;
    auto trace = [&](int64_t k0) {
        Path64 p; int64_t prev = -1, cur = k0;
        while (cur >= 0 && !seen[cur]) {
            seen[cur] = 1; p.push_back(pos(cur));
            auto& n = nb[cur]; int64_t nx_ = (n[0] >= 0 && n[0] != prev && !seen[n[0]]) ? n[0] : (n[1] >= 0 && !seen[n[1]]) ? n[1] : -1;
            prev = cur; cur = nx_;
        }
        if (p.size() > 1) lines.push_back(std::move(p));
    };
    std::vector<int64_t> keys; keys.reserve(nb.size());
    for (auto& [key, n] : nb) keys.push_back(key);
    std::sort(keys.begin(), keys.end());       // deterministic output
    for (auto key : keys) if (nb[key][1] < 0 && !seen[key]) trace(key);
    for (auto key : keys) if (!seen[key]) trace(key);
    return lines;
}

// Implicit gyroid surface cut at height z, contoured by marching squares.
inline Paths64 fill_gyroid(const Paths64& region, double pitch, double z) {
    // Mean contour length per unit area, in units of the wave number, integrated numerically
    // over one z period. It gives the wave number that matches the requested density.
    const double LEN = 0.3933;
    if (region.empty()) return {};
    double k = 1.0 / (pitch * LEN);          // rad per mm
    Rect64 b = GetBounds(region);
    double cell = (2 * PI_ / k) / 20;
    int64_t i0 = (int64_t)std::floor(mm(b.left) / cell) - 1, i1 = (int64_t)std::ceil(mm(b.right) / cell) + 1;
    int64_t j0 = (int64_t)std::floor(mm(b.top) / cell) - 1, j1 = (int64_t)std::ceil(mm(b.bottom) / cell) + 1;
    int nx = int(i1 - i0) + 1, ny = int(j1 - j0) + 1;
    double sz = std::sin(z * k), cz = std::cos(z * k);
    std::vector<double> sx(nx), cx(nx), f((size_t)nx * ny);
    for (int i = 0; i < nx; ++i) { double x = (i0 + i) * cell * k; sx[i] = std::sin(x); cx[i] = std::cos(x); }
    for (int j = 0; j < ny; ++j) {
        double y = (j0 + j) * cell * k, sy = std::sin(y), cy = std::cos(y);
        for (int i = 0; i < nx; ++i) f[(size_t)j * nx + i] = sx[i] * cy + sy * cz + sz * cx[i] + 1e-9;
    }
    return SimplifyPaths(clip_open(contour(f, nx, ny, i0, j0, cell), region), 0.05 * SC, false);
}

inline Paths64 fill_concentric(Paths64 region, double pitch) {
    Paths64 out;
    while (!region.empty()) {
        for (auto p : region) { p.push_back(p.front()); out.push_back(std::move(p)); }
        region = offs(region, -pitch);
    }
    return out;
}

// Sparse infill: `density` in 0..1, `width` the line spacing of a 100 % fill.
inline Paths64 fill_sparse(const Paths64& region, const std::string& pattern, double density,
                           double spacing, double angle, double z, int layer) {
    double p = spacing / density;
    Paths64 out;
    if (pattern == "gyroid") return fill_gyroid(region, p, z);
    if (pattern == "concentric") return fill_concentric(region, p);
    if (pattern == "grid") {
        for (int k = 0; k < 2; ++k) append(out, fill_lines(region, angle + 90 * k, 2 * p, 0, false, true));
        return out;
    }
    if (pattern == "triangles" || pattern == "cubic") {
        double shift = pattern == "cubic" ? z / std::sqrt(2.0) : 0;   // planes of cubes standing on a corner
        for (int k = 0; k < 3; ++k) append(out, fill_lines(region, angle + 120 * k, 3 * p, shift, false, true));
        return out;
    }
    return fill_lines(region, angle + 90 * (layer % 2), p, 0, false, true);   // rectilinear
}
}  // namespace csl
