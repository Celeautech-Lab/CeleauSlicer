// Part of class Plate: printing one plate with several filaments.
    std::vector<std::vector<int>> route; std::vector<std::vector<Change>> todo; std::vector<std::vector<int>> sup_of;
    std::vector<double> t_depth; std::vector<std::string> color; Change start{-1, 0}; int tower_top = -1;

    void set_filaments(const std::vector<Config>& s, const Config& c, const std::string& change, const std::string& initial) {
        if (s.size() < 2) return;
        if (s.size() > 16) throw std::runtime_error("at most 16 filaments");
        for (auto& k : s) { mc.slot.emplace_back(k); mc.type.push_back(k.s("filament_type")); color.push_back(k.s("filament_color")); }
        const std::string& f = c.s("flush"); size_t p = 0;
        while (p < f.size()) { size_t e = f.find(',', p); if (e == std::string::npos) e = f.size(); mc.flush.push_back(std::max(0.0, Config(("v=" + f.substr(p, e - p)).c_str()).d("v"))); p = e + 1; }
        if (mc.flush.size() != s.size() * s.size()) throw std::runtime_error("invalid purge volumes");
        mc.x = c.d("tower_x"); mc.y = c.d("tower_y"); mc.width = c.d("tower_width"); mc.brim = c.d("tower_brim"); mc.min_depth = c.d("tower_min_depth"); mc.speed = c.d("tower_speed");
        mc.prime = c.d("prime_volume"); mc.standby = c.d("standby_drop"); mc.change_time = c.d("change_time");
        mc.tower = c.b("tower_enable"); mc.nozzles = c.s("filament_system") == "nozzles"; mc.machine = c.s("filament_system") == "machine";
        mc.into_infill = c.b("flush_into_infill"); mc.into_support = c.b("flush_into_support"); mc.loop = c.b("series"); mc.others = (uint32_t)c.i("other_filaments");
        mc.bed_first = c.d("bed_temperature_first"); mc.bed_other = c.d("bed_temperature");
        mc.change = change; mc.initial = initial; multi = true;
        for (auto& o : oc) for (int k : {o.slot, o.wall_slot, o.infill_slot, o.sup_slot, o.iface_slot}) if (k >= (int)s.size()) throw std::runtime_error("a setting asks for a filament that does not exist");
    }

    static int wall_of(const Island& I, const ObjCfg& c) { return c.wall_slot >= 0 ? c.wall_slot : I.slot; }
    static int sparse_of(const Island& I, const ObjCfg& c) { return c.infill_slot >= 0 ? c.infill_slot : I.slot; }
    static bool rest_of(const Island& I) { return !(I.bridge.empty() && I.solid.empty() && I.top.empty() && I.iron.empty()); }
    int support_of(const ExPath& e, int i, int k) const { int s = sup_of[i][k]; const ObjCfg& c = oc[inst[k].obj]; return e.role == IFACE && c.iface_slot >= 0 ? c.iface_slot : s; }
    static double length(const ExPath& e) { double l = 0; for (size_t q = 1; q < e.p.size(); ++q) l += dist(e.p[q - 1], e.p[q]); return mm(l); }
    double tower_line() const { return 1.25 * oc[0].nozzle; }

    // Which filaments every layer needs, in which order, and where each purge goes.
    void plan_changes() {
        int L = (int)zb.size(), n = (int)mc.slot.size(), K = (int)inst.size();
        std::vector<uint32_t> use(L); sup_of.assign(L, std::vector<int>(K, 0));
        for (int i = 0; i < L; ++i) {
            std::vector<uint32_t> own(K); uint32_t all = 0;
            for (int k = 0; k < K; ++k) { if (i >= (int)so[inst[k].obj]->L.size()) continue; const ObjCfg& c = oc[inst[k].obj];
                for (auto& I : so[inst[k].obj]->L[i].isl) { if (!I.loops.empty() || !I.gaps.empty()) own[k] |= 1u << wall_of(I, c); if (!I.sparse.empty()) own[k] |= 1u << sparse_of(I, c); if (rest_of(I)) own[k] |= 1u << I.slot; }
                all |= own[k]; }
            for (int k = 0; k < K; ++k) { if (i >= (int)so[inst[k].obj]->L.size()) continue; const ObjCfg& c = oc[inst[k].obj]; auto& S = so[inst[k].obj]->L[i].support;
                uint32_t from = own[k] ? own[k] : all; int s = c.sup_slot >= 0 ? c.sup_slot : c.slot;       // a support without a filament of its own never costs a change
                if (c.sup_slot < 0 && from && !(from >> s & 1)) { s = 0; while (!(from >> s & 1)) ++s; }
                sup_of[i][k] = s; for (auto& e : S) use[i] |= 1u << support_of(e, i, k); }
            use[i] |= all;
        }
        std::vector<double> cost((size_t)n * n); for (int a = 0; a < n; ++a) for (int b = 0; b < n; ++b) cost[(size_t)a * n + b] = a == b ? 0 : 1 + mc.purge(a, b);
        route = Route(n, cost).solve(use, mc.loop);
        int f = 0; while (f < L && route[f].empty()) ++f;
        if (f == L) return;
        int at = route[f][0]; R.first_slot = at; todo.assign(L, {});
        double w = tower_line(), len = mc.width - 2 * w; std::vector<double> need(L, 0.0);
        if (mc.tower && len < 5) throw std::runtime_error("the purge tower is too narrow");
        auto block = [&](Change& c, int i) { if (!mc.tower || c.tower <= 0) return; c.rows = (int)std::ceil(c.tower / (line_area(w, h[i]) * len) - 1e-6); c.y0 = need[i]; need[i] += c.rows * line_spacing(w, h[i]); tower_top = std::max(tower_top, i); };
        int last = at; for (auto& o : route) if (!o.empty()) last = o.back();
        R.last_slot = last; start = Change{last, at};
        if (mc.loop) {                                                // what the previous part of the series left in the nozzle
            double v = 0; for (int a = 0; a < n; ++a) if (a != at && ((mc.others >> a & 1) || a == last)) v = std::max(v, mc.purge(a, at));
            if (v > 0) { start.machine = mc.machine ? v : 0; start.tower = mc.machine ? mc.prime : std::max(v, mc.prime); block(start, f); }
        }
        for (int i = f; i < L; ++i) {
            std::vector<std::array<int, 3>> free_; std::vector<double> vol; std::vector<int> meant;
            if (route[i].size() + (route[i].empty() ? 0 : route[i][0] != at) > 1 && (mc.into_infill || mc.into_support))
                for (int k = 0; k < K; ++k) { if (i >= (int)so[inst[k].obj]->L.size()) continue; auto& O = so[inst[k].obj]->L[i]; const ObjCfg& c = oc[inst[k].obj];
                    if (mc.into_infill) for (int q = 0; q < (int)O.isl.size(); ++q) for (int e = 0; e < (int)O.isl[q].sparse.size(); ++e) { free_.push_back({k, q, e}); vol.push_back(length(O.isl[q].sparse[e]) * O.isl[q].sparse[e].area); meant.push_back(sparse_of(O.isl[q], c)); }
                    if (mc.into_support) for (int e = 0; e < (int)O.support.size(); ++e) if (O.support[e].role == SUPPORT) { free_.push_back({k, -1, e}); vol.push_back(length(O.support[e]) * O.support[e].area); meant.push_back(support_of(O.support[e], i, k)); } }
            std::vector<char> used(free_.size(), 0);
            for (int s : route[i]) {
                if (s == at) continue;
                Change c{at, s}; double v = mc.purge(at, s), want = mc.machine ? v : std::max(0.0, v - mc.prime), got = 0;
                for (int pass = 0; pass < 2; ++pass) for (size_t e = 0; e < free_.size() && got < want; ++e)   // its own infill first
                    if (!used[e] && (pass ? meant[e] != s && mc.type[meant[e]] == mc.type[s] : meant[e] == s)) { used[e] = 1; got += vol[e]; c.take.push_back({free_[e][0], free_[e][1], free_[e][2]}); }
                c.machine = mc.machine ? std::max(0.0, v - got) : 0; c.tower = mc.machine || mc.nozzles ? mc.prime : std::max(mc.prime, v - got);
                block(c, i); todo[i].push_back(std::move(c)); at = s;
            }
        }
        t_depth.assign(L, 0); double d = std::max(0.0, mc.min_depth - 2 * w);
        for (int i = tower_top; i >= 0; --i) { d = std::max(d, need[i]); t_depth[i] = d; }
        fill_from.assign(L, 0); for (int i = 0; i < L; ++i) fill_from[i] = need[i];
        if (tower_top >= 0) { R.tower[0] = mc.x; R.tower[1] = mc.y; R.tower[2] = mc.width; R.tower[3] = t_depth[0] + 2 * w; R.tower[4] = zb[tower_top] + h[tower_top]; }
    }
    std::vector<double> fill_from;

    ExPath tower_path(Path64 p, int i) const { ExPath e; e.p = std::move(p); e.w = tower_line(); e.h = h[i]; e.area = line_area(e.w, h[i]) * oc[0].flow; e.role = TOWER; return e; }
    ExPath rows(double y, int count, int i) const {                   // serpentine along X
        double w = tower_line(), s = line_spacing(w, h[i]); int64_t a = su(mc.x + w), b = su(mc.x + mc.width - w); Path64 p;
        for (int r = 0; r < count; ++r) { int64_t yy = su(mc.y + w + y + (r + 0.5) * s); bool back = (r + i) % 2; p.emplace_back(back ? b : a, yy); p.emplace_back(back ? a : b, yy); }
        return tower_path(std::move(p), i);
    }
    // Outline of the tower, and what carries the purges of the layers above.
    void tower_base(int i, double zl) {
        double w = tower_line(), s = line_spacing(w, h[i]), D = t_depth[i] + 2 * w;
        auto ring = [&](double in) { int64_t a = su(mc.x + in), b = su(mc.x + mc.width - in), c = su(mc.y + in), d = su(mc.y + D - in); return tower_path({Pt(a, c), Pt(b, c), Pt(b, d), Pt(a, d)}, i); };
        if (i == 0) for (int k = (int)std::floor(mc.brim / s + 0.5); k > 0; --k) extrude(ring(w / 2 - k * s), Pt(0, 0), oc[0], i, zl, nullptr, true);
        extrude(ring(w / 2), Pt(0, 0), oc[0], i, zl, nullptr, true);
        double y = fill_from[i], left = t_depth[i] - y;
        if (left < w) return;
        if (i == 0) { extrude(rows(y, (int)std::floor(left / s + 1e-6), i), Pt(0, 0), oc[0], i, zl, nullptr); return; }
        double len = mc.width - 2 * w; int m = std::max(2, (int)std::ceil(len / 3.0)); Path64 p;
        for (int k = 0; k <= m; ++k) { int64_t x = su(mc.x + w + len * k / m), a = su(mc.y + w + y), b = su(mc.y + w + t_depth[i]); p.emplace_back(x, k % 2 ? b : a); p.emplace_back(x, k % 2 ? a : b); }
        extrude(tower_path(std::move(p), i), Pt(0, 0), oc[0], i, zl, nullptr);
    }
    // Nothing was printed since the last change (lines too short): it is taken back.
    void drop_unused_change() { if (!chg.empty() && chg.back().at == SIZE_MAX) { cur_slot = chg.back().from; chg.pop_back(); } }
    void change_here(Change c, int i, double zl) {
        cur_inst = -1; retract();
        double up = zl + std::max(fil().zhop, 0.6); ExPath block; if (c.rows) block = rows(c.y0, c.rows, i);
        push(mm((double)pos.x), mm((double)pos.y), up, pc.v_travel_z, pc.a_travel, 0, 0, 0, TRAVEL, 255, true); z = up;
        if (c.rows) { pos = block.p[0]; push(mm((double)pos.x), mm((double)pos.y), up, pc.v_travel, pc.a_travel, 0, 0, 0, TRAVEL, 255, true); }   // the ooze falls on the tower
        c.at = SIZE_MAX; c.layer = i; lost = true; drop_unused_change(); c.from = cur_slot; cur_slot = c.to; if (c.from != c.to) drawn = fil().retract;       // the one that comes was pulled back by its own length
        auto take = c.take; if (c.from != c.to) chg.push_back(std::move(c));
        if (block.p.size() > 1) extrude(block, Pt(0, 0), oc[0], i, zl, nullptr);
        for (size_t a = 0; a < take.size();) {                        // then the lines that nobody sees
            int k = take[a].inst; auto& in = inst[k]; auto& O = so[in.obj]->L[i]; std::vector<const ExPath*> v; cur_inst = k;
            for (; a < take.size() && take[a].inst == k; ++a) v.push_back(take[a].isl < 0 ? &O.support[take[a].idx] : &O.isl[take[a].isl].sparse[take[a].idx]);
            run_paths(v, Pt(su(in.dx), su(in.dy)), oc[in.obj], i, zl, nullptr);
        }
    }

    void toolpaths_multi() {
        plan_changes(); if (todo.empty()) return;
        seams.assign(inst.size(), {}); cur_slot = R.first_slot; Paths64 foot;
        if (tower_top >= 0) { double b = mc.brim, D = t_depth[0] + 2 * tower_line(); foot.push_back({Pt(su(mc.x - b), su(mc.y - b)), Pt(su(mc.x + mc.width + b), su(mc.y - b)), Pt(su(mc.x + mc.width + b), su(mc.y + D + b)), Pt(su(mc.x - b), su(mc.y + D + b))}); }
        auto skirts = skirt_paths(foot);
        auto brims = [&](int k) { cur_inst = k < 0 ? -1 : cur_inst; for (auto& [o, e] : skirts) if (o == k) { int save = cur_inst; cur_inst = -1; extrude(e, Pt(0, 0), oc[0], 0, zb[0] + h[0], nullptr); cur_inst = save; } };
        for (int i = 0; i < (int)zb.size(); ++i) {
            if (i % 8 == 0) progress(0.8 + 0.12 * i / zb.size());
            double zl = zb[i] + h[i]; size_t first = mv.size(); trail.clear(); cur_inst = -1; use(zb[i]);
            if (i <= tower_top) { tower_base(i, zl); if (i == 0 && start.rows) extrude(rows(start.y0, start.rows, i), Pt(0, 0), oc[0], i, zl, nullptr); }
            if (i == 0) brims(-1);
            std::set<std::array<int, 3>> taken; for (auto& c : todo[i]) for (auto& t : c.take) taken.insert({t.inst, t.isl, t.idx});
            std::vector<std::vector<Pt>> now(inst.size()); size_t ci = 0; std::vector<char> foot_done(inst.size(), 0);
            for (int s : route[i]) {
                if (s != cur_slot) change_here(todo[i][ci++], i, zl);
                struct Job { int inst; std::vector<const ExPath*> support; std::vector<std::pair<const Island*, int>> isl; std::vector<std::vector<const ExPath*>> sparse; };
                std::vector<Job> jobs;
                for (int k = 0; k < (int)inst.size(); ++k) {
                    if (i >= (int)so[inst[k].obj]->L.size()) continue;
                    const ObjLayer& L = so[inst[k].obj]->L[i]; const ObjCfg& c = cfg(inst[k].obj, i); Job j{k, {}, {}, {}};
                    for (int e = 0; e < (int)L.support.size(); ++e) if (support_of(L.support[e], i, k) == s && !taken.count({k, -1, e})) j.support.push_back(&L.support[e]);
                    for (int q = 0; q < (int)L.isl.size(); ++q) { const Island& I = L.isl[q]; std::vector<const ExPath*> v;
                        if (sparse_of(I, c) == s) for (int e = 0; e < (int)I.sparse.size(); ++e) if (!taken.count({k, q, e})) v.push_back(&I.sparse[e]);
                        int what = (wall_of(I, c) == s && !(I.loops.empty() && I.gaps.empty()) ? WALLS : 0) | (v.empty() ? 0 : SPARSES) | (I.slot == s && rest_of(I) ? REST : 0);
                        if (what) { j.isl.emplace_back(&I, what); j.sparse.push_back(std::move(v)); } }
                    if (!j.support.empty() || !j.isl.empty()) jobs.push_back(std::move(j));
                }
                while (!jobs.empty()) {
                    double best = 1e300; size_t bi = 0;
                    for (size_t q = 0; q < jobs.size(); ++q) { auto& in = inst[jobs[q].inst]; Pt a(su(in.dx), su(in.dy)); if (!jobs[q].isl.empty()) { auto& o = jobs[q].isl[0].first->anchor; a = Pt(a.x + o.x, a.y + o.y); } double d = dist(pos, a); if (d < best) { best = d; bi = q; } }
                    Job j = std::move(jobs[bi]); jobs.erase(jobs.begin() + bi);
                    int k = j.inst; auto& in = inst[k]; const ObjLayer& L = so[in.obj]->L[i]; const ObjCfg& c = cfg(in.obj, i); Pt off(su(in.dx), su(in.dy));
                    if (i == 0 && !foot_done[k]) { foot_done[k] = 1; brims(k); }
                    cur_inst = k; seam_dabs(in.obj, i, zl);
                    run_paths(j.support, off, c, i, zl, nullptr);
                    while (!j.isl.empty()) {
                        double b2 = 1e300; size_t w = 0;
                        for (size_t q = 0; q < j.isl.size(); ++q) { auto& a = j.isl[q].first->anchor; double d = dist(pos, Pt(a.x + off.x, a.y + off.y)); if (d < b2) { b2 = d; w = q; } }
                        island(*j.isl[w].first, L, c, i, zl, off, seams[k], now[k], j.isl[w].second, &j.sparse[w]);
                        j.isl.erase(j.isl.begin() + w); j.sparse.erase(j.sparse.begin() + w);
                    }
                }
            }
            for (size_t k = 0; k < now.size(); ++k) if (!now[k].empty()) seams[k] = std::move(now[k]);
            li.push_back({first, mv.size(), zl, h[i], 0, i});
        }
        cur_inst = -1; drop_unused_change(); R.last_slot = cur_slot; finish(); R.changes = (int)chg.size();
    }

    // ---- G-code of a change
    std::string fill_in(const std::string& text, const Change& c, int layer, size_t index) const {
        int a = std::max(0, c.from), b = c.to; auto num = [](double v, int dec) { Text q; q.num(v, dec); return q.s; };
        auto temp = [&](int s) { return num(layer <= 0 ? mc.slot[s].t_first : mc.slot[s].t_other, 0); };
        double z_ = zb[std::max(0, layer)] + h[std::max(0, layer)];
        const std::map<std::string, std::string> v = {
            {"previous_slot", std::to_string(a)}, {"next_slot", std::to_string(b)}, {"previous_number", std::to_string(a + 1)}, {"next_number", std::to_string(b + 1)},
            {"previous_temperature", temp(a)}, {"next_temperature", temp(b)}, {"previous_type", mc.type[a]}, {"next_type", mc.type[b]}, {"previous_color", color[a]}, {"next_color", color[b]},
            {"flush_volume", num(c.machine, 1)}, {"flush_length", num(c.machine / mc.slot[b].fil_area, 2)}, {"layer_num", std::to_string(std::max(0, layer) + 1)}, {"layer_z", num(z_, 3)},
            {"lift_z", num(std::min(z_ + 3, pc.max_z), 3)}, {"change_index", std::to_string(index)}, {"change_count", std::to_string(chg.size())}};
        std::string o; for (size_t p = 0; p < text.size();) {
            size_t q = text[p] == '{' ? text.find('}', p) : std::string::npos;
            if (q != std::string::npos) { auto it = v.find(text.substr(p + 1, q - p - 1)); if (it != v.end()) { o += it->second; p = q + 1; continue; } }
            o += text[p++]; }
        return o;
    }
    void initial_filament(Text& t) {
        R.slot_flush[start.to] += start.machine / mc.slot[start.to].fil_area; R.fil_mm += start.machine / mc.slot[start.to].fil_area;
        std::string g = fill_in(mc.initial, start, 0, 0); if (g.find_first_not_of(" \n\t") == std::string::npos) return;
        t << "; filament " << std::to_string(start.to + 1) << "\n" << g << "\nM109 S"; t.num(mc.slot[start.to].t_first, 0); t << "\nG90\nM83\nG92 E0\n";
    }
    void change_filament(Text& t, const Change& c, int layer) {
        size_t index = &c - chg.data() + 1; const PrintCfg &a = mc.slot[c.from], &b = mc.slot[c.to];
        double ta = layer ? a.t_other : a.t_first, tb = layer ? b.t_other : b.t_first;
        t << "; filament change " << std::to_string(c.from + 1) << " -> " << std::to_string(c.to + 1) << "\n" << fill_in(mc.change, c, layer, index) << "\n";
        if (mc.nozzles && mc.standby > 0) { t << "M104 T" << std::to_string(c.from) << " S"; t.num(std::max(0.0, ta - mc.standby), 0); t << "\n"; }
        // Always written: some machines purge at a temperature of their own.
        t << (mc.nozzles || std::abs(ta - tb) >= 1 ? "M109 S" : "M104 S"); t.num(tb, 0); t << "\nG90\nM83\nG92 E0\n";
        if (b.advance > 0 && (b.advance != a.advance || mc.nozzles)) advance(t, b.advance);
        R.slot_flush[c.to] += c.machine / b.fil_area; R.fil_mm += c.machine / b.fil_area;
    }
