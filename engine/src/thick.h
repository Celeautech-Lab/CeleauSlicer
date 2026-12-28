// Infill printed once for several layers, in thicker lines (extras/thick_infill). The layers under it
// keep their own infill only where the thick one cannot go: near a slope, a floor or a ceiling.
#pragma once
#include "plate.h"

namespace csl {
inline void thick_infill(const ObjCfg& c, SlicedObj& o, const std::vector<double>& zb, const std::vector<double>& h) {
    const int n = (int)o.L.size(); const double w = c.w_infill, most = c.thick_most * c.nozzle + 1e-6;
    struct Group { int a, b; double t; };
    std::vector<Group> groups; if (n) groups.push_back({0, 0, h[0]});                 // the first layer is always whole
    for (int i = 1; i < n;) {
        int e = i; double t = h[i];
        while (e + 1 < n && e + 1 - i < c.every && t + h[e + 1] <= most) t += h[++e];
        groups.push_back({i, e, t}); i = e + 1;
    }
    auto add = [&](Island& I, const Paths64& zone, double w, double hh, double top, int turn) {
        double s = line_spacing(w, hh);
        for (auto& p : fill_pattern(offs(zone, -s / 2 + c.overlap * s), c.pattern, c.density, s, c.infill_angle, top, turn)) {
            ExPath e; e.p = std::move(p); e.w = w; e.h = hh; e.area = line_area(w, hh) * c.flow; e.role = SPARSE; I.sparse.push_back(std::move(e));
        }
    };
    parallel_for((int)groups.size(), [&](int g) {
        auto [a, b, t] = groups[g];
        std::map<int, Paths64> thick;                                                 // by filament
        double s = line_spacing(w, t);
        if (b > a) for (auto& I : o.L[b].isl) {
            Paths64 all = I.room;
            for (int k = a; k < b && !all.empty(); ++k) {
                Paths64 under; for (auto& J : o.L[k].isl) if (J.slot == I.slot) append(under, J.room);
                all = inter(all, uni(under));
            }
            all = drop_small(opening(all, 0.6 * s), 8.0);
            if (all.empty()) continue;
            add(I, all, w, t, zb[b] + h[b], g); append(thick[I.slot], all);
        }
        for (int k = a; k <= b; ++k) for (auto& I : o.L[k].isl) if (!I.room.empty()) {
            double wk = k ? w : c.w_first;
            auto f = thick.find(I.slot);
            Paths64 left = f == thick.end() ? I.room : opening(diff(I.room, f->second), 0.3 * line_spacing(wk, h[k]));
            if (!left.empty()) add(I, left, wk, h[k], zb[k] + h[k], k);
            I.room.clear();
        }
    });
}
}  // namespace csl
