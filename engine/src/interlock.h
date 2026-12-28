// Two materials that hold on to each other (extras/interlock): around their border, bars of one cross bars of the other.
// All the bars of a level go the same way, those of the next level go across: neither material can slide out.
#pragma once
#include <set>
#include "multi.h"

namespace csl {
struct Interlock {
    double width, depth, skin, line, shell_up, shell_down;            // bars, distance to the border, what stays as it is near the surface

    // Bars number 0, 2, 4... of a level, over this zone.
    Paths64 bars(const Paths64& zone, long level) const {
        Rect64 b = GetBounds(zone); const double r = std::sqrt(0.5), s = level & 1 ? 1 : -1, w = width * SC; Paths64 out;
        double lo = 1e300, hi = -1e300, from = 1e300, to = -1e300;
        for (double x : {(double)b.left, (double)b.right}) for (double y : {(double)b.top, (double)b.bottom}) {
            double v = (x * s + y) * r, u = (x - y * s) * r; lo = std::min(lo, v); hi = std::max(hi, v); from = std::min(from, u); to = std::max(to, u); }
        for (long k = (long)std::floor(lo / (2 * w)); k * 2 * w < hi; ++k) {
            Path64 p; double v0 = k * 2 * w;
            for (auto [u, v] : {std::pair{from, v0}, {to, v0}, {to, v0 + w}, {from, v0 + w}}) p.emplace_back((int64_t)std::llround((u + v * s) * r), (int64_t)std::llround((v - u * s) * r));
            if (Area(p) < 0) std::reverse(p.begin(), p.end());
            out.push_back(std::move(p));
        }
        return out;
    }
    template <class For> void run(std::vector<Regions>& parts, const std::vector<Paths64>& S, const std::vector<double>& zs, const std::vector<double>& h, For&& each) const {
        const int n = (int)parts.size(); const std::vector<Regions> was = parts;
        each(n, [&](int i) {
            std::map<int, Paths64> near_; int a0 = i, a1 = i;
            while (a0 > 0 && zs[i] - zs[a0 - 1] < depth) --a0;
            while (a1 + 1 < n && zs[a1 + 1] - zs[i] < depth) ++a1;
            std::set<int> slots; for (int j = a0; j <= a1; ++j) for (auto& [s, p] : was[j]) slots.insert(s);
            if (slots.size() < 2 || S[i].empty()) return;
            Paths64 in = offs(S[i], -skin);
            for (int dir : {1, -1}) { double t = 0; for (int j = i + dir; !in.empty() && t + 1e-6 < (dir > 0 ? shell_up : shell_down); j += dir) { if (j < 0 || j >= n) { in.clear(); break; } in = inter(in, S[j]); t += h[j]; } }
            if (in.empty()) return;
            for (int j = a0; j <= a1; ++j) for (auto& [s, p] : was[j]) { auto& q = near_[s]; q.insert(q.end(), p.begin(), p.end()); }
            for (auto& [s, p] : near_) p = offs(uni(p), 0.05);
            const long level = (long)std::floor(zs[i] / width); Regions& R = parts[i];
            for (auto a = near_.begin(); a != near_.end(); ++a) for (auto b = std::next(a); b != near_.end(); ++b) {
                Paths64 touch = inter(a->second, b->second); if (touch.empty()) continue;
                Paths64 here; for (auto& [s, p] : R) if (s == a->first || s == b->first) here.insert(here.end(), p.begin(), p.end());
                Paths64 zone = opening(inter(inter(offs(touch, depth), in), uni(here)), width / 2); if (zone.empty()) continue;
                Paths64 one = inter(zone, bars(zone, level)), two = diff(zone, one);
                for (auto& [s, p] : R) if (s == a->first || s == b->first) p = diff(p, zone);
                put_region(R, a->first, std::move(one)); put_region(R, b->first, std::move(two));
            }
            clean_regions(R); Colorist::tidy(R, 0.42 * line);
        });
    }
};
}  // namespace csl
