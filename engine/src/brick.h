// Brick layers (extras/brick): the walls of odd rank go up by half a layer, over the height
// where the same wall goes on from one layer to the next.
#pragma once
#include "plate.h"

namespace csl {
// True when the two closed lines are the same within `tol`, whatever their points.
inline bool same_wall(const Path64& a, const Path64& b, double tol) {
    Rect64 p = GetBounds(a), q = GetBounds(b);
    for (int64_t d : {p.left - q.left, p.right - q.right, p.top - q.top, p.bottom - q.bottom}) if (std::abs((double)d) > tol) return false;
    auto near_ = [&](const Path64& from, const Path64& to) {
        size_t n = from.size(), step = std::max<size_t>(1, n / 150);
        for (size_t i = 0; i < n; i += step) { double d; nearest_on({to}, from[i], &d); if (d > tol) return false; }
        return true;
    };
    return near_(a, b) && near_(b, a);
}

inline void lay_bricks(const ObjCfg& c, SlicedObj& o, const std::vector<double>& h) {
    int n = (int)o.L.size();
    if (!c.brick || c.vase || n < 4) return;
    std::vector<std::vector<Loop*>> W(n);               // walls that may go up
    for (int i = 1; i < n; ++i) for (auto& I : o.L[i].isl) for (auto& l : I.loops) if (l.depth % 2) W[i].push_back(&l);
    std::vector<std::vector<int>> up(n);                // same wall in the layer above, or -1
    parallel_for(n - 1, [&](int i) {
        up[i].assign(W[i].size(), -1);
        std::vector<char> taken(W[i + 1].size(), 0);
        for (size_t k = 0; k < W[i].size(); ++k) for (size_t j = 0; j < W[i + 1].size(); ++j) {
            Loop &a = *W[i][k], &b = *W[i + 1][j];
            if (taken[j] || a.depth != b.depth || a.hole != b.hole || !same_wall(a.path.p, b.path.p, 0.25 * c.w_inner * SC)) continue;
            up[i][k] = (int)j; taken[j] = 1; break;
        }
    });
    std::vector<double> low;                            // how much the wall below comes into this layer
    for (int i = 1; i < n; ++i) {
        std::vector<double> next(i + 1 < n ? W[i + 1].size() : 0, 0.0);
        low.resize(W[i].size(), 0.0);
        for (size_t k = 0; k < W[i].size(); ++k) {
            ExPath& p = W[i][k]->path;
            bool go = i + 1 < n && up[i][k] >= 0 && (low[k] > 0 || p.over.empty());
            p.lift = go ? h[i + 1] / 2 : 0;
            p.thick = (h[i] - low[k] + p.lift) / h[i];
            if (go) next[up[i][k]] = p.lift;
        }
        low = std::move(next);
    }
}
}  // namespace csl
