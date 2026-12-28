// What may fail, seen by comparing each layer with the one below (extras/print_check).
#pragma once
#include "geom.h"
#include "support.h"

namespace csl {
struct Trouble { bool island; double z, area; };

// `held(i)`: areas of layer i that bridges carry.
inline std::vector<Trouble> look_for_trouble(const std::vector<Paths64>& S, const std::vector<double>& zb, const std::vector<double>& h, const SupportLayers& sup,
                                             double z_gap, const std::function<Paths64(int)>& held) {
    int n = (int)S.size(); std::vector<std::vector<Trouble>> found(n);
    parallel_for(n, [&](int i) {
        if (!i || S[i].empty()) return;
        RegionIndex below(S[i - 1]); Paths64 props;
        double g = 0; for (int k = i - 1; k >= 0 && g < z_gap + 2.5 * h[i]; --k) { append(props, sup.base[k]); append(props, sup.iface[k]); g += h[k]; }
        if (i > 1) append(props, diff(S[i - 2], S[i - 1]));          // a slit of one layer: it lies on what is under it (stacked parts)
        props = uni(props);
        Paths64 out = opening(diff(S[i], offs(S[i - 1], 1.0)), 0.02);
        if (out.empty()) {                       // small islands stay under the millimetre
            for (auto& one : islands(S[i])) {
                bool on = false; for (auto& p : one[0]) if (below.inside(p)) { on = true; break; }
                if (!on && inter(one, S[i - 1]).empty() && inter(one, props).empty()) found[i].push_back({true, zb[i] + h[i], area_mm2(one)});
            }
            return;
        }
        Paths64 loose;
        for (auto& one : islands(S[i])) {
            bool on = false; for (auto& p : one[0]) if (below.inside(p)) { on = true; break; }
            if (on || !inter(one, S[i - 1]).empty()) append(loose, one);
            else if (inter(one, props).empty()) found[i].push_back({true, zb[i] + h[i], area_mm2(one)});
        }
        out = inter(out, uni(loose));
        if (out.empty()) return;
        Paths64 b = held(i); if (!b.empty()) out = diff(out, offs(b, 0.5));
        if (!props.empty()) out = diff(out, offs(props, 2.0));
        out = opening(out, 0.4);
        double a = 0; for (auto& one : islands(out)) if (area_mm2(one) > 3) a += area_mm2(one);
        if (a > 0) found[i].push_back({false, zb[i] + h[i], a});
    });
    std::vector<Trouble> all; for (auto& f : found) all.insert(all.end(), f.begin(), f.end());
    return all;
}
}  // namespace csl
