// More infill patterns, and those of the top and bottom surfaces. Lines are placed from the middle of the object, so
// that they stay above each other from one layer to the next.
#pragma once
#include "fill.h"

namespace csl {
inline Paths64 turned(const Paths64& a, double deg) {
    double c = std::cos(deg * PI_ / 180), s = std::sin(deg * PI_ / 180); Paths64 out = a;
    for (auto& p : out) for (auto& q : p) q = rot(q, c, s);
    return out;
}
// Clips lines drawn upright to a region turned by `angle`.
template <class F> Paths64 upright(const Paths64& region, double angle, const F& draw) {
    if (region.empty()) return {};
    Paths64 r = turned(region, -angle); return turned(SimplifyPaths(clip_open(draw(GetBounds(r)), r), 0.02 * SC, false), angle);
}

// Hexagons whose walls are drawn once each, two lines side by side where two cells share an upright wall: no crossing.
inline Paths64 fill_honeycomb(const Paths64& region, double p, double s, double angle) {
    return upright(region, angle, [&](const Rect64& b) {
        const double a = 1.5396 * p, w = std::sqrt(3.0) / 2 * a, H = 1.5 * a, o = std::min(s, 0.8 * w) / 2; Paths64 out;       // side, half a cell, height of a row
        int j0 = (int)std::floor(mm((double)b.left) / (2 * w)) - 1, j1 = (int)std::ceil(mm((double)b.right) / (2 * w)) + 1, r0 = (int)std::floor(mm((double)b.top) / H) - 1, r1 = (int)std::ceil(mm((double)b.bottom) / H) + 1;
        for (int j = j0; j <= j1; ++j) for (int right : {0, 1}) {
            Path64 q; const double even = 2 * w * (j + right) + (right ? -o : o), odd = 2 * w * j + w + (right ? o : -o);
            for (int r = r0; r <= r1; ++r) { double x = r % 2 ? odd : even; q.emplace_back(su(x), su(r * H)); q.emplace_back(su(x), su(r * H + a)); }
            if ((j * 2 + right) % 2) std::reverse(q.begin(), q.end());
            out.push_back(std::move(q));
        }
        return out;
    });
}
// Level curves of a surface that repeats in the three directions, `length`: of these curves per area, for a wave number of 1.
template <class F> Paths64 fill_surface(const Paths64& region, double pitch, double length, const F& value) {
    if (region.empty()) return {};
    const double k = 1.0 / (pitch * length), cell = (2 * PI_ / k) / 24; Rect64 b = GetBounds(region);
    int64_t i0 = (int64_t)std::floor(mm((double)b.left) / cell) - 1, i1 = (int64_t)std::ceil(mm((double)b.right) / cell) + 1, j0 = (int64_t)std::floor(mm((double)b.top) / cell) - 1, j1 = (int64_t)std::ceil(mm((double)b.bottom) / cell) + 1;
    int nx = int(i1 - i0) + 1, ny = int(j1 - j0) + 1; std::vector<double> f((size_t)nx * ny);
    for (int j = 0; j < ny; ++j) for (int i = 0; i < nx; ++i) f[(size_t)j * nx + i] = value((i0 + i) * cell * k, (j0 + j) * cell * k, k) + 1e-9;
    return SimplifyPaths(clip_open(contour(f, nx, ny, i0, j0, cell), region), 0.05 * SC, false);
}
// One line that fills the plane by quarters; only the quarters near the region are drawn.
inline Paths64 fill_hilbert(const Paths64& region, double p, double angle) {
    return upright(region, angle, [&](const Rect64& b) {
        const double far_ = std::max({std::abs(mm((double)b.left)), std::abs(mm((double)b.right)), std::abs(mm((double)b.top)), std::abs(mm((double)b.bottom))}) + p;
        int n = 1; while ((1 << n) * p / 2 < far_ && n < 13) ++n;
        Paths64 out; Path64 cur; const double half = (1 << n) * p / 2;
        auto draw = [&](auto&& self, double x, double y, double xi, double xj, double yi, double yj, int m) -> void {
            double x0 = std::min({x, x + xi, x + yi, x + xi + yi}), x1 = std::max({x, x + xi, x + yi, x + xi + yi}), y0 = std::min({y, y + xj, y + yj, y + xj + yj}), y1 = std::max({y, y + xj, y + yj, y + xj + yj});
            if (su(x1 + p) < b.left || su(x0 - p) > b.right || su(y1 + p) < b.top || su(y0 - p) > b.bottom) { if (cur.size() > 1) out.push_back(cur); cur.clear(); return; }
            if (!m) { cur.emplace_back(su(x + (xi + yi) / 2), su(y + (xj + yj) / 2)); return; }
            self(self, x, y, yi / 2, yj / 2, xi / 2, xj / 2, m - 1); self(self, x + xi / 2, y + xj / 2, xi / 2, xj / 2, yi / 2, yj / 2, m - 1);
            self(self, x + xi / 2 + yi / 2, y + xj / 2 + yj / 2, xi / 2, xj / 2, yi / 2, yj / 2, m - 1); self(self, x + xi / 2 + yi, y + xj / 2 + yj, -yi / 2, -yj / 2, -xi / 2, -xj / 2, m - 1);
        };
        draw(draw, -half, -half, 2 * half, 0, 0, 2 * half, n); if (cur.size() > 1) out.push_back(cur);
        return out;
    });
}
// One spiral from the middle: round (star = false), or with eight points.
inline Paths64 fill_spiral(const Paths64& region, double p, bool star, double angle) {
    return upright(region, star ? angle : 0, [&](const Rect64& b) {
        double far_ = 0; for (int64_t x : {b.left, b.right}) for (int64_t y : {b.top, b.bottom}) far_ = std::max(far_, std::hypot(mm((double)x), mm((double)y)));
        Paths64 out(1); Path64& q = out[0];
        if (!star) { for (double t = 0; p * t / (2 * PI_) < far_ + p; t += std::min(0.35, std::sqrt(8 * 0.01 / std::max(0.05, p * t / (2 * PI_))))) { double r = p * t / (2 * PI_); q.emplace_back(su(r * std::cos(t)), su(r * std::sin(t))); } return out; }
        const double in = std::cos(PI_ / 4) / std::cos(PI_ / 8), h = std::cos(PI_ / 4);                                  // two squares turned by an eighth: inner corners, distance of the sides
        for (int i = 0;; ++i) { double r = p / h * i / 16, a = i * PI_ / 8, k = i % 2 ? in : 1; if (r * in > far_ + p) break; q.emplace_back(su(r * k * std::cos(a)), su(r * k * std::sin(a))); }
        return out;
    });
}
// Lines drawn one after the other from one side to the other: a line never comes before the one it leans on, so that the
// surface shines the same way everywhere. In their printing order.
inline Paths64 fill_monotonic(const Paths64& region, double angle, double pitch, double* used, bool link) {
    Paths64 one = fill_lines(region, angle, pitch, 0, true, false, used), out; if (one.empty()) return one;
    const double c = std::cos(angle * PI_ / 180), s = std::sin(angle * PI_ / 180), step = *used * SC;
    struct Seg { double y, x0, x1; Path64 p; std::vector<int> next; int wait = 0; bool done = false; };
    std::vector<Seg> v; for (auto& l : one) { Pt a = rot(l.front(), c, -s), b = rot(l.back(), c, -s); if (a.x > b.x) { std::swap(a, b); std::reverse(l.begin(), l.end()); } v.push_back({(a.y + b.y) / 2.0, (double)a.x, (double)b.x, l, {}, 0, false}); }
    std::stable_sort(v.begin(), v.end(), [](auto& a, auto& b) { return a.y < b.y; });
    for (size_t i = 0; i < v.size(); ++i) for (size_t j = i + 1; j < v.size() && v[j].y - v[i].y < 1.6 * step; ++j)
        if (v[j].y - v[i].y > 0.4 * step && v[j].x0 < v[i].x1 + step && v[j].x1 > v[i].x0 - step) { v[i].next.push_back((int)j); ++v[j].wait; }
    RegionIndex idx; idx.build(offs(region, 0.02)); int cur = -1; bool right = true; Path64 path;
    for (size_t left = v.size(); left > 0; --left) {
        int best = -1; double bd = 1e300; bool br = true, tied = false; Pt here = path.empty() ? v[0].p[0] : path.back();
        if (cur >= 0) for (int j : v[cur].next) if (!v[j].done && !v[j].wait) for (bool r : {true, false}) { const Pt& a = r ? v[j].p.front() : v[j].p.back(); double d = dist(here, a); if (d < 3 * step && d < bd && !idx.crosses(here, a)) { bd = d; best = j; br = r; tied = true; } }
        if (best < 0) for (size_t j = 0; j < v.size(); ++j) if (!v[j].done && !v[j].wait) for (bool r : {true, false}) { double d = dist(here, r ? v[j].p.front() : v[j].p.back()); if (d < bd) { bd = d; best = (int)j; br = r; } }
        Seg& g = v[best]; g.done = true; for (int j : g.next) --v[j].wait; right = br;
        if (!(tied && link) && !path.empty()) { out.push_back(path); path.clear(); }
        if (right) path.insert(path.end(), g.p.begin(), g.p.end()); else path.insert(path.end(), g.p.rbegin(), g.p.rend());
        cur = best;
    }
    out.push_back(path); return out;
}
// Cubes that get smaller near what they hold: small ones in `near_`, medium ones in `mid`.
inline Paths64 fill_nested(const Paths64& region, const Paths64& near_, const Paths64& mid, double p, double angle, double z) {
    Paths64 out; const double s = z / std::sqrt(2.0);
    for (int k = 0; k < 3; ++k) {
        append(out, fill_lines(region, angle + 120 * k, 12 * p, s, false, true)); append(out, fill_lines(mid, angle + 120 * k, 12 * p, s + 6 * p, false, true)); append(out, fill_lines(near_, angle + 120 * k, 6 * p, s + 3 * p, false, true));
    }
    return out;
}
// Sparse infill: `density` in 0..1, `spacing` the line spacing of a 100 % fill.
inline Paths64 fill_pattern(const Paths64& region, const std::string& pattern, double density, double spacing, double angle, double z, int layer) {
    const double p = spacing / density;
    if (pattern == "honeycomb") return fill_honeycomb(region, p, spacing, angle);
    if (pattern == "hilbert") return fill_hilbert(region, p, angle);
    if (pattern == "archimedean") return fill_spiral(region, p, false, 0);
    if (pattern == "octagram") return fill_spiral(region, p, true, angle);
    if (pattern == "aligned") return fill_lines(region, angle, p, 0, false, true);
    if (pattern == "stars") { Paths64 out; for (int k = 0; k < 3; ++k) append(out, fill_lines(region, angle + 120 * k, 3 * p, k == 2 ? 1.5 * p : 0, false, true)); return out; }
    if (pattern == "schwarz_p") return fill_surface(region, p, 0.3003, [z](double x, double y, double k) { return std::cos(x) + std::cos(y) + std::cos(z * k); });
    if (pattern == "schwarz_d") return fill_surface(region, p, 0.4852, [z](double x, double y, double k) { double c = std::cos(z * k), s = std::sin(z * k); return std::cos(x) * std::cos(y) * c - std::sin(x) * std::sin(y) * s; });
    return fill_sparse(region, pattern == "adaptive_cubic" || pattern == "support_cubic" ? "cubic" : pattern, density, spacing, angle, z, layer);
}
// Solid surface seen from the outside. Lines already as wide apart as `used`; `ordered`: to print as they come.
inline Paths64 fill_surface_of(const Paths64& region, const std::string& pattern, double angle, double pitch, double* used, bool* ordered) {
    *used = pitch; *ordered = pattern != "hilbert" && pattern != "archimedean" && pattern != "octagram";
    if (pattern == "monotonic" || pattern == "monotonic_lines") return fill_monotonic(region, angle, pitch, used, pattern == "monotonic");
    if (pattern == "concentric") return fill_concentric(region, pitch);
    if (pattern == "hilbert") return fill_hilbert(region, pitch, 0);
    if (pattern == "archimedean" || pattern == "octagram") return fill_spiral(region, pitch, pattern == "octagram", 0);
    return fill_lines(region, angle, pitch, 0, true, true, used);
}
}  // namespace csl
