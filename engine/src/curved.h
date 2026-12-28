// Curved top surfaces (extras/curved_tops): the last sheets follow the slope of the part instead of being cut in steps.
//
// The body of the part is printed flat, a few sheets lower than the surface; then, above it, sheets of one layer height
// each follow the surface. A height map of what is already printed tells, for every place, how low the tip and the cone of
// the nozzle may go: where they cannot, the part stays flat.
#pragma once
#include "fill.h"
#include "mesh.h"
#include "support.h"

namespace csl {
struct CurveCfg {
    int sheets = 0; double slope = 0, cone = 0, reach = 0, tip = 0, speed = 0, az = 0, t = 0;     // tangents of the angles; tip: radius of its flat end; az: acceleration of Z; t: thickness of a sheet
    bool solo = false;                                               // the other objects may already be finished (extras/one_by_one)
    bool on() const { return sheets > 0 && slope > 0 && cone > 0 && reach > 0 && t > 0; }
};
struct CurvePath { Path64 p; std::vector<float> z, gap; double w = 0, per = 0; bool edge = false, loop = false; int sheet = 0; };   // section of the line: per x gap
struct Curved { int layer = 0; double area = 0; std::vector<CurvePath> paths; };
struct Around { const Mesh* mesh; double dx, dy; };                                          // other object of the plate, in the coordinates of this one

// Heights of a patch of the surface, at any point.
class PatchHeights {
    const Mesh& m; std::vector<uint32_t> tri; std::vector<std::vector<uint32_t>> bin; double x0 = 0, y0 = 0, step = 1; int nx = 1, ny = 1;
public:
    PatchHeights(const Mesh& mesh, std::vector<uint32_t> t) : m(mesh), tri(std::move(t)) {
        double x1 = -1e300, y1 = -1e300; x0 = y0 = 1e300;
        for (auto k : tri) for (auto i : m.t[k]) { x0 = std::min(x0, m.v[i][0]); x1 = std::max(x1, m.v[i][0]); y0 = std::min(y0, m.v[i][1]); y1 = std::max(y1, m.v[i][1]); }
        step = std::max({(x1 - x0) / 256, (y1 - y0) / 256, 0.5}); nx = (int)((x1 - x0) / step) + 1; ny = (int)((y1 - y0) / step) + 1; bin.resize((size_t)nx * ny);
        for (auto k : tri) {
            auto &a = m.v[m.t[k][0]], &b = m.v[m.t[k][1]], &c = m.v[m.t[k][2]];
            int i0 = col(std::min({a[0], b[0], c[0]})), i1 = col(std::max({a[0], b[0], c[0]})), j0 = row(std::min({a[1], b[1], c[1]})), j1 = row(std::max({a[1], b[1], c[1]}));
            for (int j = j0; j <= j1; ++j) for (int i = i0; i <= i1; ++i) bin[(size_t)j * nx + i].push_back(k);
        }
    }
    int col(double x) const { return std::clamp((int)std::floor((x - x0) / step), 0, nx - 1); }
    int row(double y) const { return std::clamp((int)std::floor((y - y0) / step), 0, ny - 1); }
    double at(double x, double y) const {
        double best = -1e300;
        for (auto k : bin[(size_t)row(y) * nx + col(x)]) {
            auto &a = m.v[m.t[k][0]], &b = m.v[m.t[k][1]], &c = m.v[m.t[k][2]];
            double A = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]); if (A <= 0) continue;
            double u = ((x - a[0]) * (c[1] - a[1]) - (y - a[1]) * (c[0] - a[0])) / A, w = ((b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])) / A;
            if (u >= -1e-6 && w >= -1e-6 && u + w <= 1 + 1e-6) best = std::max(best, a[2] + u * (b[2] - a[2]) + w * (c[2] - a[2]));
        }
        if (best > -1e299) return best;
        double near_ = 1e300;                                        // just outside: closest point of the closest triangle
        for (int j = std::max(0, row(y) - 1); j <= std::min(ny - 1, row(y) + 1); ++j) for (int i = std::max(0, col(x) - 1); i <= std::min(nx - 1, col(x) + 1); ++i)
            for (auto k : bin[(size_t)j * nx + i]) for (int e = 0; e < 3; ++e) {
                auto &a = m.v[m.t[k][e]], &b = m.v[m.t[k][(e + 1) % 3]]; double dx = b[0] - a[0], dy = b[1] - a[1], l = dx * dx + dy * dy;
                double s = l > 0 ? std::clamp(((x - a[0]) * dx + (y - a[1]) * dy) / l, 0.0, 1.0) : 0, d = std::hypot(a[0] + s * dx - x, a[1] + s * dy - y);
                if (d < near_) { near_ = d; best = a[2] + s * (b[2] - a[2]); }
            }
        return best;
    }
};

class CurvePlanner {
    const Mesh& m; const std::vector<Paths64>& S; const std::vector<double>&zb, &h; const CurveCfg& c; const SupportLayers& sup; const std::vector<Around>& around;
    double w, infill_angle, overlap; const std::function<void()>& tick;
    // Map of the patch under way: squares of g mm from (gx, gy).
    double g = 0.25, gx = 0, gy = 0; int nx = 0, ny = 0;
    using Field = std::vector<float>; using Mask = std::vector<uint8_t>;
    static constexpr float NONE = -1e30f;
public:
    std::vector<Curved> parts; std::vector<Paths64> away, hidden; double refused = 0;      // per layer: what is not printed flat, what the sheets cover
    CurvePlanner(const Mesh& mesh, const std::vector<Paths64>& S_, const std::vector<double>& zb_, const std::vector<double>& h_, const CurveCfg& cfg, const SupportLayers& s,
                 const std::vector<Around>& a, double width, double angle, double over, const std::function<void()>& t)
        : m(mesh), S(S_), zb(zb_), h(h_), c(cfg), sup(s), around(a), w(width), infill_angle(angle), overlap(over), tick(t) {}

    void run(bool refit, double grow) {                              // refit: the sections are not exactly those of the mesh, larger by `grow`
        const size_t n = m.t.size(); std::vector<char> soft(n, 0); std::vector<float> tan_(n, 1e9f);
        for (size_t k = 0; k < n; ++k) {
            auto &a = m.v[m.t[k][0]], &b = m.v[m.t[k][1]], &d = m.v[m.t[k][2]];
            double ux = b[0] - a[0], uy = b[1] - a[1], uz = b[2] - a[2], vx = d[0] - a[0], vy = d[1] - a[1], vz = d[2] - a[2];
            double X = uy * vz - uz * vy, Y = uz * vx - ux * vz, Z = ux * vy - uy * vx;
            if (Z > 1e-9) { tan_[k] = (float)(std::hypot(X, Y) / Z); soft[k] = tan_[k] <= c.slope + 1e-4; }
        }
        std::vector<uint32_t> up(n); for (size_t k = 0; k < n; ++k) up[k] = (uint32_t)k;
        std::function<uint32_t(uint32_t)> root = [&](uint32_t k) { while (up[k] != k) k = up[k] = up[up[k]]; return k; };
        std::unordered_map<uint64_t, uint32_t> edge; edge.reserve(n * 2);
        for (uint32_t k = 0; k < n; ++k) if (soft[k]) for (int e = 0; e < 3; ++e) {
            uint32_t i = m.t[k][e], j = m.t[k][(e + 1) % 3]; auto [it, fresh] = edge.try_emplace((uint64_t)std::min(i, j) << 32 | std::max(i, j), k);
            if (!fresh) up[root(k)] = root(it->second);
        }
        std::unordered_map<uint32_t, std::vector<uint32_t>> group; for (uint32_t k = 0; k < n; ++k) if (soft[k]) group[root(k)].push_back(k);
        std::vector<std::pair<double, std::vector<uint32_t>*>> order;
        for (auto& [r, t] : group) {
            double sloped = 0, top = -1e300;
            for (auto k : t) { if (tan_[k] > 0.02) sloped += flat_area(k); for (auto i : m.t[k]) top = std::max(top, m.v[i][2]); }
            if (sloped >= MIN) order.emplace_back(top, &t);
        }
        std::sort(order.begin(), order.end(), [](auto& a, auto& b) { return a.first != b.first ? a.first < b.first : (*a.second)[0] < (*b.second)[0]; });
        away.assign(S.size(), {}); hidden.assign(S.size(), {});
        for (auto& [top, t] : order) { tick(); std::sort(t->begin(), t->end()); patch(*t, tan_, top, refit, std::max(0.0, grow)); }
    }

private:
    static constexpr double MIN = 20;                                // smallest sloped area worth it, mm2
    double top_of(int i) const { return zb[i] + h[i]; }
    double middle(int i) const { return zb[i] + h[i] / 2; }
    double flat_area(uint32_t k) const {
        auto &a = m.v[m.t[k][0]], &b = m.v[m.t[k][1]], &d = m.v[m.t[k][2]]; return ((b[0] - a[0]) * (d[1] - a[1]) - (b[1] - a[1]) * (d[0] - a[0])) / 2;
    }
    // Rank of the last flat layer of a part that goes up to z there, -1 for none.
    int last_under(double z) const {
        int lo = 0, hi = (int)zb.size(); while (lo < hi) { int q = (lo + hi) / 2; if (middle(q) < z) lo = q + 1; else hi = q; }
        return lo - 1;
    }
    float stair(double z) const { int i = last_under(z); return i < 0 ? 0.f : (float)top_of(i); }

    // Directed edges of the patch that belong to one of its triangles only.
    std::vector<std::pair<uint32_t, uint32_t>> border(const std::vector<uint32_t>& t) const {
        std::unordered_map<uint64_t, int> n; auto key = [](uint32_t a, uint32_t b) { return (uint64_t)a << 32 | b; };
        for (auto k : t) for (int e = 0; e < 3; ++e) {
            uint32_t a = m.t[k][e], b = m.t[k][(e + 1) % 3]; auto it = n.find(key(b, a));
            if (it != n.end() && it->second > 0) --it->second; else ++n[key(a, b)];
        }
        std::vector<std::pair<uint32_t, uint32_t>> all;
        for (auto& [k, q] : n) for (int i = 0; i < q; ++i) all.emplace_back((uint32_t)(k >> 32), (uint32_t)k);
        std::sort(all.begin(), all.end()); return all;
    }
    // Parts of the patch higher than each z, seen from above. Not the sections of the mesh: they also hold what is hollow under the surface.
    std::vector<Paths64> higher(const std::vector<uint32_t>& t, const std::vector<std::pair<uint32_t, uint32_t>>& edges, const std::vector<double>& zs) const {
        std::vector<std::vector<uint32_t>> cut(zs.size()); std::vector<Paths64> out(zs.size());
        for (auto k : t) { double a = m.v[m.t[k][0]][2], b = m.v[m.t[k][1]][2], d = m.v[m.t[k][2]][2], lo = std::min({a, b, d}), hi = std::max({a, b, d});
            for (size_t q = std::lower_bound(zs.begin(), zs.end(), lo) - zs.begin(); q < zs.size() && zs[q] < hi; ++q) cut[q].push_back(k); }
        parallel_for((int)zs.size(), [&](int q) {
            tick(); const double z = zs[q]; struct Seg { uint64_t to; Pt a; bool used; }; std::vector<Seg> segs; std::vector<uint64_t> from; std::unordered_multimap<uint64_t, int> start;
            auto up = [&](uint32_t i) { return m.v[i][2] > z; };
            auto at = [&](uint32_t i, uint32_t j, uint64_t& key) {                              // i == j: a corner, otherwise the point of the edge at z
                if (i > j) std::swap(i, j); key = (uint64_t)i << 32 | j; const auto &a = m.v[i], &b = m.v[j];
                double s = i == j ? 0 : (z - a[2]) / (b[2] - a[2]); return Pt(su(a[0] + s * (b[0] - a[0])), su(a[1] + s * (b[1] - a[1]))); };
            auto add = [&](uint32_t a, uint32_t b, uint32_t d, uint32_t e) { uint64_t f, g_; Pt p = at(a, b, f); at(d, e, g_); start.emplace(f, (int)segs.size()); segs.push_back({g_, p, false}); from.push_back(f); };
            for (auto k : cut[q]) { int down = -1, rise = -1; for (int e = 0; e < 3; ++e) { bool a = up(m.t[k][e]), b = up(m.t[k][(e + 1) % 3]); if (a && !b) down = e; if (!a && b) rise = e; }
                if (down >= 0) add(m.t[k][down], m.t[k][(down + 1) % 3], m.t[k][rise], m.t[k][(rise + 1) % 3]); }
            for (auto& [a, b] : edges) { bool u = up(a), w_ = up(b); if (u && w_) add(a, a, b, b); else if (u) add(a, a, a, b); else if (w_) add(a, b, b, b); }
            Paths64 loops;
            for (size_t i = 0; i < segs.size(); ++i) { if (segs[i].used) continue; Path64 p; size_t k = i;
                while (true) { segs[k].used = true; p.push_back(segs[k].a); if (segs[k].to == from[i]) break; auto r = start.equal_range(segs[k].to); size_t nx_ = SIZE_MAX;
                    for (auto it = r.first; it != r.second; ++it) if (!segs[it->second].used) { nx_ = it->second; break; } if (nx_ == SIZE_MAX) break; k = nx_; }
                if (p.size() > 2) loops.push_back(std::move(p)); }
            out[q] = SimplifyPaths(uni(loops), 0.0025 * SC);
        });
        return out;
    }
    // Calls put(square, lowest, highest, height in its middle) for the squares that a triangle touches.
    template <class F> void draw(const std::array<double, 3>* v, F put) const {
        using P = std::array<double, 3>;
        double lx = std::min({v[0][0], v[1][0], v[2][0]}), hx = std::max({v[0][0], v[1][0], v[2][0]}), ly = std::min({v[0][1], v[1][1], v[2][1]}), hy = std::max({v[0][1], v[1][1], v[2][1]});
        if (hx < gx || hy < gy || lx > gx + nx * g || ly > gy + ny * g) return;
        double A = (v[1][0] - v[0][0]) * (v[2][1] - v[0][1]) - (v[1][1] - v[0][1]) * (v[2][0] - v[0][0]); bool wall = std::abs(A) < 1e-9;
        auto cut = [](const P* in, int n, P* out, int axis, double at, double side) {           // keeps side * (p - at) >= 0
            int q = 0;
            for (int i = 0; i < n; ++i) {
                const P &a = in[i], &b = in[(i + 1) % n]; double da = side * (a[axis] - at), db = side * (b[axis] - at);
                if (da >= 0) out[q++] = a;
                if ((da > 0 && db < 0) || (da < 0 && db > 0)) { double s = da / (da - db); out[q++] = {a[0] + s * (b[0] - a[0]), a[1] + s * (b[1] - a[1]), a[2] + s * (b[2] - a[2])}; }
            }
            return q; };
        int j0 = std::max(0, (int)std::floor((ly - gy) / g)), j1 = std::min(ny - 1, (int)std::floor((hy - gy) / g));
        for (int j = j0; j <= j1; ++j) {
            P a[8], b[8], e[10], f[10]; int n = cut(v, 3, a, 1, gy + j * g, 1); n = cut(a, n, b, 1, gy + (j + 1) * g, -1); if (n < 1) continue;
            double x0 = 1e300, x1 = -1e300; for (int i = 0; i < n; ++i) { x0 = std::min(x0, b[i][0]); x1 = std::max(x1, b[i][0]); }
            int i0 = std::max(0, (int)std::floor((x0 - gx) / g)), i1 = std::min(nx - 1, (int)std::floor((x1 - gx) / g));
            for (int i = i0; i <= i1; ++i) {
                int q = cut(b, n, e, 0, gx + i * g, 1); q = cut(e, q, f, 0, gx + (i + 1) * g, -1); if (q < 1) continue;
                double lo = 1e300, hi = -1e300; for (int k = 0; k < q; ++k) { lo = std::min(lo, f[k][2]); hi = std::max(hi, f[k][2]); }
                double mid = hi;
                if (!wall) { double px = gx + (i + 0.5) * g - v[0][0], py = gy + (j + 0.5) * g - v[0][1];
                    double u = (px * (v[2][1] - v[0][1]) - py * (v[2][0] - v[0][0])) / A, s = ((v[1][0] - v[0][0]) * py - (v[1][1] - v[0][1]) * px) / A;
                    mid = std::clamp(v[0][2] + u * (v[1][2] - v[0][2]) + s * (v[2][2] - v[0][2]), lo, hi); }
                put((size_t)j * nx + i, lo, hi, mid);
            }
        }
    }
    // Squares whose middle is in a clean set of polygons.
    Mask squares(const Paths64& p) const {
        Mask out((size_t)nx * ny, 0); std::vector<std::vector<double>> rows(ny);
        for (auto& q : p) for (size_t i = 0, n = q.size(); i < n; ++i) {
            double ax = mm((double)q[i].x), ay = mm((double)q[i].y), bx = mm((double)q[(i + 1) % n].x), by = mm((double)q[(i + 1) % n].y); if (ay == by) continue;
            double lo = std::min(ay, by), hi = std::max(ay, by); int j0 = std::max(0, (int)std::ceil((lo - gy) / g - 0.5)), j1 = std::min(ny - 1, (int)std::ceil((hi - gy) / g - 0.5) - 1);
            for (int j = j0; j <= j1; ++j) { double y = gy + (j + 0.5) * g; rows[j].push_back(ax + (y - ay) * (bx - ax) / (by - ay)); }
        }
        for (int j = 0; j < ny; ++j) { auto& r = rows[j]; std::sort(r.begin(), r.end());
            for (size_t k = 0; k + 1 < r.size(); k += 2) { int i0 = std::max(0, (int)std::ceil((r[k] - gx) / g - 0.5)), i1 = std::min(nx - 1, (int)std::ceil((r[k + 1] - gx) / g - 0.5) - 1);
                for (int i = i0; i <= i1; ++i) out[(size_t)j * nx + i] = 1; } }
        return out;
    }
    Paths64 shape_of(const Mask& on) const {                         // polygons that hold these squares, slightly larger
        Paths64 r; const double e = 0.75 * g;
        for (int j = 0; j < ny; ++j) for (int i = 0; i < nx;) {
            if (!on[(size_t)j * nx + i]) { ++i; continue; }
            int k = i; while (k < nx && on[(size_t)j * nx + k]) ++k;
            r.push_back(Rect64(su(gx + i * g - e), su(gy + j * g - e), su(gx + k * g + e), su(gy + (j + 1) * g + e)).AsPath()); i = k;
        }
        return SimplifyPaths(uni(r), 0.7 * g * SC);
    }
    // How low the tip may go everywhere: what is printed, widened by the flat end, then by the cone.
    Field floor_of(const Field& d) const {
        Field f((size_t)nx * ny, NONE); int r = (int)std::ceil(c.tip / g); std::vector<std::pair<int, int>> disc;
        for (int b = -r; b <= r; ++b) for (int a = -r; a <= r; ++a) if (std::hypot(a, b) * g <= c.tip + 0.25 * g) disc.emplace_back(a, b);
        parallel_for(ny, [&](int j) {
            for (auto [a, b] : disc) { if (j + b < 0 || j + b >= ny) continue; const float* s = &d[(size_t)(j + b) * nx]; float* o = &f[(size_t)j * nx];
                for (int i = std::max(0, -a), e = std::min(nx, nx - a); i < e; ++i) o[i] = std::max(o[i], s[i + a]); } });
        // Two passes with 16 neighbours: distances at most 2.8 % too long, hence the slightly flatter cone.
        const float k = (float)(c.cone * g * 0.972), d1 = k, d2 = k * std::sqrt(2.f), d5 = k * std::sqrt(5.f);
        const int N[8][2] = {{-1, 0}, {0, -1}, {-1, -1}, {1, -1}, {-2, -1}, {2, -1}, {-1, -2}, {1, -2}}; const float D[8] = {d1, d1, d2, d2, d5, d5, d5, d5};
        for (int way = 1; way >= -1; way -= 2) for (int jj = 0; jj < ny; ++jj) for (int ii = 0; ii < nx; ++ii) {
            int j = way > 0 ? jj : ny - 1 - jj, i = way > 0 ? ii : nx - 1 - ii; float& v = f[(size_t)j * nx + i];
            for (int q = 0; q < 8; ++q) { int a = i + way * N[q][0], b = j + way * N[q][1]; if (a >= 0 && b >= 0 && a < nx && b < ny) v = std::max(v, f[(size_t)b * nx + a] - D[q]); }
        }
        return f;
    }

    // A surface higher than what the nozzle can reach is made in bands, each one as soon as the part is that high.
    void patch(const std::vector<uint32_t>& tri, const std::vector<float>& tan_, double top, bool refit, double grow) {
        const auto edges = border(tri); const Paths64 whole = higher(tri, edges, {-1e9})[0]; const double step = *std::max_element(h.begin(), h.end());
        double least = 1e300; for (auto k : tri) for (auto i : m.t[k]) least = std::min(least, m.v[i][2]);
        const double bottom = std::max(least, top_of(0) + h[0] / 2 + c.sheets * c.t), band_ = c.reach - c.sheets * c.t - step;      // the first layer stays flat
        if (band_ < std::min(1.0, top - bottom) || bottom > top - 0.05) { refused += area_mm2(whole); return; }
        const int n = (int)std::ceil((top - bottom) / band_ - 1e-6);
        std::vector<double> z; for (int i = 0; i <= n; ++i) z.push_back(bottom + (top - bottom) * i / n);
        const auto above = higher(tri, edges, z);
        if (bottom > least) refused += area_mm2(diff(whole, above[0]));
        for (int i = 0; i < n; ++i) {
            Paths64 area = i || bottom > least ? inter(whole, above[i]) : whole; if (i + 1 < n) area = diff(area, above[i + 1]);
            band(tri, tan_, edges, whole, area, z[i], z[i + 1], refit, grow);
        }
    }
    void band(const std::vector<uint32_t>& tri, const std::vector<float>& tan_, const std::vector<std::pair<uint32_t, uint32_t>>& edges, const Paths64& whole, Paths64 area, double low, double top, bool refit, double grow) {
        const int n = c.sheets, layers = (int)S.size(); const double t = c.t, all = area_mm2(area);
        int last = 0; while (last + 1 < layers && top_of(last) < top - 0.01) ++last;           // once this layer is done, nothing goes lower than the surface any more
        if (refit) {                                                 // compensations, volumes taken away
            Paths64 u; for (int i = std::max(0, last_under(low - n * t)); i <= last; ++i) append(u, S[i]);
            area = inter(offs(area, grow), uni(u));
        }
        area = tidy(area, 8); if (area.empty()) { refused += all; return; }

        const Rect64 b = GetBounds(area); const double margin = c.tip + c.reach / c.cone + 1;
        gx = mm((double)b.left) - margin; gy = mm((double)b.top) - margin; const double W = mm((double)b.Width()) + 2 * margin, H = mm((double)b.Height()) + 2 * margin;
        g = std::max(0.25, std::sqrt(W * H / 3e6)); nx = (int)(W / g) + 1; ny = (int)(H / g) + 1; const size_t N = (size_t)nx * ny;
        Field zp(N, NONE), zo(N, NONE), slope(N, 0.f); std::vector<char> mine(m.t.size(), 0); for (auto k : tri) mine[k] = 1;
        auto other = [&](size_t q, double lo, double hi, double mid) { zo[q] = std::max(zo[q], (float)(hi - lo > 1.8 * g ? hi : mid)); };
        for (size_t k = 0; k < m.t.size(); ++k) {
            const std::array<double, 3> v[3] = {m.v[m.t[k][0]], m.v[m.t[k][1]], m.v[m.t[k][2]]};
            if (mine[k]) draw(v, [&](size_t q, double, double, double mid) { if ((float)mid > zp[q]) zp[q] = (float)mid; slope[q] = std::max(slope[q], tan_[k]); });
            else draw(v, other);
        }
        // Squares of the patch that see the sky; the top edges of the walls below it are not obstacles.
        Mask sky(N, 0); const float eps = (float)(0.03 + 0.75 * g * c.slope); for (size_t q = 0; q < N; ++q) sky[q] = zp[q] > NONE / 2 && zo[q] <= zp[q] + eps;
        Field done(c.solo ? N : 0, 0.f); for (auto& a : around) for (size_t k = 0; k < a.mesh->t.size(); ++k) {
            std::array<double, 3> v[3]; for (int e = 0; e < 3; ++e) { v[e] = a.mesh->v[a.mesh->t[k][e]]; v[e][0] += a.dx; v[e][1] += a.dy; } draw(v, [&](size_t q, double lo, double hi, double mid) { other(q, lo, hi, mid); if (c.solo) done[q] = std::max(done[q], (float)hi); });
        }
        Field held(N, NONE);                                         // supports
        for (int i = 0; i <= last && i < (int)sup.base.size(); ++i) { Paths64 p = uni(sup.base[i], sup.iface[i]); if (p.empty()) continue;
            Mask on = squares(offs(p, g)); for (size_t q = 0; q < N; ++q) if (on[q]) held[q] = (float)top_of(i); }
        const Mask in = squares(whole);
        Field steep = slope;                                         // steepest slope under the flat end of the nozzle
        { int r = (int)std::ceil(c.tip / g); parallel_for(ny, [&](int j) { for (int i = 0; i < nx; ++i) { float s = 0;
              for (int d = -r; d <= r; ++d) for (int a = -r; a <= r; ++a) if (i + a >= 0 && j + d >= 0 && i + a < nx && j + d < ny && std::hypot(a, d) * g <= c.tip + 0.25 * g) s = std::max(s, slope[(size_t)(j + d) * nx + i + a]);
              steep[(size_t)j * nx + i] = s; } }); }

        // Sheets allowed on each square: something flat must hold them.
        Mask cap(N, 0); for (size_t q = 0; q < N; ++q) if (in[q] && sky[q]) cap[q] = (uint8_t)n;
        for (int k = n; k >= 1; --k) {
            std::vector<std::vector<uint32_t>> at(layers);
            for (size_t q = 0; q < N; ++q) if (cap[q] >= k) { int i = last_under(zp[q] - k * t); if (i < 1) { cap[q] = std::min<uint8_t>(cap[q], k - 1); } else at[i].push_back((uint32_t)q); }
            for (int i = 1; i < layers; ++i) if (!at[i].empty()) { Mask on = squares(S[i]); for (auto q : at[i]) if (!on[q]) cap[q] = std::min<uint8_t>(cap[q], k - 1); }
        }

        std::vector<Paths64> A(n); std::vector<Field> tip(n), under(n); bool calm = false; const float roof = (float)top_of(last), tol = (float)(0.25 * t);
        for (int round = 0; round < 60 && !calm; ++round) {
            tick(); calm = true;
            for (int k = 0; k < n; ++k) {
                Mask no(N, 0); bool any = false; for (size_t q = 0; q < N; ++q) if (in[q] && cap[q] <= k) { no[q] = 1; any = true; }
                A[k] = tidy(any ? diff(area, shape_of(no)) : area, k ? 4 : 8); if (k) A[k] = inter(A[k], A[k - 1]);
            }
            if (A[0].empty()) break;
            Mask count(N, 0); std::vector<Mask> on(n); for (int k = 0; k < n; ++k) { on[k] = squares(A[k]); for (size_t q = 0; q < N; ++q) count[q] += on[k][q]; }
            Field d(N, 0.f);                                          // height of what is printed
            for (size_t q = 0; q < N; ++q) {
                float z = 0; if (in[q] && sky[q]) z = stair(zp[q] - count[q] * t); else if (zo[q] > NONE / 2 && !(sky[q])) z = stair(std::max(zo[q], zp[q]));
                else if (zo[q] > zp[q] + eps) z = stair(zo[q]);
                d[q] = std::min(roof, std::max(z, held[q])); if (c.solo) d[q] = std::max(d[q], done[q]);
            }
            for (int k = n; k-- > 0;) {
                Field f = floor_of(d); under[k] = d; tip[k].assign(N, NONE);
                for (size_t q = 0; q < N; ++q) if (on[k][q]) {
                    float want = (float)(zp[q] - k * t), z = std::max(want, f[q] - tol);
                    if (z - want > c.tip * steep[q] + 0.6 * t || !sky[q]) { cap[q] = std::min<uint8_t>(cap[q], (uint8_t)k); calm = false; z = want; }
                    tip[k][q] = z;
                }
                for (size_t q = 0; q < N; ++q) if (on[k][q]) d[q] = tip[k][q];
            }
        }
        double sloped = 0; if (calm && !A[0].empty()) { Mask on = squares(A[0]); for (size_t q = 0; q < N; ++q) if (on[q] && slope[q] > 0.02f) sloped += g * g; }
        if (sloped < MIN / 2) { refused += all; return; }
        refused += std::max(0.0, all - area_mm2(A[0]));

        // The flat layers stop under the sheets.
        std::vector<double> cuts; std::vector<std::pair<int, int>> what;
        for (int i = 1; i <= last; ++i) for (int k = 0; k < n; ++k) if (!A[k].empty() && middle(i) + (k + 1) * t > low - 0.01) { cuts.push_back(middle(i) + (k + 1) * t); what.emplace_back(i, k); }
        std::vector<size_t> rank(cuts.size()); for (size_t q = 0; q < rank.size(); ++q) rank[q] = q;
        std::sort(rank.begin(), rank.end(), [&](size_t a, size_t d) { return cuts[a] < cuts[d]; });
        std::vector<double> zs; for (auto q : rank) zs.push_back(cuts[q]);
        auto sec = higher(tri, edges, zs); if (grow > 0) for (auto& p : sec) p = offs(p, grow); std::vector<Paths64> gone(layers);
        for (size_t q = 0; q < rank.size(); ++q) { auto [i, k] = what[rank[q]]; append(gone[i], diff(A[k], sec[q])); }
        int first = last + 1; for (int i = last; i > 0; --i) if (!gone[i].empty()) { first = i; away[i] = uni(away[i], uni(gone[i])); }
        for (int i = std::max(0, first - 1); i <= last; ++i) hidden[i] = uni(hidden[i], A[0]);

        Curved out; out.layer = last; out.area = area_mm2(A[0]); PatchHeights surface(m, tri);
        const double ang = along(zp, squares(A[0]));
        for (int k = n; k-- > 0;) { Mask on = squares(A[k]); sheet(out.paths, A[k], k, ang + 90 * (k % 2), surface, tip[k], under[k], zp, on); }
        if (!out.paths.empty()) parts.push_back(std::move(out));
    }
    Paths64 tidy(const Paths64& p, double least) const { return drop_small(opening(p, 0.75 * w), least); }

    // Direction of the slope when the patch has one, usual angle of the infill otherwise.
    double along(const Field& z, const Mask& on) const {
        double xx = 0, yy = 0, xy = 0;
        for (int j = 1; j + 1 < ny; ++j) for (int i = 1; i + 1 < nx; ++i) { size_t q = (size_t)j * nx + i; if (!on[q] || !on[q - 1] || !on[q + 1] || !on[q - nx] || !on[q + nx]) continue;
            double a = z[q + 1] - z[q - 1], b = z[q + nx] - z[q - nx]; xx += a * a; yy += b * b; xy += a * b; }
        double sum = xx + yy, dif = std::hypot(xx - yy, 2 * xy); if (sum <= 0 || dif < 0.3 * sum) return infill_angle;
        return 0.5 * std::atan2(2 * xy, xx - yy) * 180 / PI_;
    }
    void sheet(std::vector<CurvePath>& out, const Paths64& region, int k, double angle, const PatchHeights& s, const Field& tip, const Field& under, const Field& zp, const Mask& on) const {
        const double t = c.t, sp = w - t * (1 - PI_ / 4);
        auto mean = [&](double x, double y, const std::function<double(size_t)>& of) {          // between the middles of the squares of this sheet
            double fx = (x - gx) / g - 0.5, fy = (y - gy) / g - 0.5; int i = (int)std::floor(fx), j = (int)std::floor(fy); double sum = 0, all = 0;
            for (int r = 0; r < 3 && all <= 1e-6; ++r) for (int b = -r; b <= 1 + r; ++b) for (int a = -r; a <= 1 + r; ++a) {
                if (i + a < 0 || j + b < 0 || i + a >= nx || j + b >= ny) continue; size_t q = (size_t)(j + b) * nx + i + a; if (!on[q]) continue;
                double u = std::max(r ? 0.01 : 0.0, 1 - std::abs(fx - i - a)) * std::max(r ? 0.01 : 0.0, 1 - std::abs(fy - j - b)); sum += u * of(q); all += u; }
            return all > 1e-6 ? sum / all : 0.0; };
        auto smooth = [&](size_t q) { double u = 0; int e = 0; int i = (int)(q % nx), j = (int)(q / nx);
            for (int b = -1; b <= 1; ++b) for (int a = -1; a <= 1; ++a) if (i + a >= 0 && j + b >= 0 && i + a < nx && j + b < ny) { size_t o = (size_t)(j + b) * nx + i + a; if (on[o]) { u += tip[o] - under[o]; ++e; } }
            return e ? u / e : t; };
        Field gaps((size_t)nx * ny, (float)t); parallel_for(ny, [&](int j) { for (int i = 0; i < nx; ++i) { size_t q = (size_t)j * nx + i; if (on[q]) gaps[q] = (float)smooth(q); } });
        auto add = [&](const Path64& p, double per, bool edge, bool loop) {
            CurvePath r; r.w = w; r.per = per; r.edge = edge; r.loop = loop; r.sheet = k; std::vector<Pt> pts; size_t n = p.size(); if (n < 2) return;
            for (size_t i = 0; i + (loop ? 0 : 1) < n; ++i) { const Pt &a = p[i], &b = p[(i + 1) % n]; int parts_ = std::max(1, (int)std::ceil(dist(a, b) / (0.3 * SC)));
                for (int q = 0; q < parts_; ++q) pts.push_back(Pt((int64_t)(a.x + double(b.x - a.x) * q / parts_), (int64_t)(a.y + double(b.y - a.y) * q / parts_))); }
            pts.push_back(loop ? p[0] : p[n - 1]);
            std::vector<double> z, gap; for (auto& q : pts) { double x = mm((double)q.x), y = mm((double)q.y);
                z.push_back(s.at(x, y) - k * t + mean(x, y, [&](size_t e) { return (double)tip[e] - (zp[e] - k * t); })); gap.push_back(std::clamp(mean(x, y, [&](size_t e) { return (double)gaps[e]; }), 0.3 * t, 1.7 * t)); }
            // Keeps only the points that change the way, the height or the flow.
            auto keep = [&](size_t i) { r.p.push_back(pts[i]); r.z.push_back((float)z[i]); r.gap.push_back((float)gap[i]); }; keep(0);
            for (size_t i = 0; i + 1 < pts.size();) {
                size_t j = i + 1;
                for (; j + 1 < pts.size() && j - i < 40; ++j) { double l = std::max(1.0, dist(pts[i], pts[j + 1])); bool ok = true;
                    for (size_t q = i + 1; q <= j && ok; ++q) { double u = dist(pts[i], pts[q]) / l, off = std::abs(double(pts[j + 1].x - pts[i].x) * double(pts[q].y - pts[i].y) - double(pts[j + 1].y - pts[i].y) * double(pts[q].x - pts[i].x)) / l;
                        ok = off < 0.005 * SC && std::abs(z[i] + u * (z[j + 1] - z[i]) - z[q]) < 0.004 && std::abs(gap[i] + u * (gap[j + 1] - gap[i]) - gap[q]) < 0.1 * t; }
                    if (!ok) break; }
                keep(j); i = j;
            }
            if (!loop && r.z.back() < r.z.front() - 0.01f) { std::reverse(r.p.begin(), r.p.end()); std::reverse(r.z.begin(), r.z.end()); std::reverse(r.gap.begin(), r.gap.end()); }
            out.push_back(std::move(r)); };
        for (auto& one : islands(region)) {
            Paths64 line = offs(one, -w / 2); const double body = (w - t) * t + PI_ * t * t / 4;
            for (auto& p : line) add(p, body / t, k == 0, true);
            double used = sp; for (auto& p : fill_lines(offs(line, -sp + overlap * sp), angle, sp, 0, true, true, &used)) add(p, used, false, false);
        }
    }
};

// Last look at the finished toolpath: does the cone of the nozzle meet something that is already printed?
// moves: 13 values each, see csl_moves. Returns the deepest meeting, 0 when there is none. slope: steepest one that is printed, `slack`: play on top
// of what the flat end scrapes on that slope.
inline double cone_hits(const std::vector<float>& mv, int travel, double bx, double by, double tip, double cone, double reach, double slope, double play, long* worst = nullptr) {
    const double C = std::max(0.25, std::max(bx, by) / 1500), far_ = tip + reach / cone, slack = (tip + C) * slope + play; const int nx = (int)(bx / C) + 2, ny = (int)(by / C) + 2, r = (int)std::ceil(far_ / C);
    struct Near { int a, b; float clear; }; std::vector<Near> disc;
    for (int b = -r; b <= r; ++b) for (int a = -r; a <= r; ++a) { double d = std::hypot(a, b) * C; if (d <= far_ + C) disc.push_back({a, b, (float)(std::max(0.0, d - tip - 0.7 * C) * cone + slack)}); }
    std::sort(disc.begin(), disc.end(), [](auto& p, auto& q) { return p.clear < q.clear; });
    std::vector<float> top((size_t)nx * ny, 0.f); double deep = 0, peak = 0;
    for (size_t k = 0; k * 13 < mv.size(); ++k) {
        const float* v = &mv[k * 13]; const double dx = v[3] - v[0], dy = v[4] - v[1], dz = v[5] - v[2]; const int steps = std::max(1, (int)std::ceil(std::hypot(dx, dy) / C));
        if (k && std::min(v[2], v[5]) < peak - slack) for (int s = 0; s <= steps; ++s) {
            const double t = double(s) / steps, z = v[2] + t * dz, room = peak - z; if (room <= slack) continue;
            const int i = (int)((v[0] + t * dx) / C), j = (int)((v[1] + t * dy) / C);
            for (auto& n : disc) { if (n.clear >= room) break; int a = i + n.a, b = j + n.b; if (a < 0 || b < 0 || a >= nx || b >= ny) continue;
                double hit = top[(size_t)b * nx + a] - z - n.clear; if (hit > deep) { deep = hit; if (worst) *worst = (long)k; } }
        }
        if ((int)v[9] < travel) { const double e = v[6] / 2; peak = std::max<double>({peak, v[2], v[5]});
            for (int s = 0; s <= steps; ++s) { const double t = double(s) / steps, x = v[0] + t * dx, y = v[1] + t * dy; const float z = (float)(v[2] + t * dz);
                for (int j = std::max(0, (int)std::ceil((y - e) / C - 0.5)); j <= std::min(ny - 1, (int)std::floor((y + e) / C - 0.5)); ++j) for (int i = std::max(0, (int)std::ceil((x - e) / C - 0.5)); i <= std::min(nx - 1, (int)std::floor((x + e) / C - 0.5)); ++i) { float& q = top[(size_t)j * nx + i]; q = std::max(q, z); } } }
    }
    return deep;
}
}  // namespace csl
