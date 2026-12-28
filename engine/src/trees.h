// Infill that only grows where a ceiling needs it (extras/tree_infill). Seen from the top: every
// place that something solid will lie on gets a branch tied to the nearest wall or branch. Going
// down, the tips draw back by what a line may hang out, so that little is left lower in the part.
#pragma once
#include <unordered_map>
#include "plate.h"

namespace csl {
// Segments sorted in squares, to find the nearest one.
class NearLines {
    struct Seg { Pt a, b; int id; };
    std::vector<Seg> segs_; std::unordered_map<int64_t, std::vector<int>> cells_; int64_t cell_;
    int64_t x0_ = INT64_MAX, y0_ = INT64_MAX, x1_ = INT64_MIN, y1_ = INT64_MIN;      // squares in use
    static int64_t down(int64_t v, int64_t c) { return v >= 0 ? v / c : -((-v + c - 1) / c); }
    static int64_t key(int64_t x, int64_t y) { return x * 4000037 + y; }
public:
    explicit NearLines(double cell) : cell_(std::max<int64_t>(1, (int64_t)cell)) {}
    void add(const Pt& a, const Pt& b, int id) {
        int k = (int)segs_.size(); segs_.push_back({a, b, id});
        double len = dist(a, b); int steps = std::max(1, (int)std::ceil(len / (0.5 * cell_)));
        int64_t lx = INT64_MAX, ly = 0;
        for (int s = 0; s <= steps; ++s) {
            int64_t x = down(a.x + (b.x - a.x) * s / steps, cell_), y = down(a.y + (b.y - a.y) * s / steps, cell_);
            if (x == lx && y == ly) continue;
            lx = x; ly = y; cells_[key(x, y)].push_back(k);
            x0_ = std::min(x0_, x); x1_ = std::max(x1_, x); y0_ = std::min(y0_, y); y1_ = std::max(y1_, y);
        }
    }
    // Nearest point `at` of the segment `id` within `reach`; its distance, or -1. Exact to half a square.
    double nearest(const Pt& p, double reach, Pt& at, int& id) const {
        if (segs_.empty()) return -1;
        int64_t cx = down(p.x, cell_), cy = down(p.y, cell_); double best = reach; bool found = false;
        int64_t far = std::max({std::abs(cx - x0_), std::abs(cx - x1_), std::abs(cy - y0_), std::abs(cy - y1_)});
        auto look = [&](int64_t x, int64_t y) {
            auto it = cells_.find(key(x, y)); if (it == cells_.end()) return;
            for (int k : it->second) {
                const Seg& s = segs_[k]; double dx = double(s.b.x - s.a.x), dy = double(s.b.y - s.a.y), l2 = dx * dx + dy * dy;
                double t = l2 > 0 ? std::clamp((double(p.x - s.a.x) * dx + double(p.y - s.a.y) * dy) / l2, 0.0, 1.0) : 0;
                Pt c((int64_t)std::llround(s.a.x + t * dx), (int64_t)std::llround(s.a.y + t * dy)); double d = dist(c, p);
                if (d <= best) { best = d; at = c; id = s.id; found = true; }
            }
        };
        for (int64_t r = 0; r <= far && (r - 1.5) * cell_ <= best; ++r) {
            if (r == 0) { look(cx, cy); continue; }
            for (int64_t k = -r; k <= r; ++k) { look(cx + k, cy - r); look(cx + k, cy + r); }
            for (int64_t k = -r + 1; k < r; ++k) { look(cx - r, cy + k); look(cx + r, cy + k); }
        }
        return found ? best : -1;
    }
};

class Trees {
    struct Node { Pt p; int up; };                // up: towards the wall; -1: on the wall
    std::vector<Node> t_;
    std::vector<std::vector<int>> down_() const {
        std::vector<std::vector<int>> d(t_.size());
        for (int i = 0; i < (int)t_.size(); ++i) if (t_[i].up >= 0) d[t_[i].up].push_back(i);
        return d;
    }
    // From the wall to the tips.
    std::vector<int> order(const std::vector<std::vector<int>>& d) const {
        std::vector<int> o; for (int i = 0; i < (int)t_.size(); ++i) if (t_[i].up < 0) o.push_back(i);
        for (size_t k = 0; k < o.size(); ++k) for (int c : d[o[k]]) o.push_back(c);
        return o;
    }
    void keep(const std::vector<char>& on) {
        std::vector<int> to(t_.size(), -1); std::vector<Node> n;
        for (size_t i = 0; i < t_.size(); ++i) if (on[i]) { to[i] = (int)n.size(); n.push_back(t_[i]); }
        for (auto& x : n) if (x.up >= 0) x.up = to[x.up];
        t_ = std::move(n);
    }
public:
    bool empty() const { return t_.empty(); }
    void clear() { t_.clear(); }
    // The tips draw back by `e`, the bends straighten by as much.
    void shorten(double e) {
        auto d = down_(); auto o = order(d); std::vector<char> on(t_.size(), 1); std::vector<double> left(t_.size(), 0);
        for (size_t k = o.size(); k-- > 0;) {
            int i = o[k]; double have = d[i].empty() ? e : 1e300;
            for (int c : d[i]) have = std::min(have, on[c] ? 0.0 : left[c]);
            left[i] = have; if (have <= 0) continue;                 // something still hangs on it
            if (t_[i].up < 0) { on[i] = 0; continue; }
            const Pt a = t_[i].p, b = t_[t_[i].up].p; double l = dist(a, b);
            if (l <= have + 1e-6) { on[i] = 0; left[i] = std::max(have - l, 1e-9); }
            else { t_[i].p = Pt(a.x + (int64_t)std::llround((b.x - a.x) * have / l), a.y + (int64_t)std::llround((b.y - a.y) * have / l)); left[i] = 0; }
        }
        for (int i : o) {
            if (!on[i] || t_[i].up < 0) continue;
            int c = -1, many = 0; for (int q : d[i]) if (on[q]) { c = q; ++many; }
            if (many != 1) continue;
            const Pt &a = t_[t_[i].up].p, &b = t_[c].p; Pt& m = t_[i].p;
            double dx = double(b.x - a.x), dy = double(b.y - a.y), l2 = dx * dx + dy * dy; if (l2 <= 0) continue;
            double s = std::clamp((double(m.x - a.x) * dx + double(m.y - a.y) * dy) / l2, 0.0, 1.0); Pt q((int64_t)std::llround(a.x + s * dx), (int64_t)std::llround(a.y + s * dy));
            double l = dist(m, q);
            if (l <= e) { m = q; t_[c].up = t_[i].up; on[i] = 0; d[t_[i].up].push_back(c); }        // straight: one point less
            else m = Pt(m.x + (int64_t)std::llround((q.x - m.x) * e / l), m.y + (int64_t)std::llround((q.y - m.y) * e / l));
        }
        keep(on);
    }
    // Only what is inside the region, tied to its edge.
    void fit(const RegionIndex& in, const NearLines& edge) {
        size_t n = t_.size(); std::vector<char> on(n, 0);
        for (size_t i = 0; i < n; ++i) on[i] = in.inside(t_[i].p);
        for (size_t i = 0; i < n; ++i) {
            if (!on[i]) continue;
            Pt at = t_[i].p; int id = 0;
            if (t_[i].up >= 0) {
                const Pt a = t_[i].p, b = t_[t_[i].up].p; double t, dx, dy;
                if (!in.first_hit(a, b, t, dx, dy)) { if (on[t_[i].up]) continue; at = b; }
                else at = Pt(a.x + (int64_t)std::llround((b.x - a.x) * t), a.y + (int64_t)std::llround((b.y - a.y) * t));
            } else if (edge.nearest(t_[i].p, 1e15, at, id) < 0 || dist(at, t_[i].p) < 0.02 * SC) continue;
            t_[i].up = (int)t_.size(); t_.push_back({at, -1}); on.push_back(1);
        }
        // A root that lies on the edge may count as outside: kept when something hangs on it.
        for (size_t i = 0; i < t_.size(); ++i) if (on[i] && t_[i].up >= 0 && !on[t_[i].up]) { int u = t_[i].up; t_[u].up = -1; on[u] = 1; }
        keep(on);
    }
    // A branch for each point of `where` farther than `reach` from the edge and from the branches:
    // first the few points of a wide grid, the trunks, then finer and finer ones, whose short
    // branches are the first to go lower in the part.
    void grow(const std::vector<Pt>& where, NearLines edge, double reach, double step) {
        struct Todo { int level; double d; Pt p; }; std::vector<Todo> todo; Pt at; int id = 0; const int64_t s = std::max<int64_t>(1, (int64_t)step);
        for (auto& p : where) {
            double d = edge.nearest(p, 1e15, at, id); if (d <= reach) continue;
            int level = 0; while (level < 5 && p.x / s % (2 << level) == 0 && p.y / s % (2 << level) == 0) ++level;
            todo.push_back({level, d, p});
        }
        std::stable_sort(todo.begin(), todo.end(), [](auto& a, auto& b) { return a.level != b.level ? a.level > b.level : a.d < b.d; });
        for (int i = 0; i < (int)t_.size(); ++i) if (t_[i].up >= 0) edge.add(t_[i].p, t_[t_[i].up].p, i);
        for (auto& [level, d0, p] : todo) {
            id = -1; double d = edge.nearest(p, 1e15, at, id); if (d < 0 || d <= reach) continue;
            int up;
            if (id < 0) { up = (int)t_.size(); t_.push_back({at, -1}); }
            else {                                           // on a branch: a point more on it
                if (dist(at, t_[id].p) < 0.05 * SC) up = id;
                else if (dist(at, t_[t_[id].up].p) < 0.05 * SC) up = t_[id].up;
                else { up = (int)t_.size(); t_.push_back({at, t_[id].up}); edge.add(at, t_[t_[id].up].p, up); t_[id].up = up; }
            }
            int me = (int)t_.size(); t_.push_back({p, up}); edge.add(p, at, me);
        }
    }
    // Lines to print, from the wall or a fork to a tip. `in`: how far they stop from the wall.
    Paths64 lines(double in) const {
        auto d = down_(); auto o = order(d); std::vector<double> deep(t_.size(), 0); std::vector<int> next(t_.size(), -1);
        for (size_t k = o.size(); k-- > 0;) for (int c : d[o[k]]) { double l = deep[c] + dist(t_[c].p, t_[o[k]].p); if (l > deep[o[k]] || next[o[k]] < 0) { deep[o[k]] = l; next[o[k]] = c; } }
        Paths64 out;
        for (int i : o) for (int c : d[i]) {
            if (t_[i].up >= 0 && c == next[i]) continue;                 // goes on with the line that comes in
            Path64 p{t_[i].p}; for (int q = c; q >= 0; q = next[q]) p.push_back(t_[q].p);
            double cut = in;                                 // starts beside the wall, or beside the line it leaves
            while (p.size() > 1 && cut > 0) { double l = dist(p[0], p[1]); if (l <= cut) { cut -= l; p.erase(p.begin()); } else { p[0] = Pt(p[0].x + (int64_t)std::llround((p[1].x - p[0].x) * cut / l), p[0].y + (int64_t)std::llround((p[1].y - p[0].y) * cut / l)); cut = 0; } }
            if (p.size() > 1 && length(p) > 0.3 * SC) out.push_back(std::move(p));
        }
        return out;
    }
    static double length(const Path64& p) { double l = 0; for (size_t i = 1; i < p.size(); ++i) l += dist(p[i - 1], p[i]); return l; }
};

// Points of a square grid inside a region.
inline std::vector<Pt> grid_points(const Paths64& region, double step) {
    std::vector<Pt> out; Rect64 b = GetBounds(region); int64_t s = std::max<int64_t>(1, (int64_t)step);
    for (int64_t y = (int64_t)std::ceil((double)b.top / s) * s; y <= b.bottom; y += s) {
        std::vector<double> xs;
        for (auto& p : region) for (size_t i = 0, n = p.size(); i < n; ++i) { const Pt &q = p[i], &r = p[(i + 1) % n]; if ((q.y > y) != (r.y > y)) xs.push_back(q.x + double(y - q.y) * double(r.x - q.x) / double(r.y - q.y)); }
        std::sort(xs.begin(), xs.end());
        for (size_t k = 0; k + 1 < xs.size(); k += 2) for (int64_t x = (int64_t)std::ceil(xs[k] / s) * s; x <= xs[k + 1]; x += s) out.push_back(Pt(x, y));
    }
    return out;
}

inline bool inside_of(const Paths64& region, const Pt& p) {
    int in = 0; for (auto& c : region) if (PointInPolygon(p, c) != PointInPolygonResult::IsOutside) ++in;
    return in % 2;
}

inline void grow_trees(const ObjCfg& c, SlicedObj& o, const std::vector<double>& h, const std::function<void()>& tick) {
    int n = (int)o.L.size(); if (n < 2) return;
    double w = c.w_infill, reach = 0.5 * line_spacing(w, h[1]) / std::max(0.01, c.density) * SC;
    Trees trees; Paths64 above;
    for (int i = n - 1; i >= 0; --i) {
        tick();
        Paths64 room; for (auto& I : o.L[i].isl) append(room, I.room);
        if (room.empty()) { trees.clear(); above.clear(); continue; }
        room = uni(room);
        NearLines edge(std::max(reach, 0.5 * SC)); for (auto& p : room) for (size_t k = 0, m = p.size(); k < m; ++k) edge.add(p[k], p[(k + 1) % m], -1);
        RegionIndex in(room);
        if (i + 1 < n && !trees.empty()) { trees.shorten(h[i + 1] * std::tan(c.trees_angle * PI_ / 180) * SC); trees.fit(in, edge); }
        Paths64 need = diff(offs(room, -reach / SC), above);                     // under something else than the same infill
        if (!need.empty()) trees.grow(grid_points(need, 0.7 * reach), edge, reach, 0.7 * reach);
        double hh = h[i];
        for (auto& l : trees.lines((0.5 - c.overlap) * line_spacing(w, hh) * SC)) {
            Pt mid((l[0].x + l[1].x) / 2, (l[0].y + l[1].y) / 2);
            for (auto& I : o.L[i].isl) if (!I.room.empty() && inside_of(I.room, mid)) { ExPath e; e.p = l; e.w = w; e.h = hh; e.area = line_area(w, hh) * c.flow; e.role = SPARSE; I.sparse.push_back(std::move(e)); break; }
        }
        above = std::move(room);
    }
}
}  // namespace csl
