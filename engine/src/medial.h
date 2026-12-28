// Centre lines of narrow zones (thin walls, gap fill), from a Voronoi diagram.
#pragma once
#include <boost/polygon/polygon.hpp>
#include <boost/polygon/voronoi.hpp>
#include <map>
#include "geom.h"

namespace csl {
struct WideLine { Path64 pts; std::vector<double> w; };  // w: local width in mm, one per point

inline std::vector<WideLine> medial_lines(const Paths64& zone_in, double wmin, double wmax, double min_len) {
    namespace bp = boost::polygon;
    using VD = bp::voronoi_diagram<double>;
    std::vector<WideLine> out;
    Paths64 zone = uni(SimplifyPaths(zone_in, 0.01 * SC));
    if (zone.empty()) return out;
    std::vector<bp::segment_data<int>> segs;
    for (auto& p : zone)
        for (size_t i = 0, n = p.size(); i < n; ++i) {
            const Pt &a = p[i], &b = p[(i + 1) % n];
            if (a != b) segs.emplace_back(bp::point_data<int>((int)a.x, (int)a.y), bp::point_data<int>((int)b.x, (int)b.y));
        }
    if (segs.size() < 3) return out;
    VD vd;
    bp::construct_voronoi(segs.begin(), segs.end(), &vd);
    RegionIndex in(zone);

    auto radius = [&](const VD::vertex_type* vx, const VD::cell_type* c) {
        const auto& s = segs[c->source_index()];
        double ax = s.low().x(), ay = s.low().y(), bx = s.high().x(), by = s.high().y();
        double dx = bx - ax, dy = by - ay;
        double t = std::clamp(((vx->x() - ax) * dx + (vx->y() - ay) * dy) / (dx * dx + dy * dy), 0.0, 1.0);
        return std::hypot(vx->x() - ax - t * dx, vx->y() - ay - t * dy);
    };
    struct Link { int a, b; double wa, wb; bool used = false; };
    std::vector<Link> links;
    std::vector<Pt> nodes; std::map<const VD::vertex_type*, int> id;
    auto node = [&](const VD::vertex_type* p) {
        auto [it, fresh] = id.try_emplace(p, (int)nodes.size());
        if (fresh) nodes.emplace_back((int64_t)p->x(), (int64_t)p->y());
        return it->second;
    };
    for (auto& e : vd.edges()) {
        if (!e.is_finite() || !e.is_primary() || &e > e.twin()) continue;
        const auto *p = e.vertex0(), *q = e.vertex1();
        Pt mid((int64_t)((p->x() + q->x()) / 2), (int64_t)((p->y() + q->y()) / 2));
        if (!in.inside(mid)) continue;
        double wa = 2 * mm(radius(p, e.cell())), wb = 2 * mm(radius(q, e.cell()));
        // An edge that runs into a corner loses its width along its length: not a centre line.
        double len = std::hypot(p->x() - q->x(), p->y() - q->y()) / SC;
        if (len > 1e-6 && std::abs(wa - wb) / len > 1.0) continue;
        if (std::max(wa, wb) <= wmin || std::min(wa, wb) >= wmax) continue;
        // On a wedge, keeps only the stretch whose width can be printed.
        auto cut = [&](double limit) {
            double t = (limit - wa) / (wb - wa);
            nodes.emplace_back((int64_t)(p->x() + t * (q->x() - p->x())), (int64_t)(p->y() + t * (q->y() - p->y())));
            return (int)nodes.size() - 1;
        };
        int na = wa < wmin ? cut(wmin) : wa > wmax ? cut(wmax) : node(p);
        int nb = wb < wmin ? cut(wmin) : wb > wmax ? cut(wmax) : node(q);
        links.push_back({na, nb, std::clamp(wa, wmin, wmax), std::clamp(wb, wmin, wmax)});
    }
    std::vector<std::vector<int>> adj(nodes.size());
    for (int i = 0; i < (int)links.size(); ++i) { adj[links[i].a].push_back(i); adj[links[i].b].push_back(i); }
    auto walk = [&](int n0, int l0) {
        WideLine wl; int n = n0, l = l0;
        while (l >= 0) {
            Link& k = links[l]; k.used = true;
            bool fwd = k.a == n;
            if (wl.pts.empty()) { wl.pts.push_back(nodes[n]); wl.w.push_back(fwd ? k.wa : k.wb); }
            n = fwd ? k.b : k.a;
            // The width changes by steps of 0.05 mm at most.
            Pt from = wl.pts.back(); double w0 = wl.w.back(), w1 = fwd ? k.wb : k.wa;
            for (int s = 1, m = std::max(1, (int)std::ceil(std::abs(w1 - w0) / 0.05)); s <= m; ++s) {
                double t = double(s) / m;
                wl.pts.emplace_back((int64_t)(from.x + t * (nodes[n].x - from.x)), (int64_t)(from.y + t * (nodes[n].y - from.y)));
                wl.w.push_back(w0 + t * (w1 - w0));
            }
            l = -1;
            if (adj[n].size() == 2) for (int c : adj[n]) if (!links[c].used) l = c;
        }
        double len = 0; for (size_t i = 1; i < wl.pts.size(); ++i) len += dist(wl.pts[i - 1], wl.pts[i]);
        if (mm(len) >= min_len) {
            for (auto& w : wl.w) w = std::clamp(w, wmin, wmax);
            out.push_back(std::move(wl));
        }
    };
    for (int n = 0; n < (int)nodes.size(); ++n)
        if (adj[n].size() != 2) for (int l : adj[n]) if (!links[l].used) walk(n, l);
    for (int l = 0; l < (int)links.size(); ++l) if (!links[l].used) walk(links[l].a, l);  // closed rings
    return out;
}
}  // namespace csl
