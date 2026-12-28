// Fewer triangles for the same shape (extras/simplify): the edges whose loss moves the surface the least go first.
// Every point keeps the planes of the triangles that it has replaced, weighted by their areas, and the original points
// themselves: none of them may end farther than the tolerance from the triangles that take their place.
#pragma once
#include <queue>
#include "mesh.h"

namespace csl {
class Simplifier {
    using P = std::array<double, 3>;
    struct Quad { double a[10] = {}, w = 0;                           // symmetric 4 x 4: xx xy xz xd yy yz yd zz zd dd, weight
        void plane(const P& n, double d, double s) { const double q[4] = {n[0], n[1], n[2], d}; int k = 0; for (int i = 0; i < 4; ++i) for (int j = i; j < 4; ++j) a[k++] += s * q[i] * q[j]; w += s; }
        Quad operator+(const Quad& o) const { Quad r; for (int k = 0; k < 10; ++k) r.a[k] = a[k] + o.a[k]; r.w = w + o.w; return r; }
        double at(const P& p) const { const double x = p[0], y = p[1], z = p[2];
            return a[0] * x * x + 2 * a[1] * x * y + 2 * a[2] * x * z + 2 * a[3] * x + a[4] * y * y + 2 * a[5] * y * z + 2 * a[6] * y + a[7] * z * z + 2 * a[8] * z + a[9]; }
        bool best(P& p) const {                                       // lowest point, when it is a real one
            const double A = a[0], B = a[1], C = a[2], D = a[4], E = a[5], F = a[7], x = -a[3], y = -a[6], z = -a[8];
            const double c0 = D * F - E * E, c1 = C * E - B * F, c2 = B * E - C * D, det = A * c0 + B * c1 + C * c2; const double size = A + D + F;
            if (std::abs(det) < 1e-5 * size * size * size) return false;
            p = {(x * c0 + y * c1 + z * c2) / det, (x * c1 + y * (A * F - C * C) + z * (B * C - A * E)) / det, (x * c2 + y * (B * C - A * E) + z * (A * D - B * B)) / det}; return true; }
    };
    struct Move { double cost; uint32_t a, b, age; P to; bool operator<(const Move& o) const { return cost > o.cost; } };
    std::vector<P> v; std::vector<std::array<uint32_t, 3>> t; std::vector<std::vector<uint32_t>> of; std::vector<Quad> q; std::vector<uint32_t> age; std::vector<char> dead, fixed; std::vector<std::vector<P>> was; std::priority_queue<Move> todo;
    double most; const P origin;

    static P sub(const P& a, const P& b) { return {a[0] - b[0], a[1] - b[1], a[2] - b[2]}; }
    static P cross(const P& a, const P& b) { return {a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]}; }
    static double dot(const P& a, const P& b) { return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; }
    P normal(const P& a, const P& b, const P& c) const { return cross(sub(b, a), sub(c, a)); }
    void around(uint32_t a, std::vector<uint32_t>& out) const { out.clear(); for (uint32_t f : of[a]) for (uint32_t k : t[f]) if (k != a) out.push_back(k); std::sort(out.begin(), out.end()); out.erase(std::unique(out.begin(), out.end()), out.end()); }
    void propose(uint32_t a, uint32_t b) {
        if (fixed[a] || fixed[b]) return;
        const Quad s = q[a] + q[b]; Move m{1e300, a, b, age[a] + age[b], {}}; P p;
        auto look = [&](const P& c) { double e = std::max(0.0, s.at(c)) / std::max(s.w, 1e-30); if (e < m.cost) { m.cost = e; m.to = c; } };
        if (s.best(p) && dot(sub(p, v[a]), sub(p, v[a])) < 4 * dot(sub(v[a], v[b]), sub(v[a], v[b]))) look(p);
        else { look(v[a]); look(v[b]); look({(v[a][0] + v[b][0]) / 2, (v[a][1] + v[b][1]) / 2, (v[a][2] + v[b][2]) / 2}); }
        if (m.cost <= most) { m.cost += 1e-9 * dot(sub(v[a], v[b]), sub(v[a], v[b])); todo.push(m); }       // flat areas: the shortest edges first
    }
    // The triangles that stay must not turn over nor become needles.
    bool clean(uint32_t a, uint32_t b, const P& to) const {
        for (uint32_t f : of[a]) {
            auto& k = t[f]; if (k[0] == b || k[1] == b || k[2] == b) continue;
            P c[3], d[3]; for (int i = 0; i < 3; ++i) { c[i] = v[k[i]]; d[i] = k[i] == a ? to : c[i]; }
            const P m = normal(c[0], c[1], c[2]), n = normal(d[0], d[1], d[2]); const double lm = std::sqrt(dot(m, m)), ln = std::sqrt(dot(n, n));
            double longest = 0; for (int i = 0; i < 3; ++i) { P e = sub(d[i], d[(i + 1) % 3]); longest = std::max(longest, dot(e, e)); }
            if (ln < 1e-3 * longest || (lm > 1e-3 * longest && dot(m, n) < 0.7 * lm * ln)) return false;
        }
        return true;
    }
    static double far2(const P& p, const P& a, const P& b, const P& c) {              // squared distance to a triangle
        const P ab = sub(b, a), ac = sub(c, a), ap = sub(p, a); const double d1 = dot(ab, ap), d2 = dot(ac, ap);
        auto to = [&](const P& o, const P& u, double s) { P r = sub(p, {o[0] + s * u[0], o[1] + s * u[1], o[2] + s * u[2]}); return dot(r, r); };
        if (d1 <= 0 && d2 <= 0) return dot(ap, ap);
        const P bp = sub(p, b); const double d3 = dot(ab, bp), d4 = dot(ac, bp); if (d3 >= 0 && d4 <= d3) return dot(bp, bp);
        const double vc = d1 * d4 - d3 * d2; if (vc <= 0 && d1 >= 0 && d3 <= 0) return to(a, ab, d1 / std::max(d1 - d3, 1e-30));
        const P cp = sub(p, c); const double d5 = dot(ab, cp), d6 = dot(ac, cp); if (d6 >= 0 && d5 <= d6) return dot(cp, cp);
        const double vb = d5 * d2 - d1 * d6; if (vb <= 0 && d2 >= 0 && d6 <= 0) return to(a, ac, d2 / std::max(d2 - d6, 1e-30));
        const double va = d3 * d6 - d5 * d4; if (va <= 0 && d4 - d3 >= 0 && d5 - d6 >= 0) return to(b, sub(c, b), (d4 - d3) / std::max((d4 - d3) + (d5 - d6), 1e-30));
        const P n = cross(ab, ac); const double h = dot(n, ap); return h * h / std::max(dot(n, n), 1e-30);
    }
    // The original points that both ends stood for, seen from the triangles that would be left.
    bool close(uint32_t a, uint32_t b, const P& to) const {
        for (uint32_t w : {a, b}) for (auto& p : was[w]) {
            double d = 1e300;
            for (uint32_t e : {a, b}) { for (uint32_t f : of[e]) { auto& k = t[f]; const bool ia = k[0] == a || k[1] == a || k[2] == a, ib = k[0] == b || k[1] == b || k[2] == b; if (ia && ib) continue;
                auto at = [&](uint32_t s) { return s == a || s == b ? to : v[s]; }; d = std::min(d, far2(p, at(k[0]), at(k[1]), at(k[2]))); if (d <= most) break; } if (d <= most) break; }
            if (d > most) return false;
        }
        return true;
    }
public:
    size_t left = 0;
    Simplifier(const Mesh& m, double tolerance) : v(m.v), t(m.t), most(tolerance * tolerance), origin(m.v.empty() ? P{} : m.v[0]) {
        for (auto& p : v) p = sub(p, origin);
        was.resize(v.size()); for (size_t k = 0; k < v.size(); ++k) was[k].push_back(v[k]);
        of.resize(v.size()); q.resize(v.size()); age.assign(v.size(), 0); fixed.assign(v.size(), 0); dead.assign(t.size(), 0); left = t.size();
        for (uint32_t f = 0; f < t.size(); ++f) {
            P n = normal(v[t[f][0]], v[t[f][1]], v[t[f][2]]); const double l = std::sqrt(dot(n, n)); for (uint32_t k : t[f]) of[k].push_back(f);
            if (l < 1e-12) continue;
            for (double& x : n) x /= l; const double d = -dot(n, v[t[f][0]]); for (uint32_t k : t[f]) q[k].plane(n, d, l);
        }
        // Edges that are not shared by two triangles stay as they are.
        std::vector<std::array<uint32_t, 2>> e; e.reserve(t.size() * 3); for (auto& k : t) for (int i = 0; i < 3; ++i) e.push_back({std::min(k[i], k[(i + 1) % 3]), std::max(k[i], k[(i + 1) % 3])});
        std::sort(e.begin(), e.end());
        for (size_t i = 0; i < e.size();) { size_t j = i; while (j < e.size() && e[j] == e[i]) ++j; if (j - i != 2) fixed[e[i][0]] = fixed[e[i][1]] = 1; i = j; }
        e.erase(std::unique(e.begin(), e.end()), e.end()); for (auto& k : e) propose(k[0], k[1]);
    }
    void run(size_t target) {
        std::vector<uint32_t> A, B, both;
        while (!todo.empty() && left > target) {
            const Move m = todo.top(); todo.pop(); const uint32_t a = m.a, b = m.b;
            if (of[a].empty() || of[b].empty() || age[a] + age[b] != m.age) continue;
            around(a, A); around(b, B); both.clear(); std::set_intersection(A.begin(), A.end(), B.begin(), B.end(), std::back_inserter(both));
            if (both.size() != 2 || !std::binary_search(A.begin(), A.end(), b) || A.size() + B.size() < 8) continue;
            if (!clean(a, b, m.to) || !clean(b, a, m.to) || !close(a, b, m.to)) continue;
            was[a].insert(was[a].end(), was[b].begin(), was[b].end()); std::vector<P>().swap(was[b]);
            q[a] = q[a] + q[b]; v[a] = m.to; std::vector<uint32_t> mine;
            for (uint32_t w : {a, b}) for (uint32_t f : of[w]) {
                if (dead[f]) continue;
                auto& k = t[f]; const bool gone = (k[0] == a || k[1] == a || k[2] == a) && (k[0] == b || k[1] == b || k[2] == b);
                if (gone) { dead[f] = 1; --left; for (uint32_t s : k) if (s != a && s != b) { auto& o = of[s]; o.erase(std::find(o.begin(), o.end(), f)); } continue; }
                for (auto& s : k) if (s == b) s = a; mine.push_back(f);
            }
            of[a] = std::move(mine); of[b].clear(); of[b].shrink_to_fit();
            around(a, A); age[a] += age[b] + 1; ++age[b];
            for (uint32_t k : A) propose(std::min(a, k), std::max(a, k));
        }
    }
    void write(std::vector<float>& out) const {
        for (size_t f = 0; f < t.size(); ++f) if (!dead[f]) for (uint32_t k : t[f]) for (int i = 0; i < 3; ++i) out.push_back((float)(v[k][i] + origin[i]));
    }
};
}  // namespace csl
