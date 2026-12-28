// Several filaments in one object: regions of the assembled or painted parts, order of the filaments.
#pragma once
#include <limits>
#include <map>
#include "geom.h"
#include "mesh.h"
#include "support.h"

namespace csl {
struct ColorDab { int slot; double x, y, z, r, nx, ny, nz; };        // touch of the color brush, with the normal under it
struct FaceTri { int slot; std::array<std::array<double, 3>, 3> p; double nz, lo, hi; };
struct Band { double z0, z1; int slot; };
struct Colors {
    std::vector<std::pair<int, Mesh>> bodies; std::vector<ColorDab> dabs; std::vector<FaceTri> faces; std::vector<Band> bands;
    bool any() const { return !(bodies.empty() && dabs.empty() && faces.empty() && bands.empty()); }
    void add_face(int slot, const float* q) {
        FaceTri f; f.slot = slot; f.lo = 1e300; f.hi = -1e300;
        for (int k = 0; k < 3; ++k) for (int a = 0; a < 3; ++a) { f.p[k][a] = q[k * 3 + a]; if (a == 2) { f.lo = std::min(f.lo, f.p[k][2]); f.hi = std::max(f.hi, f.p[k][2]); } }
        double ux = f.p[1][0] - f.p[0][0], uy = f.p[1][1] - f.p[0][1], uz = f.p[1][2] - f.p[0][2];
        double vx = f.p[2][0] - f.p[0][0], vy = f.p[2][1] - f.p[0][1], vz = f.p[2][2] - f.p[0][2];
        double nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx, l = std::sqrt(nx * nx + ny * ny + nz * nz);
        if (l <= 0) return;
        f.nz = nz / l; faces.push_back(f);
    }
};
using Regions = std::vector<std::pair<int, Paths64>>;

inline void put_region(Regions& r, int slot, Paths64 a) {
    if (a.empty()) return;
    for (auto& [s, p] : r) if (s == slot) { p = uni(p, a); return; }
    r.emplace_back(slot, std::move(a));
}
inline void clean_regions(Regions& r) { r.erase(std::remove_if(r.begin(), r.end(), [](auto& q) { return area_mm2(q.second) < 1e-3; }), r.end()); }

// Splits every section of an object between the filaments. Later bodies win over earlier ones,
// then come the height bands, the painted faces and the brush, in this order.
class Colorist {
    const Colors& C; const std::vector<Paths64>& S; const std::vector<double>&zs, &h;
    const int base; int mix = -1, mix_own = 1, mix_other = 1; const double line, depth, shell_up, shell_down;
    std::vector<std::vector<Paths64>> body; std::vector<std::vector<uint32_t>> near_;
    static constexpr int BASE = -1;

    Paths64 cover(int i, int dir, double shell) const {              // what stays hidden under (or above) the shell
        Paths64 r; double t = 0; int n = (int)S.size();
        for (int k = 1; k == 1 || t + 1e-6 < shell; ++k) {
            int j = i + dir * k; if (j < 0 || j >= n || S[j].empty()) return {};
            r = k == 1 ? S[j] : inter(r, S[j]); if (r.empty()) return {};
            t += h[j];
        }
        return r;
    }
    // Shadow of a painted triangle between two heights.
    static Path64 shadow(const FaceTri& f, double z0, double z1) {
        std::vector<std::array<double, 3>> p(f.p.begin(), f.p.end());
        for (int side = 0; side < 2; ++side) {
            double z = side ? z1 : z0; std::vector<std::array<double, 3>> q;
            auto in = [&](const std::array<double, 3>& a) { return side ? a[2] <= z + 1e-9 : a[2] >= z - 1e-9; };
            for (size_t k = 0; k < p.size(); ++k) {
                auto &a = p[k], &b = p[(k + 1) % p.size()];
                if (in(a)) q.push_back(a);
                if (in(a) != in(b)) { double t = (z - a[2]) / (b[2] - a[2]); q.push_back({a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]), z}); }
            }
            p = std::move(q); if (p.size() < 3) return {};
        }
        Path64 o; for (auto& a : p) o.emplace_back(su(a[0]), su(a[1]));
        if (Area(o) < 0) std::reverse(o.begin(), o.end());
        return o;
    }
    // Painted zones of the horizontal and gently sloping surfaces, seen from above or from below.
    Regions flat(int i, double reach, bool up) const {
        Regions r; double z0 = up ? zs[i] - 1e-4 : zs[i] - reach, z1 = up ? zs[i] + reach : zs[i] + 1e-4;
        std::map<int, Paths64> f;
        for (uint32_t k : near_[i]) { const FaceTri& t = C.faces[k];
            if ((up ? t.nz : -t.nz) < 0.17 || t.hi < z0 || t.lo > z1) continue;
            Path64 p = shadow(t, z0, z1); if (p.size() > 2) f[t.slot].push_back(std::move(p)); }
        for (auto& [s, p] : f) put_region(r, s, offs(uni(p), 0.02));
        size_t k = 0;
        while (k < C.dabs.size()) {                                  // the last touch wins
            int s = C.dabs[k].slot; Paths64 a;
            for (; k < C.dabs.size() && C.dabs[k].slot == s; ++k) { const ColorDab& d = C.dabs[k];
                if ((up ? d.nz : -d.nz) < -0.2) continue;
                double dz = d.z < z0 ? z0 - d.z : d.z > z1 ? d.z - z1 : 0, q = d.r * d.r - dz * dz;
                if (q > 1e-4) a.push_back(circle(Pt(su(d.x), su(d.y)), std::sqrt(q), 32)); }
            if (a.empty()) continue;
            a = uni(a); for (auto& [o, p] : r) if (o != s) p = diff(p, a);
            put_region(r, s, a);
        }
        clean_regions(r); return r;
    }
    // Painted pieces of the outline; `closed` for the loops of a single color.
    void outline(int i, std::map<int, Paths64>& open, std::map<int, Paths64>& closed) const {
        std::vector<const ColorDab*> D; for (auto& d : C.dabs) if (std::abs(zs[i] - d.z) < d.r) D.push_back(&d);
        struct Seg { Pt a, b; int slot; }; std::vector<Seg> segs; std::unordered_multimap<int64_t, int> cell;
        const double cs = 0.5 * SC; auto key = [&](int64_t x, int64_t y) { return x * 1000003 + y; };
        auto at = [&](double v) { return (int64_t)std::floor(v / cs); };
        for (uint32_t k : near_[i]) { const FaceTri& t = C.faces[k];
            if (t.lo > zs[i] || t.hi <= zs[i]) continue;
            Pt q[2]; int n = 0;
            for (int e = 0; e < 3 && n < 2; ++e) { auto &a = t.p[e], &b = t.p[(e + 1) % 3]; if ((a[2] > zs[i]) == (b[2] > zs[i])) continue;
                double s = (zs[i] - a[2]) / (b[2] - a[2]); q[n++] = Pt(su(a[0] + s * (b[0] - a[0])), su(a[1] + s * (b[1] - a[1]))); }
            if (n < 2) continue;
            int m = std::max(1, (int)std::ceil(dist(q[0], q[1]) / (0.4 * SC))); int64_t last = INT64_MIN;
            for (int j = 0; j <= m; ++j) { int64_t c = key(at(q[0].x + double(q[1].x - q[0].x) * j / m), at(q[0].y + double(q[1].y - q[0].y) * j / m)); if (c != last) cell.emplace(c, (int)segs.size()); last = c; }
            segs.push_back({q[0], q[1], t.slot});
        }
        auto color = [&](const Pt& m, double nx, double ny) {
            for (size_t k = D.size(); k-- > 0;) { const ColorDab& d = *D[k]; double x = mm((double)m.x) - d.x, y = mm((double)m.y) - d.y, z = zs[i] - d.z;
                if (x * x + y * y + z * z < d.r * d.r && nx * d.nx + ny * d.ny > -0.2) return d.slot; }
            if (segs.empty()) return BASE;
            int best = BASE; double bd = 0.03 * SC; int64_t cx = at((double)m.x), cy = at((double)m.y);
            for (int64_t a = cx - 1; a <= cx + 1; ++a) for (int64_t b = cy - 1; b <= cy + 1; ++b) { auto r = cell.equal_range(key(a, b));
                for (auto it = r.first; it != r.second; ++it) { auto& s = segs[it->second]; double dx = double(s.b.x - s.a.x), dy = double(s.b.y - s.a.y), l2 = dx * dx + dy * dy;
                    double t = l2 > 0 ? std::clamp((double(m.x - s.a.x) * dx + double(m.y - s.a.y) * dy) / l2, 0.0, 1.0) : 0;
                    double q = std::hypot(s.a.x + t * dx - m.x, s.a.y + t * dy - m.y); if (q < bd) { bd = q; best = s.slot; } } }
            return best;
        };
        for (auto& p : S[i]) {
            Path64 q; std::vector<int> c; size_t n = p.size();
            for (size_t k = 0; k < n; ++k) { const Pt &a = p[k], &b = p[(k + 1) % n]; double l = dist(a, b); if (l < 1) continue;
                int m = std::max(1, (int)std::ceil(l / (0.2 * SC)));
                for (int j = 0; j < m; ++j) { auto on = [&](double t) { return Pt((int64_t)(a.x + (b.x - a.x) * t), (int64_t)(a.y + (b.y - a.y) * t)); };
                    q.push_back(on(double(j) / m)); c.push_back(color(on((j + 0.5) / m), (b.y - a.y) / l, -(b.x - a.x) / l)); } }
            size_t m = q.size(); if (m < 3) continue;
            size_t s = 0; while (s < m && c[s] == c[(s + m - 1) % m]) ++s;
            if (s == m) { closed[c[0]].push_back(q); continue; }
            for (size_t k = 0; k < m;) { size_t j = k; Path64 run; while (j < m && c[(s + j) % m] == c[(s + k) % m]) run.push_back(q[(s + j++) % m]);
                run.push_back(q[(s + j) % m]); open[c[(s + k) % m]].push_back(SimplifyPath(run, 0.002 * SC, false)); k = j; }
        }
    }
public:
    // Pieces too narrow to be printed go to the neighbour they touch most.
    static void tidy(Regions& r, double half) {
        for (size_t k = 0; k < r.size(); ++k) {
            Paths64 scrap = diff(r[k].second, offs(opening(r[k].second, half), 0.01));
            for (auto& isl : islands(scrap)) {
                if (area_mm2(isl) < 1e-3) continue;
                Paths64 wide = offs(isl, 0.03); double best = 0; size_t to = k;
                for (size_t j = 0; j < r.size(); ++j) if (j != k) { double a = area_mm2(inter(wide, r[j].second)); if (a > best) { best = a; to = j; } }
                if (to == k) continue;
                r[to].second = offs(offs(uni(r[to].second, isl), 0.002), -0.002); r[k].second = diff(r[k].second, isl);
            }
        }
        clean_regions(r);
    }
    Colorist(const Colors& c, const std::vector<Paths64>& s, const std::vector<double>& zs_, const std::vector<double>& h_, int base_, double line_, double depth_, double up, double down)
        : C(c), S(s), zs(zs_), h(h_), base(base_), line(line_), depth(std::max(depth_, line_)), shell_up(up), shell_down(down) {
        std::atomic<int> ignore{0}; for (auto& b : C.bodies) body.push_back(b.second.slice(zs, ignore, [] {}));
        near_.resize(zs.size());
        for (uint32_t k = 0; k < C.faces.size(); ++k) { auto& f = C.faces[k];
            for (size_t i = std::lower_bound(zs.begin(), zs.end(), f.lo - shell_up - 1.5) - zs.begin(); i < zs.size() && zs[i] < f.hi + shell_down + 1.5; ++i) near_[i].push_back(k); }
    }
    void blend(int slot, int own, int other) { mix = slot; mix_own = std::max(1, own); mix_other = std::max(1, other); }      // extras/mix_filaments
    Regions layer(int i) const {
        Regions P; const Paths64& A = S[i]; if (A.empty()) return P;
        Paths64 rest = A;
        for (size_t b = body.size(); b-- > 0;) { Paths64 a = inter(body[b][i], rest); if (a.empty()) continue; put_region(P, C.bodies[b].first, a); rest = diff(rest, a); }
        put_region(P, base, body.empty() ? rest : opening(rest, 0.005));
        if (mix >= 0 && mix != base && i % (mix_own + mix_other) >= mix_own) for (size_t k = 0; k < P.size(); ++k) if (P[k].first == base) { Paths64 a = std::move(P[k].second); P.erase(P.begin() + k); put_region(P, mix, std::move(a)); break; }
        for (auto& b : C.bands) if (zs[i] >= b.z0 && zs[i] < b.z1) P = {{b.slot, A}};
        bool brush = !near_[i].empty(); double far_ = std::max(shell_up, shell_down) + 1.5;
        for (auto& d : C.dabs) brush |= std::abs(zs[i] - d.z) < d.r + far_;
        if (brush) paint(i, P);
        clean_regions(P);
        if (P.size() > 1) tidy(P, 0.42 * line);
        return P;
    }
private:
    void paint(int i, Regions& P) const {
        const Paths64& A = S[i]; int n = (int)S.size(); Regions got; Paths64 free_ = A;
        auto take = [&](int s, const Paths64& zone) { Paths64 a = inter(zone, free_); if (a.empty()) return; free_ = diff(free_, a); put_region(got, s, std::move(a)); };
        double hn = i + 1 < n ? zs[i + 1] - zs[i] : h[i], hp = i > 0 ? zs[i] - zs[i - 1] : h[i];
        // Surface seen directly: painted up to its edge.
        for (int up = 1; up >= 0; --up) {
            Regions f = flat(i, up ? hn : hp, up); if (f.empty()) continue;
            int j = up ? i + 1 : i - 1; Paths64 seen = j < 0 || j >= n ? A : opening(diff(A, S[j]), 0.01);
            if (!seen.empty()) for (auto& [s, z] : f) take(s, inter(z, seen));
        }
        std::map<int, Paths64> open, closed; outline(i, open, closed);
        bool side = false; for (auto* m : {&open, &closed}) for (auto& [s, p] : *m) side |= s != BASE;
        Regions deep[2]; bool any = false;
        for (int up = 0; up < 2; ++up) { Regions f = flat(i, up ? std::max(shell_up, hn) : std::max(shell_down, hp), up); if (f.empty()) continue;
            Paths64 hid = cover(i, up ? 1 : -1, up ? shell_up : shell_down), seen = hid.empty() ? A : opening(diff(A, hid), 0.01);
            for (auto& [s, z] : f) { Paths64 a = inter(z, seen); if (!a.empty()) { deep[up].emplace_back(s, a); any = true; } } }
        // The colors of the outline grow inwards together, so that they share a thin wall.
        auto grow = [&](double r) {
            for (auto& [s, p] : closed) take(s, InflatePaths(p, r * SC, JoinType::Miter, EndType::Joined, 2.0, 0.01 * SC));
            for (auto& [s, p] : open) take(s, InflatePaths(p, r * SC, JoinType::Miter, EndType::Butt, 2.0, 0.01 * SC)); };
        // Small steps over the first line: a corner between two colors is shared along its diagonal.
        if (side || any) for (int k = 1; k <= 4; ++k) grow(line * k / 4);
        for (int up = 1; up >= 0; --up) for (auto& [s, z] : deep[up]) take(s, z);
        if (side) for (double r = line + 0.2; ; r += 0.2) { grow(std::min(r, depth)); if (r >= depth || free_.empty()) break; }
        for (auto& [s, a] : got) if (s != BASE) { for (auto& [o, p] : P) if (o != s) p = diff(p, a); put_region(P, s, a); }
    }
};

// Regions of a section whose outline moved (XY compensation, first layer).
inline void refit(Regions& r, const Paths64& to, double moved) {
    Paths64 left = to;
    for (auto& [s, a] : r) { a = inter(a, left); left = diff(left, a); }
    if (moved > 0) for (auto& [s, a] : r) { Paths64 g = inter(offs(a, moved + 0.01), left); if (g.empty()) continue; a = offs(offs(uni(a, g), 0.002), -0.002); left = diff(left, g); }
    clean_regions(r);
}

// Order of the filaments: cheapest way through the filaments of every layer.
class Route {
    int n; const std::vector<double>& cost;                          // n x n
    static constexpr double INF = 1e300;
    struct Table { std::vector<int> set; std::vector<double> d; std::vector<int8_t> from; std::vector<int> greedy; };
    std::map<std::pair<uint32_t, int>, Table> memo;
    double c(int a, int b) const { return a == b ? 0 : cost[a * n + b]; }
    const Table& table(uint32_t mask, int start) {
        auto [it, fresh] = memo.try_emplace({mask, start}); Table& T = it->second; if (!fresh) return T;
        for (int k = 0; k < n; ++k) if (mask >> k & 1) T.set.push_back(k);
        int m = (int)T.set.size(); bool in = mask >> start & 1;
        if (m > 10) {                                                // many filaments: closest next one
            std::vector<int> left = T.set; int at = start; if (in) { T.greedy.push_back(start); left.erase(std::find(left.begin(), left.end(), start)); }
            while (!left.empty()) { auto b = std::min_element(left.begin(), left.end(), [&](int x, int y) { return c(at, x) < c(at, y); }); at = *b; T.greedy.push_back(at); left.erase(b); }
            return T;
        }
        T.d.assign((size_t)m << m, INF); T.from.assign((size_t)m << m, -1);
        for (int k = 0; k < m; ++k) if (!in || T.set[k] == start) T.d[((size_t)1 << k) * m + k] = c(start, T.set[k]);
        for (size_t s = 1; s < (size_t)1 << m; ++s) for (int k = 0; k < m; ++k) { double d = T.d[s * m + k]; if (d >= INF) continue;
            for (int j = 0; j < m; ++j) if (!(s >> j & 1)) { size_t q = (s | (size_t)1 << j) * m + j; double e = d + c(T.set[k], T.set[j]); if (e < T.d[q]) { T.d[q] = e; T.from[q] = (int8_t)k; } } }
        return T;
    }
    double through(uint32_t mask, int start, int end) {
        const Table& T = table(mask, start);
        if (!T.greedy.empty()) { if (T.greedy.back() != end) return INF; double d = 0; int at = start; for (int k : T.greedy) { d += c(at, k); at = k; } return d; }
        int m = (int)T.set.size(); for (int k = 0; k < m; ++k) if (T.set[k] == end) return T.d[(((size_t)1 << m) - 1) * m + k];
        return INF;
    }
    std::vector<int> order(uint32_t mask, int start, int end) {
        const Table& T = table(mask, start); if (!T.greedy.empty()) return T.greedy;
        int m = (int)T.set.size(), k = 0; while (T.set[k] != end) ++k;
        std::vector<int> o; size_t s = ((size_t)1 << m) - 1;
        while (k >= 0) { o.push_back(T.set[k]); int f = T.from[s * m + k]; s &= ~((size_t)1 << k); k = f; }
        std::reverse(o.begin(), o.end()); return o;
    }
public:
    Route(int n_, const std::vector<double>& cost_) : n(n_), cost(cost_) {}
    // One order per layer. `loop`: the next part starts again with the first filament.
    std::vector<std::vector<int>> solve(const std::vector<uint32_t>& use, bool loop) {
        size_t L = use.size(), f = 0; while (f < L && !use[f]) ++f;
        std::vector<std::vector<int>> out(L); if (f == L) return out;
        double best = INF; std::vector<int> ends, starts;
        for (int s = 0; s < n; ++s) { if (!(use[f] >> s & 1)) continue;
            std::vector<double> d(n, INF); std::vector<std::vector<int8_t>> back(L);
            for (int e = 0; e < n; ++e) if (use[f] >> e & 1) d[e] = through(use[f], s, e);
            for (size_t i = f + 1; i < L; ++i) { if (!use[i]) continue;
                std::vector<double> q(n, INF); back[i].assign(n, -1);
                for (int p = 0; p < n; ++p) if (d[p] < INF) for (int e = 0; e < n; ++e) if (use[i] >> e & 1) { double t = through(use[i], p, e); if (t < INF && d[p] + t < q[e]) { q[e] = d[p] + t; back[i][e] = (int8_t)p; } }
                d = std::move(q); }
            for (int e = 0; e < n; ++e) if (d[e] < INF) { double t = d[e] + (loop ? c(e, s) : 0); if (t >= best) continue;
                best = t; ends.assign(L, -1); starts.assign(L, -1); int at = e;
                for (size_t i = L; i-- > f;) if (use[i]) { ends[i] = at; starts[i] = i == f ? s : back[i][at]; at = starts[i]; } }
        }
        for (size_t i = f; i < L; ++i) if (use[i]) out[i] = order(use[i], starts[i], ends[i]);
        return out;
    }
};
}  // namespace csl
