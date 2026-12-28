// Triangle mesh and its horizontal cross-sections.
#pragma once
#include <array>
#include <map>
#include "geom.h"

namespace csl {
struct Mesh {
    std::vector<std::array<double, 3>> v;
    std::vector<std::array<uint32_t, 3>> t;
    double zmin = 0, zmax = 0;

    // Triangle soup -> indexed mesh (vertices merged at 0.1 um).
    void load(const float* xyz, size_t ntri) {
        struct K { int64_t a, b, c; bool operator==(const K& o) const { return a == o.a && b == o.b && c == o.c; } };
        struct H { size_t operator()(const K& k) const {
            uint64_t h = (uint64_t)k.a * 0x9E3779B97F4A7C15ull; h ^= (h >> 29) + (uint64_t)k.b * 0xBF58476D1CE4E5B9ull;
            h ^= (h >> 31) + (uint64_t)k.c * 0x94D049BB133111EBull; return h ^ (h >> 32); } };
        std::unordered_map<K, uint32_t, H> ids; ids.reserve(ntri);
        zmin = 1e300; zmax = -1e300;
        for (size_t i = 0; i < ntri; ++i) {
            std::array<uint32_t, 3> tri;
            for (int c = 0; c < 3; ++c) {
                const float* p = xyz + i * 9 + c * 3;
                K k{std::llround(p[0] * 1e4), std::llround(p[1] * 1e4), std::llround(p[2] * 1e4)};
                auto [it, fresh] = ids.try_emplace(k, (uint32_t)v.size());
                if (fresh) {
                    v.push_back({k.a / 1e4, k.b / 1e4, k.c / 1e4});
                    zmin = std::min(zmin, v.back()[2]); zmax = std::max(zmax, v.back()[2]);
                }
                tri[c] = it->second;
            }
            if (tri[0] != tri[1] && tri[1] != tri[2] && tri[0] != tri[2]) t.push_back(tri);
        }
    }

    // One polygon set per plane of zs (ascending).
    std::vector<Paths64> slice(const std::vector<double>& zs, std::atomic<int>& repaired,
                               const std::function<void()>& tick) const {
        std::vector<std::vector<uint32_t>> bucket(zs.size());
        for (uint32_t i = 0; i < t.size(); ++i) {
            double a = v[t[i][0]][2], b = v[t[i][1]][2], c = v[t[i][2]][2];
            double lo = std::min({a, b, c}), hi = std::max({a, b, c});
            for (size_t k = std::lower_bound(zs.begin(), zs.end(), lo) - zs.begin(); k < zs.size() && zs[k] < hi; ++k)
                bucket[k].push_back(i);
        }
        std::vector<Paths64> out(zs.size());
        parallel_for((int)zs.size(), [&](int k) { tick(); out[k] = section(zs[k], bucket[k], repaired); });
        return out;
    }

    // Splits at height z into closed lower and upper parts (triangle soups).
    // A peg or a hole on the face of a cut: rings of the same number of points, the first one on the face, joined by walls and closed by the last one.
    struct Joint { std::vector<std::vector<std::array<double, 3>>> rings; };
    static std::vector<Joint> read_joints(const double* v, int64_t n) {                 // points in a ring, rings, then x y z of each
        std::vector<Joint> out;
        for (int64_t k = 0; v && k + 2 <= n;) {
            int m = (int)v[k], r = (int)v[k + 1]; k += 2; if (m < 3 || r < 2 || k + (int64_t)m * r * 3 > n) break;
            Joint j; for (int a = 0; a < r; ++a) { j.rings.emplace_back(); for (int b = 0; b < m; ++b, k += 3) j.rings.back().push_back({mm((double)su(v[k])), mm((double)su(v[k + 1])), v[k + 2]}); }
            out.push_back(std::move(j));
        }
        return out;
    }
    // The triangulation leaves out the points in the middle of a straight side: the walls have them, so the face must as well.
    static void put_back(const Paths64& face, Paths64& tri) {
        std::map<std::pair<int64_t, int64_t>, int> used; for (auto& t : tri) for (auto& p : t) used[{p.x, p.y}] = 1;
        auto key = [](const Pt& a, const Pt& b) { return std::array<int64_t, 4>{a.x, a.y, b.x, b.y}; };
        std::map<std::array<int64_t, 4>, Path64> between;
        for (auto& p : face) {
            const size_t n = p.size(); size_t s = 0; while (s < n && !used.count({p[s].x, p[s].y})) ++s; if (s == n) continue;
            Path64 left; Pt from = p[s];
            for (size_t k = 1; k <= n; ++k) { const Pt& q = p[(s + k) % n]; if (!used.count({q.x, q.y})) { left.push_back(q); continue; }
                if (!left.empty()) { between[key(from, q)] = left; std::reverse(left.begin(), left.end()); between[key(q, from)] = left; left.clear(); } from = q; }
        }
        if (between.empty()) return;
        Paths64 out;
        for (auto& t : tri) {
            Path64 q; for (size_t k = 0; k < t.size(); ++k) { q.push_back(t[k]); auto it = between.find(key(t[k], t[(k + 1) % t.size()])); if (it != between.end()) q.insert(q.end(), it->second.begin(), it->second.end()); }
            if (q.size() == t.size()) { out.push_back(t); continue; }
            Pt c((t[0].x + t[1].x + t[2].x) / 3, (t[0].y + t[1].y + t[2].y) / 3); const bool ccw = Area(t) > 0;
            for (size_t k = 0; k < q.size(); ++k) { Path64 e{q[k], q[(k + 1) % q.size()], c}; if ((Area(e) > 0) == ccw || Area(e) == 0) out.push_back(std::move(e)); }
        }
        tri = std::move(out);
    }
    Paths64 section_at(double z) const {
        for (auto& p : v) if (std::abs(p[2] - z) < 1e-4) { z += 2e-4; break; }
        std::vector<uint32_t> hit; for (uint32_t k = 0; k < t.size(); ++k) { int up = 0; for (auto i : t[k]) up += v[i][2] > z; if (up == 1 || up == 2) hit.push_back(k); }
        std::atomic<int> r{0}; return section(z, hit, r);
    }
    void cut_at(double z, std::vector<float>& lower, std::vector<float>& upper, const std::vector<Joint>& on_lower = {}, const std::vector<Joint>& on_upper = {}) const {
        for (auto& p : v) if (std::abs(p[2] - z) < 1e-4) { z += 2e-4; break; }
        using P = std::array<double, 3>;
        auto put = [](std::vector<float>& o, const P& a, const P& b, const P& c) {
            for (auto* p : {&a, &b, &c}) for (double x : *p) o.push_back((float)x); };
        auto mid = [&](uint32_t i, uint32_t j) {
            if (i > j) std::swap(i, j);
            double s = (z - v[i][2]) / (v[j][2] - v[i][2]);
            return P{mm((double)su(v[i][0] + s * (v[j][0] - v[i][0]))), mm((double)su(v[i][1] + s * (v[j][1] - v[i][1]))), z}; };       // the very points of the section
        std::vector<uint32_t> hit;
        for (uint32_t k = 0; k < t.size(); ++k) {
            int up = 0; for (auto i : t[k]) up += v[i][2] > z;
            if (up == 0 || up == 3) { put(up ? upper : lower, v[t[k][0]], v[t[k][1]], v[t[k][2]]); continue; }
            hit.push_back(k);
            // a: the vertex alone on its side.
            int a = 0; while ((v[t[k][a]][2] > z) != (up == 1)) ++a;
            uint32_t i = t[k][a], j = t[k][(a + 1) % 3], l = t[k][(a + 2) % 3];
            P ij = mid(i, j), il = mid(i, l);
            auto &one = up == 1 ? upper : lower, &two = up == 1 ? lower : upper;
            put(one, v[i], ij, il); put(two, ij, v[j], v[l]); put(two, ij, v[l], il);
        }
        std::atomic<int> r{0}; const Paths64 cap = section(z, hit, r, false);
        for (int side = 0; side < 2; ++side) {                       // the upper face is the lower one turned over
            auto& out = side ? upper : lower; const bool flip = side;
            auto add = [&](const P& a, const P& b, const P& c) { if (flip) put(out, a, c, b); else put(out, a, b, c); };
            Paths64 face = cap, feet, tri;
            for (auto& j : side ? on_upper : on_lower) { Path64 f; for (auto& q : j.rings[0]) f.emplace_back(su(q[0]), su(q[1])); feet.push_back(std::move(f)); }
            if (!feet.empty()) face = diff(face, feet);
            if (face.empty() || Triangulate(face, tri) != TriangulateResult::success) continue;
            put_back(face, tri);
            for (auto& p : tri) {
                if (p.size() != 3) continue;
                bool ccw = Area(p) > 0;
                P q[3]; for (int i = 0; i < 3; ++i) q[i] = {mm((double)p[i].x), mm((double)p[i].y), z};
                add(q[0], q[ccw ? 1 : 2], q[ccw ? 2 : 1]);
            }
            for (auto& j : side ? on_upper : on_lower) {
                auto rings = j.rings; for (auto& q : rings[0]) q[2] = z;
                const size_t m = rings[0].size();
                for (size_t a = 1; a < rings.size(); ++a) for (size_t b = 0; b < m; ++b) { auto &A = rings[a - 1], &B = rings[a]; size_t c = (b + 1) % m; add(A[b], A[c], B[c]); add(A[b], B[c], B[b]); }
                for (size_t b = 1; b + 1 < m; ++b) add(rings.back()[0], rings.back()[b], rings.back()[b + 1]);
            }
        }
    }

private:
    Paths64 section(double z, const std::vector<uint32_t>& tris, std::atomic<int>& repaired, bool light = true) const {
        struct Seg { uint64_t from = 0, to = 0; Pt a, b; bool used = false; };
        std::vector<Seg> segs; segs.reserve(tris.size());
        std::unordered_multimap<uint64_t, int> start; start.reserve(tris.size() * 2);
        auto cut = [&](uint32_t i, uint32_t j, uint64_t& key) {
            if (i > j) std::swap(i, j);           // same point for both triangles of an edge
            key = (uint64_t)i << 32 | j;
            const auto &p = v[i], &q = v[j];
            double s = (z - p[2]) / (q[2] - p[2]);
            return Pt(su(p[0] + s * (q[0] - p[0])), su(p[1] + s * (q[1] - p[1])));
        };
        for (uint32_t ti : tris) {
            Seg s; s.from = s.to = 0; int found = 0;
            for (int e = 0; e < 3; ++e) {
                uint32_t i = t[ti][e], j = t[ti][(e + 1) % 3];
                bool ai = v[i][2] > z, aj = v[j][2] > z;   // a vertex on the plane counts as below
                if (ai == aj) continue;
                // Material stays on the left when going from the descending to the rising edge.
                if (aj) s.b = cut(i, j, s.to); else s.a = cut(i, j, s.from);
                ++found;
            }
            if (found == 2) { start.emplace(s.from, (int)segs.size()); segs.push_back(s); }
        }
        Paths64 loops, open;
        for (auto& s0 : segs) {
            if (s0.used) continue;
            Path64 path; Seg* s = &s0; uint64_t first = s0.from;
            bool closed = false;
            while (true) {
                s->used = true; path.push_back(s->a);
                if (s->to == first) { closed = true; break; }
                Seg* nx = nullptr;
                auto r = start.equal_range(s->to);
                for (auto it = r.first; it != r.second; ++it) if (!segs[it->second].used) { nx = &segs[it->second]; break; }
                if (!nx) { path.push_back(s->b); break; }
                s = nx;
            }
            (closed ? loops : open).push_back(std::move(path));
        }
        if (!open.empty()) {
            ++repaired;
            // Damaged mesh: joins the closest chain ends, up to 2 mm.
            std::vector<char> used(open.size(), 0);
            for (size_t i = 0; i < open.size(); ++i) {
                if (used[i]) continue;
                used[i] = 1; Path64 p = open[i];
                while (true) {
                    double best = 2.0 * SC; int bj = -1;
                    for (size_t j = 0; j < open.size(); ++j)
                        if (!used[j]) { double d = dist(p.back(), open[j].front()); if (d < best) { best = d; bj = (int)j; } }
                    double self = dist(p.back(), p.front());
                    if (bj < 0 || self <= best) break;
                    used[bj] = 1; p.insert(p.end(), open[bj].begin(), open[bj].end());
                }
                // Closes a hole of the mesh when the chain already describes most of the contour.
                double len = 0; for (size_t q = 1; q < p.size(); ++q) len += dist(p[q - 1], p[q]);
                if (dist(p.back(), p.front()) <= std::max(2.0 * SC, 0.5 * len) && p.size() > 2) loops.push_back(std::move(p));
            }
        }
        // Union of overlapping shells, then a light simplification (2.5 um).
        return light ? SimplifyPaths(uni(loops), 0.0025 * SC) : uni(loops);
    }
};
}  // namespace csl
