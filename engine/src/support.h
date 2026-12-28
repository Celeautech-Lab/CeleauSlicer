// Support volumes: vertical ("grid") and branching ("tree") supports.
#pragma once
#include "geom.h"

namespace csl {
struct SupportCfg {
    bool enable = false, tree = false, plate_only = false;
    double threshold = 45, xy_gap = 0.6, z_gap = 0.2, width = 0.4;
    int iface_layers = 2;
    double tip_dist = 3, branch_max_r = 3, branch_angle = 40;
    double grow = 1;                         // the shape of the branches is drawn for usual nozzles: larger ones scale it
};
struct SupportLayers { std::vector<Paths64> base, iface; };

inline Path64 circle(const Pt& c, double r_mm, int n = 16) {
    Path64 p; p.reserve(n);
    for (int i = 0; i < n; ++i) {
        double a = 2 * PI_ * i / n;
        p.emplace_back(c.x + su(r_mm * std::cos(a)), c.y + su(r_mm * std::sin(a)));
    }
    return p;
}

inline SupportLayers make_supports(const std::vector<Paths64>& S, const std::vector<double>& h,
                                   const SupportCfg& c, const std::function<void()>& tick,
                                   const std::vector<Paths64>& block = {}, const std::vector<Paths64>& force = {}) {
    int n = (int)S.size();
    SupportLayers out; out.base.resize(n); out.iface.resize(n);
    bool forced = false; for (auto& f : force) forced |= !f.empty();
    if ((!c.enable && !forced) || n < 2) return out;

    // Overhangs: what sticks out further than the slope limit allows.
    std::vector<Paths64> O(n), clear(n);
    double tan_t = std::tan(std::clamp(c.threshold, 1.0, 89.0) * PI_ / 180);
    parallel_for(n, [&](int i) {
        tick();
        clear[i] = offs(S[i], c.xy_gap);
        if (i == 0 || S[i].empty()) return;
        double allow = h[i] / tan_t;
        if (forced && !force[i].empty()) {      // enforcer: everything not carried by the layer below
            Paths64 f = opening(inter(diff(S[i], S[i - 1]), force[i]), 0.01);
            if (!f.empty()) O[i] = inter(inter(offs(f, c.width), S[i]), force[i]);
        }
        if (!c.enable) return;
        Paths64 o = drop_small(opening(diff(S[i], offs(S[i - 1], allow)), 0.01), 0.02);
        if (o.empty()) return;
        // Back to the whole unsupported strip, at least one line wide.
        o = inter(offs(o, std::max(allow, c.width)), S[i]);
        if (!block.empty()) o = diff(o, block[i]);
        O[i] = uni(O[i], o);
    });
    // Area reachable from the plate, when supports may not stand on the model.
    std::vector<Paths64> blocked(n);
    if (c.plate_only) {
        Paths64 acc;
        for (int i = 0; i < n; ++i) { acc = uni(acc, clear[i]); blocked[i] = acc; }
    }
    auto forbid = [&](int i) -> const Paths64& { return c.plate_only ? blocked[i] : clear[i]; };

    // First support layer under each overhang, leaving the vertical gap.
    std::vector<Paths64> top(n);
    for (int i = 1; i < n; ++i) {
        if (O[i].empty()) continue;
        int k = i - 1; double gap = h[i - 1];
        // The gap is made of whole layers: at least one when z_gap > 0.
        if (c.z_gap > 0) { double g = 0; while (k >= 0 && g + 1e-6 < c.z_gap) { g += h[k]; --k; } }
        (void)gap;
        if (k >= 0) top[k] = uni(top[k], O[i]);
    }

    // Tree: places from which a branch can no longer get around the part on its way down,
    // moving by one step per layer. Branches stay out of them as early as possible.
    std::vector<Paths64> trap(n);
    if (c.tree) for (int i = 0; i < n; ++i) {
        tick();
        double step = std::tan(c.branch_angle * PI_ / 180) * h[i];
        trap[i] = i ? uni(clear[i], offs(trap[i - 1], -step)) : clear[i];
        trap[i] = SimplifyPaths(trap[i], 0.05 * SC);
    }

    struct Node { Pt p; double d; };         // d: distance below the tip, mm
    std::vector<Node> nodes;
    std::vector<double> zt(n);               // top of each layer
    for (int i = 0; i < n; ++i) zt[i] = (i ? zt[i - 1] : 0) + h[i];
    Paths64 col;                             // grid supports: growing column
    std::vector<Paths64> recent;             // interface seeds of the layers above
    for (int i = n - 1; i >= 0; --i) {
        tick();
        recent.insert(recent.begin(), top[i]);
        if ((int)recent.size() > std::max(1, c.iface_layers)) recent.pop_back();
        Paths64 seeds; for (auto& r : recent) append(seeds, r);
        // Keeps a layer free above a model surface as well.
        Paths64 no = forbid(i);
        if (c.z_gap > 0 && i > 0 && !S[i - 1].empty()) no = uni(no, S[i - 1]);
        if (c.iface_layers > 0 && !seeds.empty()) out.iface[i] = opening(diff(uni(seeds), no), 0.05);

        if (!c.tree) {
            col = uni(col, top[i]);
            col = diff(col, forbid(i));
            col = drop_small(opening(col, 0.05), 0.1);
            out.base[i] = diff(i > 0 && c.z_gap > 0 ? diff(col, S[i - 1]) : col, out.iface[i]);
            continue;
        }
        // --- tree: new tips under this overhang
        Paths64 tips = diff(top[i], no);
        for (auto& isl : islands(tips)) {
            RegionIndex in(isl); Rect64 b = GetBounds(isl);
            int64_t st = su(c.tip_dist); int cnt = 0;
            for (int64_t y = (int64_t)std::floor((double)b.top / st) * st; y <= b.bottom; y += st)
                for (int64_t x = (int64_t)std::floor((double)b.left / st) * st; x <= b.right; x += st)
                    if (in.inside(Pt(x, y))) { nodes.push_back({Pt(x, y), 0}); ++cnt; }
            double per = 0; const Path64& o = isl[0];
            for (size_t k = 0; k < o.size(); ++k) {      // and along its outline
                const Pt &a = o[k], &e = o[(k + 1) % o.size()]; double l = dist(a, e);
                while (per <= l) {
                    double t = l > 0 ? per / l : 0;
                    nodes.push_back({Pt((int64_t)(a.x + t * (e.x - a.x)), (int64_t)(a.y + t * (e.y - a.y))), 0});
                    per += c.tip_dist * SC;
                }
                per -= l;
            }
        }
        double step = std::tan(c.branch_angle * PI_ / 180) * h[i] * SC;
        auto radius = [&](double d) { return std::min(c.branch_max_r, 0.5 * c.grow + d * std::tan(5 * PI_ / 180)); };
        // Merges, then moves every branch towards its closest neighbour.
        std::vector<char> dead(nodes.size(), 0);
        for (size_t a = 0; a < nodes.size(); ++a)
            if (!dead[a]) for (size_t b = a + 1; b < nodes.size(); ++b)
                if (!dead[b] && dist(nodes[a].p, nodes[b].p) < std::max(step, 0.3 * radius(nodes[a].d) * SC)) {
                    dead[b] = 1; nodes[a].d = std::max(nodes[a].d, nodes[b].d);
                }
        std::vector<Node> live; for (size_t a = 0; a < nodes.size(); ++a) if (!dead[a]) live.push_back(nodes[a]);
        Paths64 keep_out = offs(uni(no, trap[i]), 0.8 * c.grow, JoinType::Round);
        RegionIndex ko(keep_out), solid(forbid(i));
        std::vector<Node> next; Paths64 discs;
        for (size_t a = 0; a < live.size(); ++a) {
            Node nd = live[a];
            double bd = 18 * c.grow * SC; int bj = -1;
            for (size_t b = 0; b < live.size(); ++b)
                if (b != a) { double d = dist(nd.p, live[b].p); if (d < bd) { bd = d; bj = (int)b; } }
            if (bj >= 0 && nd.d > 0.6 * c.grow) {
                double m = std::min(step, bd / 2);
                Pt q(nd.p.x + (int64_t)((live[bj].p.x - nd.p.x) * m / bd), nd.p.y + (int64_t)((live[bj].p.y - nd.p.y) * m / bd));
                if (!ko.inside(q)) nd.p = q;
            }
            if (ko.inside(nd.p)) {                       // pushed away from the part
                double d; Pt q = nearest_on(keep_out, nd.p, &d);
                if (d > 1) {
                    double m = std::min(d + 0.01 * SC, step);
                    nd.p = Pt(nd.p.x + (int64_t)((q.x - nd.p.x) * m / d), nd.p.y + (int64_t)((q.y - nd.p.y) * m / d));
                }
            }
            if (solid.inside(nd.p)) continue;            // lands on the model
            // Wider foot over the first 1.5 mm (more with a large nozzle), for the adhesion.
            discs.push_back(circle(nd.p, radius(nd.d) + std::max(0.0, 1.5 * c.grow - (zt[i] - h[i]))));
            nd.d += h[i]; next.push_back(nd);
        }
        nodes = std::move(next);
        out.base[i] = drop_small(diff(diff(uni(discs), no), out.iface[i]), 0.15);
    }
    return out;
}
}  // namespace csl
