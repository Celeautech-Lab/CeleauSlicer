// Part of class Plate: the flow never changes faster than pc.surge, in mm3/s2 (extras/even_flow). Between two lines drawn
// without a stop, the faster one is slowed near the other. Speeds are only lowered; long lines are split.
    void even_flow() {
        std::vector<Move> out; out.reserve(mv.size() + mv.size() / 4); const double S = pc.surge;
        std::vector<size_t> to(mv.size() + 1); std::vector<char> cut(mv.size() + 1, 0);                   // new rank of each move; first moves of layers and changes
        for (auto& l : li) { cut[l.first] = 1; cut[l.last] = 1; } for (auto& c : chg) if (c.at < mv.size()) cut[c.at] = 1;
        // From one wall to the next without retracting: the pressure stays.
        auto hop = [&](size_t i) { return i > 0 && mv[i].role == TRAVEL && mv[i].e == 0 && std::abs(mv[i].z - mv[i - 1].z) < 1e-4 && std::hypot(mv[i].x - mv[i - 1].x, mv[i].y - mv[i - 1].y) < 3; };
        auto lined = [&](size_t i) { return i > 0 && mv[i].role != TRAVEL && mv[i].e > 0 && std::hypot(mv[i].x - mv[i - 1].x, mv[i].y - mv[i - 1].y) > 1e-4; };
        for (size_t a = 0; a < mv.size();) {
            if (!lined(a)) { to[a] = out.size(); out.push_back(mv[a++]); continue; }
            size_t b = a + 1; while (b < mv.size() && (lined(b) || hop(b)) && !cut[b] && mv[b].slot == mv[a].slot) ++b;
            while (!lined(b - 1)) --b;
            const size_t n = b - a; const double fa = fil(mv[a]).fil_area;
            std::vector<double> L(n), V(n), q(n), B(n + 1, 1e300);
            for (size_t i = 0; i < n; ++i) { const Move &m = mv[a + i], &p = mv[a + i - 1]; L[i] = std::sqrt((m.x - p.x) * (m.x - p.x) + (m.y - p.y) * (m.y - p.y) + (m.z - p.z) * (m.z - p.z)); V[i] = m.e * fa; q[i] = V[i] > 0 ? m.v * V[i] / L[i] : 1e300; }
            for (size_t i = 0; i < n; ++i) { B[i] = std::min(B[i], i ? q[i] : 1e300); if (i + 1 < n) B[i + 1] = std::min(B[i + 1], q[i]); }
            for (size_t i = n; i-- > 0;) if (B[i + 1] < 1e299) B[i] = std::min(B[i], std::sqrt(B[i + 1] * B[i + 1] + 2 * S * V[i]));
            for (size_t i = 0; i < n; ++i) if (B[i] < 1e299) B[i + 1] = std::min(B[i + 1], std::sqrt(B[i] * B[i] + 2 * S * V[i]));
            for (size_t i = 0; i < n; ++i) {
                const Move m = mv[a + i], p = mv[a + i - 1]; to[a + i] = out.size(); if (V[i] <= 0) { out.push_back(m); continue; }
                double from = std::min(B[i], q[i]), end = std::min(B[i + 1], q[i]), top = q[i];
                if (from > 0.97 * top && end > 0.97 * top) { out.push_back(m); continue; }
                double up = (top * top - from * from) / (2 * S), down = (top * top - end * end) / (2 * S);
                if (up + down > V[i]) { top = std::sqrt(std::max({(2 * S * V[i] + from * from + end * end) / 2, from * from, end * end})); up = std::clamp((top * top - from * from) / (2 * S), 0.0, V[i]); down = V[i] - up; }
                std::vector<std::pair<double, double>> part;                        // volume, flow
                auto ramp = [&](double u, double v, double vol) {
                    if (vol <= 1e-9) return; int k = std::max(1, std::min({12, (int)std::ceil(std::abs(v - u) / (0.08 * q[i])), (int)(vol / V[i] * L[i] / 0.5)})); double was = 0;
                    for (int s = 1; s <= k; ++s) { double f0 = u + (v - u) * (s - 1) / k, f1 = u + (v - u) * s / k, at = s == k ? vol : std::abs(f1 * f1 - u * u) / (2 * S); part.emplace_back(at - was, (f0 + f1) / 2); was = at; } };
                ramp(from, top, up); if (V[i] - up - down > 1e-9) part.emplace_back(V[i] - up - down, top); ramp(top, end, down);
                double done = 0;
                for (size_t s = 0; s < part.size(); ++s) {
                    done += part[s].first; const double t = s + 1 == part.size() ? 1 : done / V[i]; Move k = m;
                    k.x = (float)(p.x + t * (m.x - p.x)); k.y = (float)(p.y + t * (m.y - p.y)); k.z = (float)(p.z + t * (m.z - p.z));
                    k.e = (float)(m.e * part[s].first / V[i]); k.v = (float)std::min<double>(m.v, std::max(0.02, part[s].second * L[i] / V[i])); out.push_back(k);
                }
            }
            a = b;
        }
        to[mv.size()] = out.size();
        for (auto& l : li) { l.first = to[l.first]; l.last = to[l.last]; } for (auto& c : chg) if (c.at < to.size()) c.at = to[c.at];
        mv = std::move(out);
    }
