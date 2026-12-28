// CeleauSlicer engine: ordering, motion planning, G-code writing and C interface.
// Copyright (c) 2026 Antoine Navarro EI - PolyForm Noncommercial 1.0.0
#include <cstring>
#include <random>
#include <set>
#include "arcs.h"
#include "pack.h"
#include "brick.h"
#include "trees.h"
#include "thick.h"
#include "hits.h"
#include "plate.h"
#include "simplify.h"
#include "viewer.h"

#if defined(_WIN32)
#define API extern "C" __declspec(dllexport)
#else
#define API extern "C" __attribute__((visibility("default")))
#endif

namespace csl {
static const char* ROLE_NAMES[] = {"External perimeter", "Perimeter", "Overhang perimeter", "Solid infill",
    "Top solid infill", "Bridge infill", "Internal infill", "Gap fill", "Support material",
    "Support material interface", "Skirt/Brim", "Ironing", "Prime tower", "Travel"};

struct Move {
    float x, y, z, v, a;    // target (mm), speed (mm/s), acceleration (mm/s2)
    float e;                // filament (mm), 0 for a travel
    float w, h;
    uint8_t role, fan, slot; // fan in percent, filament
    int16_t inst;
    bool fixed;             // speed not lowered by the layer cooling
    float len, t;
    uint8_t hang;           // share of the way to the fan of the overhangs, percent
};

struct PrintCfg {
    double fil_area, max_flow, retract, v_retract, v_deretract, zhop, retract_min, wipe, v_travel, v_travel_z;
    double extra, extra_from;                 // extras/restart_extra
    double coast;                             // extras/coast
    double own_v[TRAVEL] = {};                // extras/material_own: speeds that this filament decides, with several of them
    double a_def, a_outer, a_first, a_travel, a_bridge, a_top, scv, max_z;
    double fan_min, fan_max, fan_bridge, slow_time, fan_time, min_speed; int fan_off;
    double t_first, t_other, b_first, b_other, skirt_dist, w_skirt, advance, flow, bed_x, bed_y, left, front; bool round_bed; double shield = 0; int skirt_loops; bool klipper, exclude, rel_wait;
    enum Flavor { KLIPPER, MARLIN, REPRAP, SMOOTHIE, REPETIER } flavor = MARLIN; bool labels = false;      // M486
    double arc = 0;                           // extras/arcs: largest distance to the real path, 0 = no arc
    double surge = 0;                         // extras/even_flow: change of the flow, mm3/s2
    std::string between;    // custom G-code before each layer
    bool hop_slope = false; // extras/zhop_ramp
    bool one_by_one = false, feet_first = false; double head_radius = 0, head_height = 0;      // extras/one_by_one
    double tall_from = 0, tall_full = 0, tall_min = 1;      // extras/tall_slow
    double tall(double z) const { return tall_from <= 0 || z <= tall_from ? 1 : z >= tall_full ? tall_min : 1 - (1 - tall_min) * (z - tall_from) / (tall_full - tall_from); }
    explicit PrintCfg(const Config& c) {
        double d = c.d("filament_diameter"); fil_area = PI_ * d * d / 4;
        if (!(d > 0.1)) throw std::runtime_error("invalid filament diameter");
        max_flow = c.d("max_volumetric_speed");
        retract = c.d("retraction_length"); v_retract = c.d("retraction_speed"); v_deretract = c.d("deretraction_speed");
        extra = c.d("restart_extra", 0); extra_from = c.d("restart_extra_from", 0); coast = c.d("coast_volume", 0);
        const std::string own = c.s("own_keys", "");
        const std::pair<const char*, Role> speeds[] = {{"outer_wall_speed", OUTER}, {"inner_wall_speed", INNER}, {"overhang_speed", OVERHANG}, {"solid_infill_speed", SOLID}, {"top_surface_speed", TOP}, {"bridge_speed", BRIDGE},
            {"infill_speed", SPARSE}, {"gap_fill_speed", GAP}, {"support_speed", SUPPORT}, {"support_interface_speed", IFACE}, {"ironing_speed", IRON}};
        for (auto& [k, role] : speeds) if ((";" + own + ";").find(std::string(";") + k + ";") != std::string::npos) own_v[role] = c.d(k);
        zhop = c.d("z_hop"); retract_min = c.d("retraction_min_travel"); wipe = c.d("wipe_distance");
        v_travel = c.d("travel_speed"); v_travel_z = c.d("travel_speed_z");
        a_def = c.d("default_acceleration"); a_outer = c.d("outer_wall_acceleration"); a_first = c.d("first_layer_acceleration");
        a_travel = c.d("travel_acceleration"); a_bridge = c.d("bridge_acceleration"); a_top = c.d("top_surface_acceleration");
        scv = c.d("square_corner_velocity"); max_z = c.d("bed_z"); bed_x = c.d("bed_x"); bed_y = c.d("bed_y");
        left = c.d("bed_left", 0); front = c.d("bed_front", 0); round_bed = c.b("bed_round", false);       // extras/bed_shape
        fan_min = c.d("fan_min"); fan_max = c.d("fan_max"); fan_bridge = c.d("fan_bridge"); fan_off = c.i("fan_off_layers");
        slow_time = c.d("slow_layer_time"); fan_time = c.d("fan_layer_time"); min_speed = c.d("min_print_speed");
        t_first = c.d("nozzle_temperature_first"); t_other = c.d("nozzle_temperature");
        b_first = c.d("bed_temperature_first"); b_other = c.d("bed_temperature");
        hop_slope = c.s("z_hop_type", "straight") == "slope";
        one_by_one = c.b("one_by_one", false); feet_first = c.b("first_layers_first", false); head_radius = c.d("head_radius", 0); head_height = c.d("head_height", 0);
        tall_from = c.d("tall_from", 0); tall_full = c.d("tall_full", 0); tall_min = std::clamp(c.d("tall_percent", 100) / 100, 0.05, 1.0);
        flow = c.d("flow_ratio"); advance = c.d("pressure_advance"); skirt_loops = c.i("skirt_loops"); skirt_dist = c.d("skirt_distance"); w_skirt = c.d("first_layer_width");
        if (c.b("draft_shield", false)) { shield = c.d("draft_shield_height", 0); if (shield <= 0) shield = 1e9; skirt_loops = std::max(skirt_loops, 1); }     // extras/draft_shield
        { const std::string f = c.s("gcode_flavor"); flavor = f == "klipper" ? KLIPPER : f == "reprap" ? REPRAP : f == "smoothie" ? SMOOTHIE : f == "repetier" ? REPETIER : MARLIN; klipper = flavor == KLIPPER; }
        labels = !klipper && c.b("object_labels", false); arc = c.b("arc_fitting", false) ? std::clamp(c.d("arc_tolerance", 0.02), 0.002, 1.0) : 0; surge = c.d("flow_change", 0);
         exclude = klipper && c.b("exclude_objects");
        for (double v : {v_retract, v_deretract, v_travel, v_travel_z, a_def, a_travel, scv})
            if (!(v > 0)) throw std::runtime_error("speeds and accelerations must be positive");
    }
};

// Trapezoidal planner with look-ahead over [first, last); fills Move::t.
static double plan(std::vector<Move>& m, size_t first, size_t last, double scv, float x, float y, float z) {
    size_t n = last - first; if (!n) return 0;
    std::vector<double> vj(n + 1, 0.0);          // squared junction speeds
    double px = 0, py = 0, pv = 0; bool have = false;
    for (size_t i = 0; i < n; ++i) {
        Move& k = m[first + i];
        double dx = k.x - x, dy = k.y - y, dz = k.z - z, l = std::sqrt(dx * dx + dy * dy + dz * dz);
        k.len = (float)(l > 1e-6 ? l : std::abs(k.e)); x = k.x; y = k.y; z = k.z;
        if (l <= 1e-6) { have = false; continue; }
        double ux = dx / l, uy = dy / l;
        if (have) {
            double c = std::clamp(-(ux * px + uy * py), -1.0, 1.0);   // cos of the angle between the moves
            double v2;
            if (c > 0.999999) v2 = 0;
            else {
                double s = std::sqrt(0.5 * (1 - c));                  // sin(theta/2)
                double jd = scv * scv * (std::sqrt(2.0) - 1) / k.a;
                v2 = s > 0.999999 ? 1e18 : jd * k.a * s / (1 - s);
            }
            vj[i] = std::min({v2, pv * pv, double(k.v) * k.v});
        }
        have = std::abs(dz) < 1e-6 || l > 5 * std::abs(dz); px = ux; py = uy; pv = k.v;
    }
    for (size_t i = n; i-- > 0;) { Move& k = m[first + i]; vj[i] = std::min(vj[i], vj[i + 1] + 2 * k.a * k.len); }
    double total = 0;
    for (size_t i = 0; i < n; ++i) {
        Move& k = m[first + i]; double l = k.len, a = k.a, v = k.v;
        if (l <= 0) { k.t = 0; continue; }
        vj[i + 1] = std::min(vj[i + 1], vj[i] + 2 * a * l);
        double v0 = std::sqrt(vj[i]), v1 = std::sqrt(vj[i + 1]);
        double vp = std::min(v, std::sqrt((2 * a * l + vj[i] + vj[i + 1]) / 2));
        vp = std::max({vp, v0, v1});
        double la = (vp * vp - vj[i]) / (2 * a), ld = (vp * vp - vj[i + 1]) / (2 * a);
        k.t = (float)((vp - v0) / a + (vp - v1) / a + std::max(0.0, l - la - ld) / vp);
        total += k.t;
    }
    return total;
}

// How the plate handles several filaments.
struct MultiCfg {
    std::vector<PrintCfg> slot; std::vector<std::string> type;       // one per filament of the project
    std::vector<double> flush;                                        // mm3 from a (row) to b (column)
    double x = 0, y = 0, width = 0, brim = 0, min_depth = 0, speed = 0, prime = 0, standby = 0, change_time = 0, bed_first = 0, bed_other = 0;
    bool tower = false, machine = false, nozzles = false, into_infill = false, into_support = false, loop = false;
    uint32_t others = 0;                                              // filaments that may be in the nozzle when the part starts
    std::string change, initial;
    double purge(int a, int b) const { return a == b || nozzles ? 0 : flush[a * slot.size() + b]; }
};
struct Take { int inst, isl, idx; };                                  // infill (isl >= 0) or support line that absorbs a purge
struct Change { int from, to; double machine = 0, tower = 0, y0 = 0; int rows = 0; size_t at = 0; int layer = 0; std::vector<Take> take; };

struct Inst { int obj; double dx, dy; std::string name; };
struct LayerInfo { size_t first, last; double z, h, time; int own = 0; double share = 1; };       // own: rank of the layer in what is being printed; share: part of a layer that it is worth, when the objects have layers of their own

struct Result {
    std::string gcode, error, warnings;
    std::vector<float> view;       // 12 floats per move, see csl_moves
    std::vector<float> layers;     // z, height, time, first move, last move
    double time = 0, fil_mm = 0, height = 0; double role_mm3[TRAVEL] = {}, role_t[TRAVEL + 1] = {};
    double slot_mm[16] = {}, slot_tower[16] = {}, slot_flush[16] = {}, tower[5] = {}; int changes = 0, first_slot = 0, last_slot = 0;
    double contact = 0; float bounds[6] = {};
};

struct Text {                      // fast fixed-point formatting, no locale
    std::string s;
    void num(double v, int dec) {
        static const int64_t P[] = {1, 10, 100, 1000, 10000, 100000};
        int64_t q = (int64_t)std::llround(v * P[dec]);
        if (q < 0) { s += '-'; q = -q; }
        s += std::to_string(q / P[dec]);
        int64_t f = q % P[dec];
        if (f) { char b[8]; int n = dec; for (int i = dec; i-- > 0;) { b[i] = char('0' + f % 10); f /= 10; }
                 while (n > 0 && b[n - 1] == '0') --n; s += '.'; s.append(b, n); }
    }
    Text& operator<<(const char* t) { s += t; return *this; }
    Text& operator<<(const std::string& t) { s += t; return *this; }
};

class Plate {
public:
    // Settings of the plate that change on the way up (slicer/bench.py): from the height z on, those of the first filament.
    struct Step { double z; PrintCfg c; };
    std::vector<Step> steps; std::vector<PrintCfg> whole;
    void use(double zb) {                    // zb: bottom of the layer; negative: the settings of the plate again
        if (steps.empty()) return;
        if (whole.empty()) { whole.push_back(pc); if (multi) whole.push_back(mc.slot[0]); }
        const Step* s = nullptr; if (zb >= 0) for (auto& q : steps) if (q.z <= zb + 1e-6) s = &q;
        pc = s ? s->c : whole[0]; if (multi) mc.slot[0] = s ? s->c : whole[1];
    }
    PrintCfg pc; MultiCfg mc; std::vector<Colors> colors; std::vector<ObjCfg> oc; std::vector<std::vector<Range>> ranges; std::vector<Mesh> mesh; std::vector<Inst> inst;
    std::vector<std::vector<Volume>> vols; std::vector<std::vector<Dab>> paint;
    std::vector<double> zb, h; std::vector<std::unique_ptr<SlicedObj>> so;
    std::vector<std::vector<double>> own_zb, own_h;  // layers of each object, when they are not the same; empty otherwise
    const std::vector<double>& zs(int obj) const { return own_zb.empty() ? zb : own_zb[obj]; }
    const std::vector<double>& hs(int obj) const { return own_h.empty() ? h : own_h[obj]; }
    std::function<void(double)> progress; Result& R;
    std::vector<Move> mv; std::vector<LayerInfo> li;
    // Head state
    Pt pos{0, 0}; double z = 0; bool retracted = true; Path64 trail; int cur_inst = -1, cur_slot = 0; bool multi = false, lost = false; double drawn = -1; size_t since = 0;      // filament pulled back (negative: by the start G-code), first move after it
    std::vector<Change> chg; std::mt19937 rng{12345};
    std::vector<std::vector<Pt>> seams; std::vector<std::pair<Pt, double>> seam_here;

    Plate(const Config& c, Result& r) : pc(c), R(r) {}

    void slice_all() {
        so.resize(mesh.size());
        double total = 0; for (auto& m : mesh) total += (double)count((int)(&m - mesh.data())) * 3;
        std::atomic<int> done{0}; std::mutex mu;
        for (size_t k = 0; k < mesh.size(); ++k) {
            so[k] = std::make_unique<SlicedObj>();
            int n = count((int)k); const auto &Z = zs((int)k), &H = hs((int)k);
            std::vector<double> a(Z.begin(), Z.begin() + n), b(H.begin(), H.begin() + n);
            ObjectSlicer s(oc[k], ranges[k], a, b, *so[k], [&] {
                int d = ++done;
                if (d % 16 == 0) { std::lock_guard<std::mutex> l(mu); progress(std::min(0.8, 0.8 * d / std::max(1.0, total))); }
            });
            if (oc[k].curve.on()) s.around = neighbours(k);
            s.run(mesh[k], vols[k], paint[k], colors[k]);
            if (!so[k]->curved.empty() || so[k]->stepped_mm2 > 0) { Text w; w << "curved:" << std::to_string(k) << ":"; w.num(so[k]->curved_mm2, 1); w << ":"; w.num(so[k]->stepped_mm2, 1); R.warnings += w.s + "\n"; }
            if (!multi) lay_bricks(oc[k], *so[k], H);
            if (oc[k].trees) grow_trees(oc[k], *so[k], b, [&] { progress(0.8); });
            else if (oc[k].every > 1) thick_infill(oc[k], *so[k], a, b);
            if (so[k]->repaired) R.warnings += "mesh:" + std::to_string(k) + "\n";
            for (auto& t : so[k]->trouble) { Text w; w << (t.island ? "float:" : "hang:") << std::to_string(k) << ":"; w.num(t.z, 3); w << ":"; w.num(t.area, 2); R.warnings += w.s + "\n"; }
        }
        R.contact = 0;
        for (auto& i : inst) R.contact += so[i.obj]->contact_mm2;
    }
    // Other objects within reach of the head, as each copy of object k sees them.
    std::vector<Around> neighbours(size_t k) const {
        auto box = [&](const Mesh& m) { std::array<double, 4> b{1e300, 1e300, -1e300, -1e300}; for (auto& v : m.v) { b[0] = std::min(b[0], v[0]); b[1] = std::min(b[1], v[1]); b[2] = std::max(b[2], v[0]); b[3] = std::max(b[3], v[1]); } return b; };
        std::vector<std::array<double, 4>> all; for (auto& m : mesh) all.push_back(box(m));
        const double far_ = oc[k].curve.tip + oc[k].curve.reach / oc[k].curve.cone + 1; std::vector<Around> out; std::set<std::tuple<int, int64_t, int64_t>> seen;
        for (size_t a = 0; a < inst.size(); ++a) if (inst[a].obj == (int)k) for (size_t b = 0; b < inst.size(); ++b) if (a != b) {
            const auto &p = all[k], &q = all[inst[b].obj]; double dx = inst[b].dx - inst[a].dx, dy = inst[b].dy - inst[a].dy;
            if (q[0] + dx > p[2] + far_ || q[2] + dx < p[0] - far_ || q[1] + dy > p[3] + far_ || q[3] + dy < p[1] - far_) continue;
            if (seen.insert({inst[b].obj, std::llround(dx * 100), std::llround(dy * 100)}).second) out.push_back({&mesh[inst[b].obj], dx, dy});
        }
        return out;
    }
    const ObjCfg& cfg(int obj, int i) const { return config_at(oc[obj], ranges[obj], zs(obj)[i] + hs(obj)[i] / 2); }
    int count(int obj) const {
        const auto &Z = zs(obj), &H = hs(obj);
        int n = 0; while (n < (int)Z.size() && Z[n] + H[n] / 2 < mesh[obj].zmax) ++n; return n;
    }

    // ------------------------------------------------------------ motion
    double accel(Role r, int layer, double top) const {
        if (layer == 0) return pc.a_first > 0 ? pc.a_first : pc.a_def;
        double tall = pc.tall(top);
        double a = r == OUTER || r == OVERHANG ? pc.a_outer : r == BRIDGE ? pc.a_bridge : r == TOP || r == IRON ? pc.a_top : 0;
        return (a > 0 ? a : pc.a_def) * tall;
    }
    void push(double x, double y, double zz, double v, double a, double e, double w, double hh, int role, int fan, bool fixed) {
        mv.push_back({(float)x, (float)y, (float)zz, (float)v, (float)a, (float)e, (float)w, (float)hh, (uint8_t)role, (uint8_t)fan, (uint8_t)cur_slot, (int16_t)cur_inst, fixed, 0, 0});
    }
    // Way from a to b that follows the inner contours instead of crossing the walls.
    static bool detour(const RegionIndex& in, const Pt& a, const Pt& b, Path64& way) {
        way = {a, b};
        double straight = dist(a, b);
        for (auto& c : in.around) {
            struct Hit { double t; size_t i; Pt p; };
            std::vector<Hit> hits; size_t n = c.size();
            Pt s = way[way.size() - 2], e = way.back();
            double dx = double(e.x - s.x), dy = double(e.y - s.y);
            for (size_t i = 0; i < n; ++i) {
                const Pt &u = c[i], &v = c[(i + 1) % n];
                double ex = double(v.x - u.x), ey = double(v.y - u.y), det = dx * ey - dy * ex;
                if (std::abs(det) < 1) continue;
                double wx = double(u.x - s.x), wy = double(u.y - s.y);
                double t = (wx * ey - wy * ex) / det, r = (wx * dy - wy * dx) / det;
                if (t > 1e-6 && t < 1 - 1e-6 && r >= 0 && r < 1) hits.push_back({t, i, Pt((int64_t)(s.x + t * dx), (int64_t)(s.y + t * dy))});
            }
            if (hits.size() < 2) continue;
            auto [lo, hi] = std::minmax_element(hits.begin(), hits.end(), [](const Hit& x, const Hit& y) { return x.t < y.t; });
            Path64 f{lo->p}, g{lo->p};
            for (size_t k = lo->i; k != hi->i; k = (k + 1) % n) f.push_back(c[(k + 1) % n]);
            for (size_t k = lo->i; k != hi->i; k = (k + n - 1) % n) g.push_back(c[k]);
            f.push_back(hi->p); g.push_back(hi->p);
            auto len = [](const Path64& p) { double l = 0; for (size_t i = 1; i < p.size(); ++i) l += dist(p[i - 1], p[i]); return l; };
            Path64& best = len(f) < len(g) ? f : g;
            way.pop_back(); way.insert(way.end(), best.begin(), best.end()); way.push_back(e);
        }
        // Cuts the corners that can be cut without leaving the part.
        Path64 out{way[0]};
        for (size_t i = 0; i + 1 < way.size();) {
            size_t j = std::min(way.size() - 1, i + 40);
            while (j > i + 1 && in.crosses(way[i], way[j])) --j;
            if (in.crosses(way[i], way[j])) return false;
            out.push_back(way[j]); i = j;
        }
        double l = 0; for (size_t i = 1; i < out.size(); ++i) l += dist(out[i - 1], out[i]);
        way = std::move(out);
        return l < 3 * straight + 5 * SC && l < 120 * SC;
    }
    void travel(const Pt& to, double zl, const RegionIndex* same, const Pt& off) {
        if (mv.empty() || lost) {        // unknown position (homing, ejection, filament change): lift, move, then lower
            double up = lost && !mv.empty() ? zl + std::max(fil().zhop, 0.6) : std::max(2.0, zl + fil().zhop); lost = false;
            if (!chg.empty() && chg.back().at == SIZE_MAX) chg.back().at = mv.size();
            push(mm((double)to.x), mm((double)to.y), up, pc.v_travel_z, pc.a_travel, 0, 0, 0, TRAVEL, 255, true);
            push(mm((double)to.x), mm((double)to.y), up, pc.v_travel, pc.a_travel, 0, 0, 0, TRAVEL, 255, true);
            push(mm((double)to.x), mm((double)to.y), zl, pc.v_travel_z, pc.a_travel, 0, 0, 0, TRAVEL, 255, true);
            pos = to; z = zl; unretract(); return;
        }
        double d = mm(dist(pos, to));
        if (d < 0.02 && std::abs(z - zl) < 1e-6 && !retracted) return;
        bool free_ = same && d < 60 && same->inside(Pt(pos.x - off.x, pos.y - off.y)) &&
                     !same->crosses(Pt(pos.x - off.x, pos.y - off.y), Pt(to.x - off.x, to.y - off.y));
        if (same && !free_ && !retracted && d > fil().retract_min && std::abs(z - zl) < 1e-6 && !same->around.empty()) {
            Pt a(pos.x - off.x, pos.y - off.y), b(to.x - off.x, to.y - off.y); Path64 way;
            if (same->inside(a) && same->inside(b) && detour(*same, a, b, way)) {
                for (size_t i = 1; i < way.size(); ++i)
                    push(mm((double)(way[i].x + off.x)), mm((double)(way[i].y + off.y)), z, pc.v_travel, pc.a_travel, 0, 0, 0, TRAVEL, 255, true);
                pos = to; return;
            }
        }
        if (!retracted && d > fil().retract_min && !free_) stop_early();
        bool ret = !retracted && (d > fil().retract_min) && !free_ && fil().retract > 0;
        if (std::abs(z - zl) > 1e-6 && !retracted && fil().retract > 0 && d > fil().retract_min) ret = true;
        if (ret) retract();
        double zt = zl;
        if (retracted && fil().zhop > 0 && d > fil().retract_min) zt = zl + fil().zhop;
        zt = std::max(zt, zl);
        double way_up = pc.v_travel * (zt - z) / pc.v_travel_z;      // length that keeps Z at its own speed
        double left = mm(dist(pos, to));                             // the wipe moved the head
        if (fil().hop_slope && zt - z > 1e-6 && way_up < 0.8 * left) {
            double t = way_up / left;
            push(mm(pos.x + t * (to.x - pos.x)), mm(pos.y + t * (to.y - pos.y)), zt, pc.v_travel, pc.a_travel, 0, 0, 0, TRAVEL, 255, true); z = zt;
        } else if (std::abs(zt - z) > 1e-6) { push(mm((double)pos.x), mm((double)pos.y), zt, pc.v_travel_z, pc.a_travel, 0, 0, 0, TRAVEL, 255, true); z = zt; }
        push(mm((double)to.x), mm((double)to.y), z, pc.v_travel, pc.a_travel, 0, 0, 0, TRAVEL, 255, true);
        if (std::abs(z - zl) > 1e-6) { push(mm((double)to.x), mm((double)to.y), zl, pc.v_travel_z, pc.a_travel, 0, 0, 0, TRAVEL, 255, true); z = zl; }
        pos = to;
        if (retracted) unretract();
    }
    void retract() {
        if (retracted) return;
        stop_early();
        if (fil().retract <= 0) { retracted = true; drawn = 0; return; }
        double left = fil().retract, w = fil().wipe;
        // Wipe: goes back along the line just printed while pulling the filament.
        if (w > 0 && trail.size() > 1) {
            double e = 0.7 * fil().retract, vw = 0.8 * pc.v_travel, v = std::min(vw, fil().v_retract * w / e), run = 0;
            for (size_t i = trail.size() - 1; i-- > 0 && run < w;) {
                Pt a = pos, b = trail[i]; double l = mm(dist(a, b)); if (l < 1e-4) continue;
                double t = std::min(1.0, (w - run) / l);
                pos = Pt((int64_t)(a.x + t * (b.x - a.x)), (int64_t)(a.y + t * (b.y - a.y)));
                double de = e * l * t / w; run += l * t; left -= de;
                push(mm((double)pos.x), mm((double)pos.y), z, v, pc.a_travel, -de, 0, 0, TRAVEL, 255, true);
            }
        }
        push(mm((double)pos.x), mm((double)pos.y), z, fil().v_retract, 1e5, -left, 0, 0, TRAVEL, 255, true);
        retracted = true; drawn = fil().retract; since = mv.size(); trail.clear();
    }
    // extras/coast: the end of a line comes out by itself, pushed by the pressure left in the nozzle. It is cut in advance, and
    // loses its filament only when the head leaves for somewhere else.
    size_t end_from = 0, end_to = 0;
    void cut_end(size_t first) {
        double total = 0; for (size_t i = first; i < mv.size(); ++i) total += mv[i].e * fil(mv[i]).fil_area;
        double left = std::min(fil().coast, 0.25 * total); end_from = end_to = mv.size();
        for (size_t i = mv.size(); i-- > std::max<size_t>(first, 1) && left > 0;) {
            double v = mv[i].e * fil(mv[i]).fil_area;
            if (v > left + 1e-9) {
                Move a = mv[i]; const Move& b = mv[i - 1]; float t = (float)(1 - left / v);
                a.x = b.x + t * (a.x - b.x); a.y = b.y + t * (a.y - b.y); a.z = b.z + t * (a.z - b.z); a.e *= t; mv[i].e -= a.e;
                mv.insert(mv.begin() + (std::ptrdiff_t)i, a); ++i;
            }
            left -= v; end_from = i;
        }
        end_to = mv.size();
    }
    void stop_early() { for (size_t i = end_from; i < end_to; ++i) mv[i].e = 0; end_from = end_to = 0; }
    void unretract() {
        double back = drawn >= 0 ? drawn : whole.empty() ? fil().retract : whole[multi && cur_slot == 0 ? 1 : 0].retract;
        if (drawn > 0 && fil().extra != 0) {    // what leaked on the way, in proportion of a short travel
            double run = 0; if (fil().extra_from > 0) for (size_t i = std::max<size_t>(since, 1); i < mv.size(); ++i) run += std::hypot(mv[i].x - mv[i - 1].x, mv[i].y - mv[i - 1].y);
            back = std::max(0.0, back + fil().extra * (fil().extra_from > 0 ? std::min(1.0, run / fil().extra_from) : 1.0));
        }
        if (back > 0) push(mm((double)pos.x), mm((double)pos.y), z, fil().v_deretract, 1e5, back, 0, 0, TRAVEL, 255, true);
        retracted = false;
    }
    void extrude(const ExPath& p, const Pt& off, const ObjCfg& c, int layer, double zl, const RegionIndex* same,
                 bool closed = false, const std::function<double(double)>* ramp = nullptr) {
        if (p.p.size() < 2 || p.area <= 0) return;
        auto at = [&](size_t i) { const Pt& q = p.p[i % p.p.size()]; return Pt(q.x + off.x, q.y + off.y); };
        size_t n = p.p.size() - (closed ? 0 : 1);
        double total = 0; for (size_t i = 0; i < n; ++i) total += dist(at(i), at(i + 1));
        const bool small = c.small_speed < 1 && closed && layer > 0 && (p.role == OUTER || p.role == INNER) && total <= c.small_len * SC;
        double stop = closed && !ramp ? total - 0.1 * c.nozzle * SC : total;   // small seam gap
        if (stop < 0.05 * SC) return;
        travel(at(0), ramp ? (*ramp)(0) : zl, same, off);
        trail.clear(); trail.push_back(at(0));
        const PrintCfg& f0 = fil(); double run = 0; const size_t begun = mv.size(); end_from = end_to = 0;
        for (size_t i = 0; i < n; ++i) {
            Pt a = at(i), b = at(i + 1); double l = dist(a, b);
            if (run + l > stop) { double t = (stop - run) / std::max(l, 1.0); if (t <= 0) break;
                b = Pt((int64_t)(a.x + t * (b.x - a.x)), (int64_t)(a.y + t * (b.y - a.y))); }
            double seg = mm(dist(pos, b)); run += l;
            if (seg < 0.012 && i + 1 < n && run < stop) continue;               // below the machine resolution
            Role r = p.role; double area = p.area, w = p.w, hh = p.h;
            if (!p.ws.empty()) { w = (p.ws[i % p.ws.size()] + p.ws[closed ? (i + 1) % p.ws.size() : std::min(i + 1, p.ws.size() - 1)]) / 2; area = line_area(w, hh) * c.flow; }
            Role plain = r; int over = p.over.empty() ? 0 : p.over[i % p.over.size()];
            if (over == 1 || over > 2) r = OVERHANG;
            area *= p.thick; hh *= p.thick;
            if (!p.share.empty()) { area *= p.share[i]; hh *= p.share[i]; }
            const PrintCfg& f = fil(); if (multi) area *= f.flow / mc.slot[c.slot].flow;
            if (!whole.empty()) area *= pc.flow / whole[0].flow;
            double v = r == TOWER ? (layer == 0 ? std::min(c.v_first, mc.speed) : mc.speed) : layer == 0 ? std::min(c.v_first, c.speed(r)) : c.speed(r == SKIRT ? OUTER : r);
            if (multi && f.own_v[r] > 0) v = layer == 0 ? std::min(v, (double)f.own_v[r]) : f.own_v[r];          // extras/material_own
            if (over > 1 && layer > 0) v = c.speed(plain) + (c.speed(OVERHANG) - c.speed(plain)) * std::min(1.0, (over - 1) / 3.0);
            if (small) v *= c.small_speed;
            if (p.speed > 0) v = p.speed;
            v *= pc.tall(zl);
            if (f.max_flow > 0) v = std::min(v, f.max_flow / area);
            v = std::max(v, 0.02);
            bool hang = r == BRIDGE || r == OVERHANG;
            z = ramp ? (*ramp)(run / total) : zl;
            push(mm((double)b.x), mm((double)b.y), z, v, accel(r, layer, zl), seg * area / f.fil_area, w, hh, r,
                 hang && layer >= f.fan_off ? (int)f.fan_bridge : 255, hang || layer == 0 || r == TOWER);
            if (over > 1) { mv.back().fan = 255; mv.back().hang = (uint8_t)std::min(100, (over - 1) * 34); }
            pos = b; trail.push_back(b);
        }
        if (f0.coast > 0 && p.role != IRON) cut_end(begun);
    }

    const PrintCfg& fil() const { return multi ? mc.slot[cur_slot] : pc; }
    const PrintCfg& fil(const Move& m) const { return multi ? mc.slot[m.slot] : pc; }

    // ------------------------------------------------------------ ordering
    void run_paths(std::vector<const ExPath*> v, const Pt& off, const ObjCfg& c, int layer, double zl, const RegionIndex* same, bool keep = false) {
        while (!v.empty()) {
            size_t bi = 0; bool rev = false; double best = 1e300;
            size_t lim = keep ? 1 : v.size();
            for (size_t i = 0; i < lim; ++i) {
                Pt a = v[i]->p.front(), b = v[i]->p.back();
                double da = dist(pos, Pt(a.x + off.x, a.y + off.y)), db = keep ? 1e300 : dist(pos, Pt(b.x + off.x, b.y + off.y));
                if (da < best) { best = da; bi = i; rev = false; }
                if (db < best) { best = db; bi = i; rev = true; }
            }
            if (rev) {
                ExPath r = *v[bi]; std::reverse(r.p.begin(), r.p.end()); std::reverse(r.ws.begin(), r.ws.end());
                extrude(r, off, c, layer, zl, same);
            } else extrude(*v[bi], off, c, layer, zl, same);
            v.erase(v.begin() + bi);
        }
    }
    static std::vector<const ExPath*> refs(const std::vector<ExPath>& v) { std::vector<const ExPath*> r; for (auto& e : v) r.push_back(&e); return r; }

    // Rotates a loop so that it starts at the chosen seam.
    ExPath seam_loop(const Loop& L, const ObjCfg& c, const Pt& off, std::vector<Pt>& prev, std::vector<Pt>& now) {
        const Path64& p = L.path.p; size_t n = p.size(); bool outer = L.path.role == OUTER;
        Pt here(pos.x - off.x, pos.y - off.y);
        double len = 0; for (size_t i = 0; i < n; ++i) len += dist(p[i], p[(i + 1) % n]);
        size_t idx = 0; Pt cut = p[0]; bool insert = false;
        auto proj = [&](const Pt& q) {               // closest point of the loop
            double bd = 1e300;
            for (size_t i = 0; i < n; ++i) {
                const Pt &a = p[i], &b = p[(i + 1) % n]; double dx = double(b.x - a.x), dy = double(b.y - a.y), l2 = dx * dx + dy * dy;
                double t = l2 > 0 ? std::clamp((double(q.x - a.x) * dx + double(q.y - a.y) * dy) / l2, 0.0, 1.0) : 0;
                Pt m((int64_t)(a.x + t * dx), (int64_t)(a.y + t * dy)); double d = dist(m, q);
                if (d < bd) { bd = d; idx = i; cut = m; insert = t > 0 && t < 1; if (t >= 1) { idx = (i + 1) % n; } }
            }
            return bd;
        };
        Pt wanted; bool here_painted = false;
        if (outer && !seam_here.empty()) {           // painted seam: middle of the widest touch and its neighbours
            const std::pair<Pt, double>* top = nullptr;
            for (auto& d : seam_here) if ((!top || d.second > top->second) && dist(nearest_on({p}, d.first), d.first) < d.second * SC) top = &d;
            if (top) {
                double sx = 0, sy = 0, sw = 0;
                for (auto& d : seam_here) if (dist(d.first, top->first) < top->second * SC) { sx += d.first.x * d.second; sy += d.first.y * d.second; sw += d.second; }
                wanted = Pt((int64_t)(sx / sw), (int64_t)(sy / sw)); here_painted = true;
            }
        }
        if (here_painted) { proj(wanted); now.push_back(cut); }
        else if (!outer) proj(here);
        else if (c.seam == "random") {
            double s = std::uniform_real_distribution<double>(0, len)(rng);
            for (size_t i = 0; i < n; ++i) { double l = dist(p[i], p[(i + 1) % n]); if (s <= l) { double t = l > 0 ? s / l : 0;
                cut = Pt((int64_t)(p[i].x + t * (p[(i + 1) % n].x - p[i].x)), (int64_t)(p[i].y + t * (p[(i + 1) % n].y - p[i].y))); idx = i; insert = true; break; } s -= l; }
        } else {
            Pt ref; double rd = 1e300; bool aligned = c.seam == "aligned";
            if (aligned) for (auto& q : prev) { Pt m = nearest_on({p}, q); double d = dist(m, q); if (d < rd) { rd = d; ref = q; } }
            bool follow = aligned && rd < 3 * SC;
            double best = 1e300; int64_t ymax = INT64_MIN, ymin = INT64_MAX;
            for (auto& q : p) { ymax = std::max(ymax, q.y); ymin = std::min(ymin, q.y); }
            // Turn angle measured over a short arm, to see corners made of tiny segments.
            double arm = std::min(1.0 * SC, len / 8);
            auto walk = [&](size_t i, int dir) { Pt a = p[i]; double left = arm;
                for (size_t k = 0; k < n; ++k) { size_t j = (i + n + dir) % n; double l = dist(p[i], p[j]);
                    if (l >= left) { double t = left / std::max(l, 1.0); return Pt((int64_t)(p[i].x + t * (p[j].x - p[i].x)), (int64_t)(p[i].y + t * (p[j].y - p[i].y))); }
                    left -= l; i = j; }
                return a; };
            for (size_t i = 0; i < n; ++i) {
                Pt u = walk(i, -1), w = walk(i, 1);
                double ax = double(p[i].x - u.x), ay = double(p[i].y - u.y), bx = double(w.x - p[i].x), by = double(w.y - p[i].y);
                double t = std::atan2(ax * by - ay * bx, ax * bx + ay * by) * 180 / PI_;   // > 0: convex corner
                double corner = t < -25 ? -1.2 * std::min(1.0, -t / 90) : t > 25 ? -0.8 * std::min(1.0, t / 90) : 0;
                double cost;
                if (c.seam == "rear") cost = 10.0 * double(ymax - p[i].y) / std::max<double>(1, double(ymax - ymin)) + 0.3 * corner;
                else if (follow) cost = mm(dist(p[i], ref)) + 0.5 * corner;
                else if (aligned) cost = corner + 0.2 * double(ymax - p[i].y) / std::max<double>(1, double(ymax - ymin));
                else cost = corner + 1.5 * std::min(1.0, mm(dist(p[i], here)) / 20);
                if (cost < best - 1e-9) { best = cost; idx = i; cut = p[i]; }
            }
            if (follow && best > 0.3) proj(ref);     // smooth wall: stays right above
            now.push_back(cut);
        }
        ExPath r = L.path; r.p.clear(); r.over.clear(); r.ws.clear(); const auto& W = L.path.ws;
        size_t from = insert ? idx + 1 : idx;
        if (insert) { r.p.push_back(cut); if (!L.path.over.empty()) r.over.push_back(L.path.over[idx]);
            if (!W.empty()) { double l = std::max(1.0, dist(p[idx], p[(idx + 1) % n])); r.ws.push_back(W[idx] + (W[(idx + 1) % n] - W[idx]) * std::min(1.0, dist(p[idx], cut) / l)); } }
        for (size_t k = 0; k < n; ++k) { size_t j = (from + k) % n; r.p.push_back(p[j]); if (!L.path.over.empty()) r.over.push_back(L.path.over[j]); if (!W.empty()) r.ws.push_back(W[j]); }
        return r;
    }

    // Outer wall whose two ends overlap in a slope (extras/scarf). False when the usual seam suits better.
    bool bevel(const ExPath& loop, const Pt& off, const ObjCfg& c, int layer, double zl, const RegionIndex* same) {
        const Path64& p = loop.p; size_t n = p.size(); const double L = c.scarf * SC, low = 0.1;
        std::vector<double> at(n + 1, 0.0); for (size_t i = 0; i < n; ++i) at[i + 1] = at[i] + dist(p[i], p[(i + 1) % n]);
        double total = at[n]; if (total < 2.5 * L || c.fuzzy) return false;       // on a rough wall, the slope would go through its neighbours
        auto point = [&](double s, size_t& i) {
            i = std::min(n - 1, size_t(std::upper_bound(at.begin(), at.end(), s) - at.begin()) - 1);
            double t = (s - at[i]) / std::max(1.0, at[i + 1] - at[i]); const Pt &a = p[i], &b = p[(i + 1) % n];
            return Pt((int64_t)(a.x + t * (b.x - a.x)), (int64_t)(a.y + t * (b.y - a.y))); };
        size_t k; Pt u = point(total - SC, k), w = point(SC, k);
        double ax = double(p[0].x - u.x), ay = double(p[0].y - u.y), bx = double(w.x - p[0].x), by = double(w.y - p[0].y);
        if (std::abs(std::atan2(ax * by - ay * bx, ax * bx + ay * by)) * 180 / PI_ > c.scarf_angle) return false;
        ExPath e = loop; e.p.clear(); e.ws.clear(); e.over.clear(); e.share.clear();
        std::vector<double> way{0};                                  // way made at each point
        auto put = [&](double s) {
            double r = s >= total ? s - total : s; size_t i; e.p.push_back(point(r, i));
            if (!loop.ws.empty()) e.ws.push_back(loop.ws[i] + (loop.ws[(i + 1) % n] - loop.ws[i]) * std::min(1.0, (r - at[i]) / std::max(1.0, at[i + 1] - at[i])));
            if (e.p.size() > 1) {
                double m = (way.back() + s) / 2, f = low + (1 - low) * std::min(1.0, (m >= total ? m - total : m) / L);
                e.share.push_back((float)(m < L ? f : m >= total ? 1 - f : 1)); way.push_back(s);
                if (!loop.over.empty()) { size_t q; point(m >= total ? m - total : m, q); e.over.push_back(loop.over[q]); }
            } };
        const double step = std::max(0.4 * SC, L / 24);
        std::vector<double> stops{0};
        auto span = [&](double a, double b, bool fine) {             // corners of the wall, and steps inside a slope
            double from = a >= total ? a - total : a, to = from + (b - a);
            std::vector<double> s; for (double q : at) if (q > from + 1 && q < to - 1) s.push_back(q - from + a);
            s.push_back(b);
            for (double q : s) { double z0 = stops.back(); int parts = fine ? std::max(1, (int)std::ceil((q - z0) / step)) : 1;
                for (int j = 1; j <= parts; ++j) stops.push_back(z0 + (q - z0) * j / parts); } };
        span(0, L, true); span(L, total, false); span(total, total + L, true);
        for (double s : stops) put(s);
        travel(Pt(e.p[0].x + off.x, e.p[0].y + off.y), zl, same, off);
        double hh = loop.h, all = total + L;
        std::function<double(double)> ramp = [=](double t) { double s = t * all; return s >= L ? zl : zl - hh * (1 - low) * (1 - s / L); };
        extrude(e, off, c, layer, zl, same, false, &ramp);
        return true;
    }

    enum { WALLS = 1, SPARSES = 2, REST = 4 };
    void island(const Island& I, const ObjLayer& L, const ObjCfg& c, int i, double zl, const Pt& off, std::vector<Pt>& prev, std::vector<Pt>& now,
                int what = WALLS | SPARSES | REST, const std::vector<const ExPath*>* sparse = nullptr) {
        if (I.own && &c != I.own) { island(I, L, *I.own, i, zl, off, prev, now, what, sparse); return; }
        const RegionIndex* same = &L.outline;
        if (c.vase && i >= c.bottom_n) {
            for (auto& lp : I.loops) if (lp.depth == 0 && !lp.hole) {
                ExPath e = seam_loop(lp, c, off, prev, now);
                double z0 = i == c.bottom_n ? zl : zl - hs(inst[cur_inst].obj)[i];
                std::function<double(double)> ramp = [=](double t) { return z0 + (zl - z0) * t; };
                extrude(e, off, c, i, zl, same, true, &ramp);
            }
            return;
        }
        if (what & WALLS) {
        for (auto& front : I.fronts) run_paths(refs(front), off, c, i, zl, same);
        int depth = 0; for (auto& l : I.loops) depth = std::max(depth, l.depth);
        for (int s = 0; s <= depth; ++s) {
            int d = c.outer_first && I.fronts.empty() ? s : depth - s;
            std::vector<const Loop*> v; for (auto& l : I.loops) if (l.depth == d && !l.path.lift) v.push_back(&l);
            while (!v.empty()) {
                double best = 1e300; size_t bi = 0; Pt here(pos.x - off.x, pos.y - off.y);
                for (size_t k = 0; k < v.size(); ++k) { double q; nearest_on({v[k]->path.p}, here, &q); if (q < best) { best = q; bi = k; } }
                ExPath e = seam_loop(*v[bi], c, off, prev, now);
                if (!(d == 0 && c.scarf > 0 && i > 0 && bevel(e, off, c, i, zl, same))) extrude(e, off, c, i, zl, same, true);
                v.erase(v.begin() + bi);
            }
        }
        run_paths(refs(I.gaps), off, c, i, zl, same);
        }
        if (what & REST) run_paths(refs(I.bridge), off, c, i, zl, same, true);
        if (what & SPARSES) run_paths(sparse ? *sparse : refs(I.sparse), off, c, i, zl, same);
        if (!(what & REST)) return;
        run_paths(refs(I.solid), off, c, i, zl, same, I.in_order);
        run_paths(refs(I.top), off, c, i, zl, same, !I.top_free);
        run_paths(refs(I.iron), off, c, i, zl, same, true);
    }

    void skirt_brim() {                              // one filament: everything at once
        auto out = skirt_paths(); int save = cur_inst; cur_inst = -1;
        for (auto& [k, e] : out) extrude(e, Pt(0, 0), oc[0], 0, zb[0] + h[0], nullptr);
        cur_inst = save;
    }
    Path64 bed_area(double in) const {
        if (!pc.round_bed) return Rect64(su(in), su(in), su(pc.bed_x - in), su(pc.bed_y - in)).AsPath();
        return Ellipse(Pt(su(pc.bed_x / 2), su(pc.bed_y / 2)), (pc.bed_x / 2 - in) * SC, (pc.bed_y / 2 - in) * SC, 360);
    }
    bool leaves_bed(const Paths64& lines, double w) const {
        Rect64 b = GetBounds(lines); if (lines.empty()) return false;
        if (b.left < su(w / 2) || b.top < su(w / 2) || b.right > su(pc.bed_x - w / 2) || b.bottom > su(pc.bed_y - w / 2)) return true;
        if (pc.round_bed) for (auto& l : lines) for (auto& p : l) if (std::hypot((mm((double)p.x) - pc.bed_x / 2) / (pc.bed_x / 2 - w / 2), (mm((double)p.y) - pc.bed_y / 2) / (pc.bed_y / 2 - w / 2)) > 1) return true;
        return false;
    }
    Paths64 wall;                                    // extras/draft_shield: first loop of the skirt, printed again on each layer
    double shield_top = 0;                           // of the last line of it
    void shield(int i, double zl, double hh) {
        if (i == 0) shield_top = zl;
        if (i == 0 || wall.empty() || zl - hh >= pc.shield) return;
        if (!own_zb.empty()) { hh = zl - shield_top; if (hh < 0.4 * oc[0].nozzle) return; }                  // objects with layers of their own: lines thick enough
        shield_top = zl;
        int save = cur_inst; cur_inst = -1; double w = oc[0].w_outer;
        for (auto p : wall) { p.push_back(p.front()); ExPath e; e.p = std::move(p); e.w = w; e.h = hh; e.area = line_area(w, hh) * oc[0].flow; e.role = SKIRT; extrude(e, Pt(0, 0), oc[0], i, zl, nullptr); }
        cur_inst = save;
    }
    // Discs on the corners sharper than `angle`, small roundings included.
    static Paths64 corners(const Paths64& outer, double angle, double r) {
        Paths64 out;
        for (auto& p : SimplifyPaths(outer, 0.8 * SC)) {
            size_t n = p.size(); if (n < 3) continue;
            for (size_t i = 0; i < n; ++i) {
                const Pt &a = p[(i + n - 1) % n], &b = p[i], &c = p[(i + 1) % n];
                double ax = double(b.x - a.x), ay = double(b.y - a.y), bx = double(c.x - b.x), by = double(c.y - b.y);
                double turn = std::atan2(ax * by - ay * bx, ax * bx + ay * by) * 180 / PI_;      // > 0: outwards
                if (180 - turn <= angle && turn > 0) out.push_back(Ellipse(b, r * SC, r * SC, 48));
            }
        }
        return uni(out);
    }
    // Skirt (-1) and brims (their instance), in printing order. `extra`: other feet on the bed.
    std::vector<std::pair<int, ExPath>> skirt_paths(const Paths64& extra = {}) {
        double hh = h[0], w = pc.w_skirt, s = line_spacing(w, hh);
        Paths64 all; std::vector<std::pair<int, ExPath>> out;
        auto add = [&](Paths64 loops) {
            for (auto& p : loops) { p.push_back(p.front()); ExPath e; e.p = std::move(p); e.w = w; e.h = hh; e.area = line_area(w, hh) * oc[0].flow; e.role = SKIRT; out.emplace_back(-1, std::move(e)); }
        };
        Paths64 feet; std::vector<Paths64> each;
        for (auto& in : inst) { each.push_back(TranslatePaths(so[in.obj]->foot, su(in.dx), su(in.dy))); append(feet, each.back()); }
        append(feet, extra); feet = uni(feet); all = feet;
        for (size_t k = 0; k < inst.size(); ++k) {
            const ObjCfg& c = oc[inst[k].obj];
            int n = c.brim > 0 ? std::max(1, (int)std::floor(c.brim / s + 0.5)) : 0;
            Paths64 outer; for (auto& p : each[k]) if (IsPositive(p)) outer.push_back(p);
            const Paths64 ears = n && c.ears > 0 ? corners(outer, c.ears, c.brim_gap + c.brim) : Paths64();
            for (int j = n; j-- > 0;) {
                Paths64 l = offs(outer, c.brim_gap + w / 2 + j * s, JoinType::Round);
                // Neighbours cut the brim instead of being printed over.
                Paths64 closed; Paths64 keep = offs(feet, w / 2 + std::min(c.brim_gap, 0.05) - 0.01);
                Clipper64 cl; Paths64 open, none; for (auto p : l) { p.push_back(p.front()); open.push_back(std::move(p)); }
                cl.AddOpenSubject(open); cl.AddClip(keep); Paths64 r; cl.Execute(ClipType::Difference, FillRule::NonZero, none, r);
                if (c.ears > 0) r = ears.empty() ? Paths64() : clip_open(r, ears);
                if (leaves_bed(r, w)) r = clip_open(r, {bed_area(w / 2)});     // never outside the bed
                for (auto& p : r) { ExPath e; e.p = std::move(p); e.w = w; e.h = hh; e.area = line_area(w, hh) * c.flow; e.role = SKIRT; out.emplace_back((int)k, std::move(e)); }
            }
            if (n) all = uni(all, offs(outer, c.brim_gap + n * s, JoinType::Round));
        }
        if (pc.skirt_loops > 0 && !all.empty()) {
            std::vector<Pt> pts; for (auto& p : all) pts.insert(pts.end(), p.begin(), p.end());
            if (pc.shield > 0 && !multi) for (auto& in : inst) for (size_t i = 0; i < so[in.obj]->L.size() && zs(in.obj)[i] < pc.shield; ++i) {       // around everything it goes up along
                Pt o(su(in.dx), su(in.dy));
                for (auto& p : so[in.obj]->S[i]) for (auto& q : p) pts.push_back(Pt(q.x + o.x, q.y + o.y));
                for (auto& e : so[in.obj]->L[i].support) for (auto& q : e.p) pts.push_back(Pt(q.x + o.x, q.y + o.y));
            }
            std::sort(pts.begin(), pts.end(), [](const Pt& a, const Pt& b) { return a.x < b.x || (a.x == b.x && a.y < b.y); });
            Path64 hull(2 * pts.size() + 2); size_t k = 0;
            auto cr = [](const Pt& o, const Pt& a, const Pt& b) { return double(a.x - o.x) * double(b.y - o.y) - double(a.y - o.y) * double(b.x - o.x); };
            for (size_t i = 0; i < pts.size(); ++i) { while (k >= 2 && cr(hull[k - 2], hull[k - 1], pts[i]) <= 0) --k; hull[k++] = pts[i]; }
            for (size_t i = pts.size() - 1, t = k + 1; i-- > 0;) { while (k >= t && cr(hull[k - 2], hull[k - 1], pts[i]) <= 0) --k; hull[k++] = pts[i]; }
            hull.resize(k > 1 ? k - 1 : k);
            auto keep = std::move(out); out.clear();
            for (int j = pc.skirt_loops; j-- > 0;) {                 // a loop that would leave the bed is not printed
                Paths64 l = offs({hull}, pc.skirt_dist + w / 2 + j * s, JoinType::Round);
                if (!leaves_bed(l, w)) { add(l); if (j == 0 && pc.shield > 0 && !multi) wall = l; }
            }
            if (out.empty()) R.warnings += "skirt\n";
            for (auto& e : keep) out.push_back(std::move(e));
        }
        return out;
    }
#include "changes.inl"
#include "even.inl"

    void toolpaths() {
        seams.assign(inst.size(), {});
        std::vector<int> all(inst.size()); for (size_t k = 0; k < all.size(); ++k) all[k] = (int)k;
        if (pc.one_by_one && inst.size() > 1) {
            auto skirts = skirt_paths(); double top = 0; size_t done = 0;
            const auto order = one_by_one_order(); const int feet = pc.feet_first ? 1 : 0;
            if (feet) { object_layers(order, &skirts, 0.8, 0.01, 0, feet); top = li.empty() ? 0.0 : li.back().z; }
            for (int k : order) {
                if (feet && (int)so[inst[k].obj]->L.size() <= feet) continue;
                if (done || feet) over(k, top);
                object_layers({k}, &skirts, 0.8 + 0.12 * done / inst.size(), 0.12 / inst.size(), feet); ++done;
                top = std::max(top, li.empty() ? 0.0 : li.back().z);
            }
        } else object_layers(all, nullptr, 0.8, 0.12);
        finish();
    }
    // Everything printed by an object, supports and brim included.
    Rect64 reach(int k) const {
        const SlicedObj& O = *so[inst[k].obj]; const ObjCfg& c = oc[inst[k].obj]; Rect64 b(INT64_MAX, INT64_MAX, INT64_MIN, INT64_MIN);
        for (auto& s : O.S) for (auto& q : s) for (auto& p : q) { b.left = std::min(b.left, p.x); b.right = std::max(b.right, p.x); b.top = std::min(b.top, p.y); b.bottom = std::max(b.bottom, p.y); }
        for (auto& L : O.L) for (auto& e : L.support) for (auto& p : e.p) { b.left = std::min(b.left, p.x); b.right = std::max(b.right, p.x); b.top = std::min(b.top, p.y); b.bottom = std::max(b.bottom, p.y); }
        int64_t m = su(c.brim > 0 ? c.brim + c.brim_gap : 0), dx = su(inst[k].dx), dy = su(inst[k].dy);
        return Rect64(b.left - m + dx, b.top - m + dy, b.right + m + dx, b.bottom + m + dy);
    }
    double height_of(int k) const { size_t n = so[inst[k].obj]->L.size(); return n ? zs(inst[k].obj)[n - 1] + hs(inst[k].obj)[n - 1] : 0; }
    // The lowest first. Refuses what the head or the gantry would hit.
    std::vector<int> one_by_one_order() const {
        std::vector<int> v(inst.size()); for (size_t k = 0; k < v.size(); ++k) v[k] = (int)k;
        std::stable_sort(v.begin(), v.end(), [&](int a, int b) { double p = height_of(a), q = height_of(b); return std::abs(p - q) > 1e-6 ? p < q : inst[a].dy != inst[b].dy ? inst[a].dy < inst[b].dy : inst[a].dx < inst[b].dx; });
        if (!(pc.head_radius > 0) || !(pc.head_height > 0)) throw std::runtime_error("the clearance of the print head is not known: enter it in the printer settings to print objects one after the other");
        for (size_t a = 0; a + 1 < v.size(); ++a) {
            if (height_of(v[a]) > pc.head_height) throw std::runtime_error("an object is too high to be printed before another one: the gantry would hit it");
            for (size_t b = a + 1; b < v.size(); ++b) {
                Rect64 p = reach(v[a]), q = reach(v[b]);
                double dx = std::max({(double)(p.left - q.right), (double)(q.left - p.right), 0.0}), dy = std::max({(double)(p.top - q.bottom), (double)(q.top - p.bottom), 0.0});
                if (mm(std::hypot(dx, dy)) < pc.head_radius - 1e-6) {
                    Text t; t << "the objects are too close to be printed one after the other: the head needs "; t.num(pc.head_radius, 2); t << " mm between them, supports and brim included";
                    throw std::runtime_error(t.s); }
            }
        }
        return v;
    }
    // Goes to the middle of the next object, above everything already printed.
    void over(int k, double top) {
        if (!retracted) retract();
        double up = top + std::max(2.0, fil().zhop); if (pc.max_z > 0) up = std::max(top + 0.2, std::min(up, pc.max_z));
        Rect64 b = reach(k); Pt to((b.left + b.right) / 2, (b.top + b.bottom) / 2);
        push(mm((double)pos.x), mm((double)pos.y), up, pc.v_travel_z, pc.a_travel, 0, 0, 0, TRAVEL, 255, true);
        push(mm((double)to.x), mm((double)to.y), up, pc.v_travel, pc.a_travel, 0, 0, 0, TRAVEL, 255, true);
        if (!li.empty()) li.back().last = mv.size();
        pos = to; z = up; trail.clear();
    }
    // Layers of these objects, printed together.
    void object_layers(const std::vector<int>& group, const std::vector<std::pair<int, ExPath>>* skirts, double from, double share, int begin = 0, int end = 1 << 30) {
        int rows = 0; for (int k : group) rows = std::max(rows, (int)so[inst[k].obj]->L.size());
        const bool own = !own_zb.empty(); if (!skirts && !own) rows = (int)zb.size();
        std::vector<int> next(group.size(), begin); double below = begin && own ? zs(inst[group[0]].obj)[begin - 1] + hs(inst[group[0]].obj)[begin - 1] : 0, tallest = 0; if (own) for (int k : group) tallest = std::max(tallest, height_of(k));
        for (int i = begin; (own || i < rows) && i < end; ++i) {
            std::vector<std::pair<int, int>> now; double zl, hh, part = 1;                      // (instance, its layer), lowest top first
            if (own) {
                zl = 1e300; hh = 0; for (size_t q = 0; q < group.size(); ++q) { int o = inst[group[q]].obj; if (next[q] < (int)so[o]->L.size()) zl = std::min(zl, zs(o)[next[q]] + hs(o)[next[q]]); }
                if (zl > 1e299) break;
                for (size_t q = 0; q < group.size(); ++q) { int o = inst[group[q]].obj, n = next[q]; if (n < (int)so[o]->L.size() && zs(o)[n] + hs(o)[n] < zl + 0.005) { now.emplace_back(group[q], n); hh = std::max(hh, hs(o)[n]); ++next[q]; } }
                part = std::clamp((zl - below) / hh, 0.05, 1.0); below = zl;
            } else { zl = zb[i] + h[i]; hh = h[i]; for (int k : group) if (i < (int)so[inst[k].obj]->L.size()) now.emplace_back(k, i); }
            if (i % 8 == 0) progress(from + share * (own ? zl / std::max(tallest, 1e-6) : (double)i / rows));
            size_t first = mv.size(); trail.clear(); use(zl - hh);
            if (i == 0 && !skirts) skirt_brim();
            if (!skirts) shield(i, zl, hh);
            if (i == 0 && skirts) {                  // the skirt once, each brim with its object
                bool start = mv.empty(); int save = cur_inst; cur_inst = -1;
                for (auto& [k, e] : *skirts) if ((k < 0 && start) || std::find(group.begin(), group.end(), k) != group.end()) extrude(e, Pt(0, 0), oc[0], 0, zl, nullptr);
                cur_inst = save;
            }
            auto left = now;
            while (!left.empty()) {
                double best = 1e300; size_t bi = 0;
                for (size_t q = 0; q < left.size(); ++q) {
                    auto& in = inst[left[q].first]; auto& L = so[in.obj]->L[left[q].second]; Pt a(su(in.dx), su(in.dy));
                    if (!L.isl.empty()) a = Pt(a.x + L.isl[0].anchor.x, a.y + L.isl[0].anchor.y);
                    double d = dist(pos, a); if (d < best) { best = d; bi = q; }
                }
                const auto [k, n] = left[bi]; left.erase(left.begin() + bi);
                auto& in = inst[k]; const ObjLayer& L = so[in.obj]->L[n]; const ObjCfg& c = cfg(in.obj, n); Pt off(su(in.dx), su(in.dy));
                cur_inst = k;
                seam_dabs(in.obj, n, zl);
                run_paths(refs(L.support), off, c, n, zl, nullptr);
                std::vector<const Island*> isl; for (auto& I : L.isl) isl.push_back(&I);
                std::vector<Pt> seam;
                while (!isl.empty()) {
                    double b2 = 1e300; size_t w = 0;
                    for (size_t q = 0; q < isl.size(); ++q) { double d = dist(pos, Pt(isl[q]->anchor.x + off.x, isl[q]->anchor.y + off.y)); if (d < b2) { b2 = d; w = q; } }
                    island(*isl[w], L, c, n, zl, off, seams[k], seam);
                    isl.erase(isl.begin() + w);
                }
                if (!seam.empty()) seams[k] = std::move(seam);
            }
            raised(zl, now); curved(zl, now);
            li.push_back({first, mv.size(), zl, hh, 0, i, part});
        }
    }
    // Walls half a layer higher: once everything else of the layer is printed, the nozzle would hit them otherwise.
    void raised(double zl, const std::vector<std::pair<int, int>>& group) {
        for (auto [k, i] : group) {
            const ObjCfg& c = cfg(inst[k].obj, i);
            if (!oc[inst[k].obj].brick || i >= (int)so[inst[k].obj]->L.size()) continue;
            const ObjLayer& L = so[inst[k].obj]->L[i]; Pt off(su(inst[k].dx), su(inst[k].dy));
            std::vector<const Loop*> v; for (auto& I : L.isl) for (auto& l : I.loops) if (l.path.lift > 0) v.push_back(&l);
            std::vector<Pt> none; cur_inst = k;
            while (!v.empty()) {
                double best = 1e300; size_t bi = 0; Pt here(pos.x - off.x, pos.y - off.y);
                for (size_t q = 0; q < v.size(); ++q) { double d; nearest_on({v[q]->path.p}, here, &d); if (d < best) { best = d; bi = q; } }
                extrude(seam_loop(*v[bi], c, off, none, none), off, c, i, zl + v[bi]->path.lift, &L.outline, true);
                v.erase(v.begin() + bi);
            }
        }
    }
    // Curved surfaces that end in this layer: every other thing of the layer is printed, the travels go above it all.
    double peak = 0;                                 // highest point printed on a curved surface
    void curved(double zl, const std::vector<std::pair<int, int>>& group) {
        for (auto [k_, i_] : group) for (auto& part : so[inst[k_].obj]->curved) if (part.layer == i_) {
            const int k = k_, i = i_;
            const ObjCfg& c = cfg(inst[k].obj, i); Pt off(su(inst[k].dx), su(inst[k].dy)); cur_inst = k;
            for (auto& p : part.paths) for (float q : p.z) peak = std::max(peak, (double)q);
            const double above = std::max(zl, peak) + std::max(fil().zhop, 0.4); std::vector<const CurvePath*> left; int sheet = -1;
            auto lift = [&] { trail.clear(); if (!retracted) retract(); if (z < above) { push(mm((double)pos.x), mm((double)pos.y), above, pc.v_travel_z, pc.a_travel, 0, 0, 0, TRAVEL, 255, true); z = above; } };
            for (size_t next = 0; next < part.paths.size() || !left.empty();) {
                if (left.empty()) { sheet = part.paths[next].sheet; while (next < part.paths.size() && part.paths[next].sheet == sheet) left.push_back(&part.paths[next++]); }
                size_t bi = 0; bool rev = false; double best = 1e300; Pt here(pos.x - off.x, pos.y - off.y);
                for (size_t q = 0; q < left.size(); ++q) {           // outline first; the lines across a slope keep going up
                    auto& p = *left[q]; double far_ = p.edge || p.loop ? 0 : 1e12, a = dist(here, p.p.front()) + far_, b = !p.loop && std::abs(p.z.front() - p.z.back()) < c.curve.t ? dist(here, p.p.back()) + far_ : 1e300;
                    if (a < best) { best = a; bi = q; rev = false; } if (b < best) { best = b; bi = q; rev = true; }
                }
                CurvePath p = *left[bi]; left.erase(left.begin() + bi);
                if (rev) { std::reverse(p.p.begin(), p.p.end()); std::reverse(p.z.begin(), p.z.end()); std::reverse(p.gap.begin(), p.gap.end()); }
                auto at = [&](size_t q) { return Pt(p.p[q].x + off.x, p.p[q].y + off.y); };
                if (mm(dist(pos, at(0))) > 1.6 * p.w || retracted || std::abs(z - p.z[0]) > c.curve.t) {
                    lift(); push(mm((double)at(0).x), mm((double)at(0).y), z, pc.v_travel, pc.a_travel, 0, 0, 0, TRAVEL, 255, true);
                    push(mm((double)at(0).x), mm((double)at(0).y), p.z[0], pc.v_travel_z, pc.a_travel, 0, 0, 0, TRAVEL, 255, true); pos = at(0); z = p.z[0]; unretract();
                } else if (pos != at(0)) {
                    double up = std::abs(p.z[0] - z), way = std::hypot(mm(dist(pos, at(0))), up);
                    push(mm((double)at(0).x), mm((double)at(0).y), p.z[0], std::min(pc.v_travel, pc.v_travel_z * way / std::max(up, 1e-6)), pc.a_travel, 0, 0, 0, TRAVEL, 255, true); pos = at(0); z = p.z[0]; }
                double lean = 0; for (size_t q = 1; q < p.p.size(); ++q) { double l = mm(dist(p.p[q - 1], p.p[q])), dz = std::abs(p.z[q] - p.z[q - 1]); if (l > 0.05) lean = std::max(lean, dz / std::hypot(l, dz)); }
                Role r = p.sheet ? (p.edge || p.loop ? INNER : SOLID) : p.edge ? OUTER : TOP;
                const double slow = c.curve.az > 0 && lean > 0.002 ? std::max(20.0, std::floor(std::min(accel(r, i, zl), c.curve.az / lean) / 10) * 10) : accel(r, i, zl);   // the firmware would limit it anyway
                for (size_t q = 1; q < p.p.size(); ++q) {
                    Pt b = at(q); double l = mm(dist(pos, b)), dz = p.z[q] - z, gap = (p.gap[q - 1] + p.gap[q]) / 2, area = p.per * gap * c.flow; if (l < 1e-3) continue;
                    double way = std::hypot(l, dz), v = c.speed(r); if (std::abs(dz) > 0.002 * l && c.curve.speed > 0) v = std::min(v, c.curve.speed);
                    v *= pc.tall(zl); if (pc.max_flow > 0) v = std::min(v, pc.max_flow / area);
                    if (std::abs(dz) > 1e-6) v = std::min(v, pc.v_travel_z * way / std::abs(dz));                      // the screws or belts of Z have their own limit
                    push(mm((double)b.x), mm((double)b.y), p.z[q], std::max(v, 0.02), slow, l * area / pc.fil_area, p.w, gap, r, 255, false); pos = b; z = p.z[q];
                }
            }
            lift();
        }
    }
    void seam_dabs(int obj, int i, double zl) {
        seam_here.clear();
        for (auto& d : paint[obj]) if (d.kind == SEAM) {
            double t = zl - hs(obj)[i] / 2 - d.z, q = d.r * d.r - t * t;
            if (q > 1e-4) seam_here.push_back({Pt(su(d.x), su(d.y)), std::sqrt(q)});
        }
    }
    void finish() {
        use(-1);
        if (!retracted) { size_t f = mv.size(); retract(); (void)f; if (!li.empty()) li.back().last = mv.size(); }
        if (li.empty()) return;
        // Cooling: slows the layers printed faster than the minimum time, sets the fan.
        float x = 0, y = 0, zz = 0;
        if (!mv.empty()) { x = mv[0].x; y = mv[0].y; zz = mv[0].z; }
        float sx = x, sy = y, sz = zz;
        for (size_t i = 0; i < li.size(); ++i) {
            auto& l = li[i]; if (l.first == l.last) continue;
            use(l.z - l.h);
            double t = plan(mv, l.first, l.last, pc.scv, x, y, zz), slow = pc.slow_time * l.share;
            if (multi) { slow = 0; for (size_t k = l.first; k < l.last; ++k) if (mv[k].role != TRAVEL) slow = std::max(slow, fil(mv[k]).slow_time); }
            for (int it = 0; it < 4 && slow > 0 && t < slow - 0.05; ++it) {
                double can = 0; for (size_t k = l.first; k < l.last; ++k) if (mv[k].role != TRAVEL && !mv[k].fixed && mv[k].v > fil(mv[k]).min_speed) can += mv[k].t;
                if (can <= 0) break;
                double f = can / (can + slow - t); bool ch = false;
                for (size_t k = l.first; k < l.last; ++k) { auto& q = mv[k];
                    if (q.role != TRAVEL && !q.fixed && q.v > fil(q).min_speed) { q.v = (float)std::max(fil(q).min_speed, q.v * f); ch = true; } }
                if (!ch) break;
                t = plan(mv, l.first, l.last, pc.scv, x, y, zz);
            }
            auto cooling = [&](const PrintCfg& f) {
                double fan = f.fan_min;
                const double u = t / l.share;
                if (u <= f.slow_time) fan = f.fan_max;
                else if (u < f.fan_time) fan = f.fan_max + (f.fan_min - f.fan_max) * (u - f.slow_time) / (f.fan_time - f.slow_time);
                return l.own < f.fan_off ? 0.0 : fan; };
            for (size_t k = l.first; k < l.last; ++k) if (mv[k].fan == 255 && mv[k].role != TRAVEL) {
                double fan = cooling(fil(mv[k])); if (mv[k].hang && l.own >= fil(mv[k]).fan_off) fan += std::max(0.0, fil(mv[k]).fan_bridge - fan) * mv[k].hang / 100;
                mv[k].fan = (uint8_t)std::llround(fan); }
            x = mv[l.last - 1].x; y = mv[l.last - 1].y; zz = mv[l.last - 1].z;
        }
        use(-1);
        if (pc.surge > 0) even_flow();
        R.time = plan(mv, 0, mv.size(), pc.scv, sx, sy, sz);
        for (auto& l : li) { l.time = 0; for (size_t k = l.first; k < l.last; ++k) l.time += mv[k].t; }
        for (auto& q : chg) { R.time += mc.change_time; li[q.layer].time += mc.change_time; }
    }

    // ------------------------------------------------------------ output
    static std::string safe(const std::string& s) {
        std::string r; for (char ch : s) r += (isalnum((unsigned char)ch) || ch == '_' || ch == '-') ? ch : '_';
        return r.empty() ? "part" : r;
    }
    void advance(Text& t, double v) const {
        if (pc.flavor == PrintCfg::SMOOTHIE || pc.flavor == PrintCfg::REPETIER) return;       // no command is known for them
        t << (pc.klipper ? "SET_PRESSURE_ADVANCE ADVANCE=" : pc.flavor == PrintCfg::REPRAP ? "M572 D0 S" : "M900 K"); t.num(v, 4); t << "\n";
    }
    // G-code between two moves of a layer: after the move that ends there, the one of this rank when several do.
    struct Stop { int layer; size_t rank; double x, y; std::string text; size_t before = SIZE_MAX; };
    std::vector<Stop> stops; std::vector<std::pair<double, std::string>> from_height;       // G-code before the first layer above a height
    void place_stops() {
        for (auto& s : stops) if (s.layer >= 1 && s.layer <= (int)li.size()) {
            const auto& l = li[s.layer - 1]; double best = 1e300;
            for (size_t k = l.first; k < l.last; ++k) { double d = std::max(0.0, std::hypot(mv[k].x - s.x, mv[k].y - s.y) - 0.01) * 1e6 + std::abs((double)(k - l.first) - (double)s.rank); if (d < best) { best = d; s.before = k + 1; } }
        }
        std::stable_sort(stops.begin(), stops.end(), [](auto& a, auto& b) { return a.before < b.before; });
    }
    void write(const std::string& layer_gcode, const std::vector<std::pair<int, std::string>>& at_layer) {
        place_stops(); size_t ns = 0;
        Text t; t.s.reserve(mv.size() * 34 + 4096);
        // The body sets every mode it relies on, so it can follow any other body of a series.
        t << "G21\nG90\nM83\nG92 E0\nM107\n";
        auto temp = [&](const char* cmd, double v) { if (v > 0) { t << cmd; t.num(v, 0); t << "\n"; } };
        size_t nc = 0; int tool = R.first_slot;
        if (mc.nozzles) initial_filament(t);
        temp("M140 S", pc.b_first); temp("M104 S", pc.t_first); temp("M190 S", pc.b_first); temp("M109 S", pc.t_first);
        if (multi && !mc.nozzles) initial_filament(t);
        if (pc.advance > 0) advance(t, pc.advance);
        if (pc.labels) t << "M486 T" << std::to_string(inst.size()) << "\n";
        if (pc.exclude) {
            t << "EXCLUDE_OBJECT_DEFINE RESET=1\n";
            for (size_t k = 0; k < inst.size(); ++k) {
                Paths64 f = TranslatePaths(so[inst[k].obj]->foot, su(inst[k].dx), su(inst[k].dy)); if (f.empty()) continue;
                Rect64 b = GetBounds(f);
                t << "EXCLUDE_OBJECT_DEFINE NAME=" << safe(inst[k].name) << "_" << std::to_string(k) << " CENTER=";
                t.num(mm((b.left + b.right) / 2.0) + pc.left, 3); t << ","; t.num(mm((b.top + b.bottom) / 2.0) + pc.front, 3);
                t << " POLYGON=[["; const int64_t xs[] = {b.left, b.right, b.right, b.left}, ys[] = {b.top, b.top, b.bottom, b.bottom};
                for (int q = 0; q < 4; ++q) { if (q) t << "],["; t.num(mm((double)xs[q]) + pc.left, 2); t << ","; t.num(mm((double)ys[q]) + pc.front, 2); }
                t << "]]\n";
            }
        }
        double heat = pc.t_first, press = pc.advance, bed = pc.b_first;
        double cx = 1e9, cy = 1e9, cz = 1e9, cf = -1, ca = -1; int role = -1, fan = 0, obj = -1; float cw = -1;
        double x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
        for (size_t i = 0; i < li.size(); ++i) {
            auto& l = li[i];
            if (i % 16 == 0) progress(0.92 + 0.08 * i / li.size());
            t << ";LAYER_CHANGE\n;Z:"; t.num(l.z, 3); t << "\n;HEIGHT:"; t.num(l.h, 3); t << "\n";
            if (pc.klipper) { t << "SET_PRINT_STATS_INFO TOTAL_LAYER=" << std::to_string(li.size()) << " CURRENT_LAYER=" << std::to_string(i + 1) << "\n"; }
            use(l.z - l.h);
            if (!steps.empty()) {
                const PrintCfg& f = multi ? mc.slot[tool] : pc; const double t0 = l.own ? f.t_other : f.t_first, b0 = l.own ? pc.b_other : pc.b_first;
                if (t0 != heat) temp("M104 S", heat = t0);
                if (b0 != bed) temp("M140 S", bed = b0);
                if (f.advance != press) advance(t, press = f.advance);
            } else if (i && l.own == 0 && pc.t_other != pc.t_first) temp("M104 S", pc.t_first);      // next object: first layer again
            if (steps.empty() && l.own == 1 && i && li[i - 1].own == 0) { const PrintCfg& f = multi ? mc.slot[tool] : pc; if (f.t_other != f.t_first) temp("M104 S", f.t_other); if (pc.b_other != pc.b_first) temp("M140 S", pc.b_other); }
            if (!layer_gcode.empty()) t << layer_gcode << "\n";
            for (auto& [n, g] : at_layer) if (n == (int)i + 1) t << "; custom G-code\n" << g << "\n", cx = cy = cz = 1e9, cf = -1;
            const double mid = l.z - l.h / 2, last_mid = i ? li[i - 1].z - li[i - 1].h / 2 : 0;
            if (i) for (auto& [zz, g] : from_height) if (mid > zz && (last_mid <= zz || last_mid > mid)) t << "; custom G-code\n" << g << "\n", cx = cy = cz = 1e9, cf = -1;
            for (size_t k = l.first; k < l.last; ++k) {
                const Move& m = mv[k];
                for (; ns < stops.size() && stops[ns].before <= k; ++ns) if (k) {
                    const Move& a = mv[k - 1];
                    t << "; custom G-code\n" << stops[ns].text << "\nG90\nM83\nG0 X"; t.num(a.x + pc.left, 3); t << " Y"; t.num(a.y + pc.front, 3); t << " F"; t.num(pc.v_travel * 60, 0); t << "\nG0 Z"; t.num(a.z, 3); t << "\n";
                    cx = a.x; cy = a.y; cz = a.z; cf = ca = -1; fan = -1;
                }
                if (nc < chg.size() && chg[nc].at == k) {    // the machine changes the filament, then the head comes back from anywhere
                    change_filament(t, chg[nc], (int)i); tool = chg[nc].to; cx = m.x; cy = m.y; cz = 1e9; cf = ca = -1; fan = -1;
                }
                if (nc < chg.size() && chg[nc].at + 1 == k) { cx = cy = 1e9; ++nc; }
                if (k == 0) { cx = m.x; cy = m.y; }          // Z only,
                if (k == 1) { cx = cy = 1e9; }               // then X and Y
                if (pc.exclude && m.inst != obj) {
                    if (obj >= 0) t << "EXCLUDE_OBJECT_END NAME=" << safe(inst[obj].name) << "_" << std::to_string(obj) << "\n";
                    obj = m.inst;
                    if (obj >= 0) t << "EXCLUDE_OBJECT_START NAME=" << safe(inst[obj].name) << "_" << std::to_string(obj) << "\n";
                }
                if (pc.labels && m.inst != obj) { obj = m.inst; t << "M486 S" << std::to_string(obj < 0 ? -1 : obj) << "\n"; }
                if (m.role != TRAVEL) {
                    if (m.role != role) { role = m.role; t << ";TYPE:" << ROLE_NAMES[role] << "\n"; cw = -1; }
                    if (std::abs(m.w - cw) > 0.005) { cw = m.w; t << ";WIDTH:"; t.num(cw, 3); t << "\n"; }
                    if (m.fan != fan) { fan = m.fan; if (fan) { t << "M106 S"; t.num(fan * 2.55, 0); t << "\n"; } else t << "M107\n"; }
                }
                if (m.a < 9e4 && m.a != ca && (m.role != TRAVEL || m.len > 3)) { ca = m.a;
                    if (pc.klipper) { t << "SET_VELOCITY_LIMIT ACCEL="; t.num(ca, 0); t << "\n"; }
                    else if (pc.flavor == PrintCfg::REPRAP) { t << "M204 P"; t.num(ca, 0); t << " T"; t.num(ca, 0); t << "\n"; }
                    else if (pc.flavor == PrintCfg::REPETIER) { for (const char* k : {"M201 X", "M202 X"}) { t << k; t.num(ca, 0); t << " Y"; t.num(ca, 0); t << "\n"; } }
                    else { t << "M204 S"; t.num(ca, 0); t << "\n"; } }
                bool mx = std::abs(m.x - cx) > 5e-4, my = std::abs(m.y - cy) > 5e-4, mz = std::abs(m.z - cz) > 5e-4;
                if (!mx && !my && !mz && m.e == 0) continue;
                auto tally = [&](const Move& m) {
                    R.role_t[m.role] += m.t;
                    if (m.role != TRAVEL) { R.fil_mm += m.e; R.role_mm3[m.role] += m.e * fil(m).fil_area; R.slot_mm[m.slot] += m.e; if (m.role == TOWER) R.slot_tower[m.slot] += m.e;
                        x0 = std::min<double>(x0, m.x - m.w / 2); x1 = std::max<double>(x1, m.x + m.w / 2);
                        y0 = std::min<double>(y0, m.y - m.w / 2); y1 = std::max<double>(y1, m.y + m.w / 2); } };
                if (pc.arc > 0 && m.role != TRAVEL && m.e > 0 && !mz && k > l.first && std::abs(mv[k - 1].x - cx) < 1e-3 && std::abs(mv[k - 1].y - cy) < 1e-3) {
                    Arc a = find_arc(mv, k, std::min({l.last, nc < chg.size() ? chg[nc].at : l.last, ns < stops.size() ? stops[ns].before : l.last}), pc.arc);
                    if (a.count >= 3) {
                        const Move& b = mv[k + a.count - 1]; double e = 0; for (size_t q = 0; q < a.count; ++q) { e += mv[k + q].e; tally(mv[k + q]); }
                        t << (a.ccw ? "G3 X" : "G2 X"); t.num(b.x + pc.left, 3); t << " Y"; t.num(b.y + pc.front, 3); t << " I"; t.num(a.cx - mv[k - 1].x, 3); t << " J"; t.num(a.cy - mv[k - 1].y, 3); t << " E"; t.num(e, 5);
                        double f = std::round(m.v * 60); if (f != cf) { t << " F"; t.num(f, 0); cf = f; }
                        t << "\n"; cx = b.x; cy = b.y; k += a.count - 1; continue;
                    }
                }
                t << (m.role == TRAVEL && m.e == 0 ? "G0" : "G1");
                if (mx) { t << " X"; t.num(m.x + pc.left, 3); } if (my) { t << " Y"; t.num(m.y + pc.front, 3); } if (mz) { t << " Z"; t.num(m.z, 3); }
                if (m.e != 0) { t << " E"; t.num(m.e, 5); }
                double f = std::round(m.v * 60); if (f != cf) { t << " F"; t.num(f, 0); cf = f; }
                t << "\n"; cx = m.x; cy = m.y; cz = m.z;
                tally(m);
            }
        }
        use(-1);
        if (pc.exclude && obj >= 0) t << "EXCLUDE_OBJECT_END NAME=" << safe(inst[obj].name) << "_" << std::to_string(obj) << "\n";
        if (pc.labels && obj >= 0) t << "M486 S-1\n";
        t << "M107\n";
        R.gcode = std::move(t.s);
        R.height = 0; for (auto& l : li) R.height = std::max(R.height, l.z);
        if (peak > 0) { R.height = 0; for (auto& m : mv) if (m.role != TRAVEL) R.height = std::max<double>(R.height, m.z); }       // the last flat layers may be empty
        float b[] = {(float)x0, (float)y0, 0, (float)x1, (float)y1, (float)R.height}; std::memcpy(R.bounds, b, sizeof b);
        R.view.reserve(mv.size() * 13); float px = 0, py = 0, pz = 0; if (!mv.empty()) { px = mv[0].x; py = mv[0].y; pz = mv[0].z; }
        for (size_t i = 0; i < li.size(); ++i) {
            for (size_t k = li[i].first; k < li[i].last; ++k) { const Move& m = mv[k];
                float q[] = {px, py, pz, m.x, m.y, m.z, m.w, m.h, m.v, (float)(m.role == TRAVEL && m.e != 0 ? TRAVEL + (m.e < 0 ? 1 : 2) : m.role),
                             m.role == TRAVEL ? 0.f : (float)m.fan, m.t, (float)m.slot};
                R.view.insert(R.view.end(), q, q + 13); px = m.x; py = m.y; pz = m.z; }
            float q[] = {(float)li[i].z, (float)li[i].h, (float)li[i].time, (float)li[i].first, (float)li[i].last};
            R.layers.insert(R.layers.end(), q, q + 5);
        }
        if (std::any_of(oc.begin(), oc.end(), [](auto& c) { return c.check; })) {          // extras/print_check
            double play = 0.02; if (peak > 0) for (auto& c : oc) if (c.curve.on()) play = std::max(play, 0.3 * c.curve.slope + 0.5 * c.curve.t);       // on a slope, the squares of the map are not flat
            Hits hit = look_for_hits(R.view, TRAVEL, pc.bed_x, pc.bed_y, play);
            if (hit.moves) { Text w; w << "hit:0:"; w.num(R.view[hit.worst * 13 + 5], 3); w << ":"; w.num(hit.depth, 3); R.warnings += w.s + "\n"; }
        }
    }
};

// Layer table shared by the whole plate; adaptive heights follow the slopes.
static void layer_table(const Config& c, const Mesh* ms, size_t count, std::vector<double>& zb, std::vector<double>& h, bool several) {
    double top = 0; for (size_t k = 0; k < count; ++k) top = std::max(top, ms[k].zmax);
    double h0 = c.d("first_layer_height"), hn = c.d("layer_height"), lo = c.d("adaptive_min_height"), hi = c.d("adaptive_max_height");
    double noz = c.d("nozzle_diameter");
    if (h0 < 0.03 || hn < 0.03) throw std::runtime_error("layer heights must be at least 0.03 mm");
    if (h0 > noz || hn > noz) throw std::runtime_error("layer heights must not exceed the nozzle diameter");
    bool ad = c.b("adaptive_layers");
    if (ad && !(lo >= 0.03 && lo <= hi && hi <= noz)) throw std::runtime_error("invalid adaptive layer range");
    std::vector<double> want;                      // finest height wanted per 0.05 mm slab
    if (ad) {
        want.assign((size_t)(top / 0.05) + 2, hi);
        double cusp = c.d("adaptive_quality");
        for (size_t k = 0; k < count; ++k) for (auto& t : ms[k].t) {
            const Mesh& m = ms[k]; auto &a = m.v[t[0]], &b = m.v[t[1]], &d = m.v[t[2]];
            double ux = b[0] - a[0], uy = b[1] - a[1], uz = b[2] - a[2], vx = d[0] - a[0], vy = d[1] - a[1], vz = d[2] - a[2];
            double nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx, l = std::sqrt(nx * nx + ny * ny + nz * nz);
            if (l <= 0) continue;
            double s = std::abs(nz) / l; if (s < 0.05 || s > 0.9999) continue;
            double q = std::clamp(cusp / s, lo, hi);
            double z0 = std::min({a[2], b[2], d[2]}), z1 = std::max({a[2], b[2], d[2]});
            for (size_t k = (size_t)std::max(0.0, z0 / 0.05); k < want.size() && k * 0.05 <= z1; ++k) want[k] = std::min(want[k], q);
        }
    }
    std::vector<std::pair<double, double>> drawn;                    // extras/drawn_layers: height wanted at some points of the way up
    for (std::string s = c.s("layer_profile", ""); !s.empty();) {
        size_t e = std::min(s.find(';'), s.size()), m = s.find(':'); if (m == std::string::npos || m > e) break;
        drawn.emplace_back(Config(("v=" + s.substr(0, m)).c_str()).d("v"), std::clamp(Config(("v=" + s.substr(m + 1, e - m - 1)).c_str()).d("v"), 0.03, noz)); s.erase(0, e + 1);
    }
    auto wanted = [&](double at) {
        for (size_t k = 1; k < drawn.size(); ++k) if (at < drawn[k].first) { double t = (at - drawn[k - 1].first) / std::max(1e-6, drawn[k].first - drawn[k - 1].first); return drawn[k - 1].second + std::clamp(t, 0.0, 1.0) * (drawn[k].second - drawn[k - 1].second); }
        return drawn.back().second; };
    double z = 0, foot = 0;
    for (int k = 0, n = (int)c.d("raft_layers", 0); k < n && !c.b("spiral_vase"); ++k) { zb.push_back(z); h.push_back(k ? hn : h0); z += h.back(); if (k + 1 == n) foot = z += c.d("raft_gap", 0); }       // extras/raft: the meshes come already raised
    bool varies = ad || !drawn.empty();                              // then the loop is left with the height of that layer, not with the usual one
    while (z + (zb.empty() ? h0 : varies ? 0 : hn) * 0.5 < top - 1e-9 || zb.empty()) {
        double q = zb.empty() ? h0 : hn;
        if (ad && !zb.empty()) {
            q = hi; for (size_t k = (size_t)(z / 0.05); k < want.size() && k * 0.05 < z + q; ++k) q = std::min(q, std::max(want[k], lo));
            q = std::min(q, h.back() * 1.35 + 0.01);
            if (z + q * 0.5 >= top) break;
        }
        if (!drawn.empty() && !zb.empty()) { q = wanted(z - foot); q = wanted(z - foot + q / 2); if (z + q * 0.5 >= top) break; }
        zb.push_back(z); h.push_back(q); z += q;
        if (zb.size() > 100000) throw std::runtime_error("too many layers");
    }
    if (!several && c.b("exact_height", false) && zb.size() > 5) {   // extras/exact_height; thinner layers would need a deeper purge tower
        size_t n = zb.size(), m = 4; double miss = (top - z) / m;
        bool fits = true; for (size_t k = n - m; k < n; ++k) fits &= h[k] + miss <= noz && h[k] + miss > 0.03;
        if (fits) for (size_t k = n - m; k < n; ++k) { zb[k] = zb[k - 1] + h[k - 1]; h[k] += miss; }
    }
}
}  // namespace csl

using namespace csl;
struct csl_job { Config cfg; std::vector<Config> ocfg; std::vector<Mesh> mesh; std::vector<std::vector<Volume>> vols; std::vector<Inst> inst; std::string layer_g;
                 std::vector<std::pair<int, std::string>> at; std::vector<Plate::Stop> in; std::vector<std::pair<double, std::string>> up; Result R; std::vector<std::vector<Dab>> paint; std::vector<Colors> colors; std::vector<Config> slot; std::string change_g, initial_g; struct Part { int obj; double z0, z1; Config c; }; std::vector<Part> ranges; std::vector<std::pair<double, Config>> steps; };

API const char* csl_version() { return "1.0.0"; }
API csl_job* csl_new(const char* cfg) { return new csl_job{Config(cfg), {}, {}, {}, {}, {}, {}, {}, {}, {}, {}, {}, {}, {}, {}}; }
API void csl_free(csl_job* j) { delete j; }
// Moves of 13 values whose nozzle goes lower than what they pass over; out: deepest, its rank.
API int64_t csl_hits(const float* moves, int64_t n, double bed_x, double bed_y, double* out) {
    auto h = look_for_hits(std::vector<float>(moves, moves + n * 13), TRAVEL, bed_x, bed_y); out[0] = h.depth; out[1] = (double)h.worst; return h.moves;
}
// Deepest meeting of the cone of the nozzle with what is printed, see cone_hits; *worst: rank of the move.
API double csl_cone_hits(const float* moves, int64_t n, double bed_x, double bed_y, double tip, double cone, double reach, double slope, double play, int64_t* worst) {
    long k = -1; double d = cone_hits(std::vector<float>(moves, moves + n * 13), TRAVEL, bed_x, bed_y, tip, cone, reach, slope, play, &k); *worst = k; return d;
}
// xyz: 9 floats per triangle, in mm, lying on z = 0. Returns the object index.
API int csl_add_mesh(csl_job* j, const float* xyz, int64_t ntri, const char* cfg) {
    j->mesh.emplace_back(); j->mesh.back().load(xyz, (size_t)ntri); j->ocfg.emplace_back(cfg); j->vols.emplace_back(); j->paint.emplace_back(); j->colors.emplace_back(); return (int)j->mesh.size() - 1;
}
// Volume acting on object `obj`, in the same coordinates. density: 0..1, for INFILL. For SETTINGS, pattern holds a whole configuration.
API void csl_add_volume(csl_job* j, int obj, int kind, const float* xyz, int64_t ntri, double density, const char* pattern) {
    Volume v{kind, {}, std::clamp(density, 0.01, 1.0), pattern}; v.mesh.load(xyz, (size_t)ntri); j->vols[obj].push_back(std::move(v));
}
// Support brush: n touches of 5 doubles (kind, x, y, z, radius), in the coordinates of the object.
API void csl_add_paint(csl_job* j, int obj, const double* v, int64_t n) {
    for (int64_t i = 0; i < n; ++i, v += 5) j->paint[obj].push_back({(int)v[0], v[1], v[2], v[3], v[4]});
}
// Filament of the project, in order: full configuration of what is printed with it.
API void csl_add_slot(csl_job* j, const char* cfg) { j->slot.emplace_back(cfg); }
API void csl_change_gcode(csl_job* j, const char* change, const char* initial) { j->change_g = change; j->initial_g = initial; }
// Body of an assembled object; it is also part of the mesh of the object. Later bodies win where they overlap.
API void csl_add_body(csl_job* j, int obj, int slot, const float* xyz, int64_t ntri) {
    auto& b = j->colors[obj].bodies; b.emplace_back(); b.back().first = slot; b.back().second.load(xyz, (size_t)ntri);
}
// Painted triangles of one filament.
API void csl_add_faces(csl_job* j, int obj, int slot, const float* xyz, int64_t ntri) { for (int64_t i = 0; i < ntri; ++i) j->colors[obj].add_face(slot, xyz + i * 9); }
// Color brush: n touches of 8 doubles (filament, x, y, z, radius, normal).
API void csl_add_colors(csl_job* j, int obj, const double* v, int64_t n) {
    for (int64_t i = 0; i < n; ++i, v += 8) j->colors[obj].dabs.push_back({(int)v[0], v[1], v[2], v[3], v[4], v[5], v[6], v[7]});
}
API void csl_add_band(csl_job* j, int obj, int slot, double z0, double z1) { j->colors[obj].bands.push_back({z0, z1, slot}); }
// Other settings of the object between two heights: complete configuration, applied to walls, infill and speeds.
API void csl_add_range(csl_job* j, int obj, double z0, double z1, const char* cfg) { j->ranges.push_back({obj, z0, z1, Config(cfg)}); }
// Settings of the plate from the height z on, until the next step: complete configuration of the printer and of the first filament.
API void csl_add_step(csl_job* j, double z, const char* cfg) { j->steps.emplace_back(z, Config(cfg)); }
API void csl_add_instance(csl_job* j, int obj, double dx, double dy, const char* name) { j->inst.push_back({obj, dx, dy, name}); }
API void csl_layer_gcode(csl_job* j, const char* text) { j->layer_g = text; }
API void csl_gcode_at(csl_job* j, int layer, const char* text) { j->at.emplace_back(layer, text); }
API void csl_gcode_from(csl_job* j, double z, const char* text) { j->up.emplace_back(z, text); }
API void csl_gcode_in(csl_job* j, int layer, int rank, double x, double y, const char* text) { j->in.push_back({layer, (size_t)std::max(0, rank), x, y, text}); }
// False when the curved surfaces would make the head hit something: to do again without them.
static bool slice_plate(csl_job* j, int (*cb)(double), bool flat) {
    if (j->inst.empty()) throw std::runtime_error("nothing to slice");
    for (auto& m : j->mesh) if (m.t.empty()) throw std::runtime_error("empty mesh");
    Plate p(j->cfg, j->R); p.stops = j->in; p.from_height = j->up;
    for (auto& c : j->ocfg) p.oc.emplace_back(c);
    p.ranges.resize(p.oc.size()); for (auto& r : j->ranges) p.ranges[r.obj].push_back({r.z0, r.z1, ObjCfg(r.c)});
    p.colors = std::move(j->colors); p.set_filaments(j->slot, j->cfg, j->change_g, j->initial_g);
    p.mesh = std::move(j->mesh); p.vols = std::move(j->vols); p.paint = std::move(j->paint); p.inst = j->inst;
    for (auto& [z, c] : j->steps) p.steps.push_back({z, PrintCfg(c)});
    std::stable_sort(p.steps.begin(), p.steps.end(), [](auto& a, auto& b) { return a.z < b.z; });
    p.progress = [cb](double f) { if (cb && cb(f)) throw Cancelled(); };
    layer_table(j->cfg, p.mesh.data(), p.mesh.size(), p.zb, p.h, p.multi);
    bool own = false;                                                // layers of their own for some objects; one filament only, the purge tower needs common ones
    if (!p.multi) for (auto& c : j->ocfg) for (const char* k : {"layer_height", "adaptive_layers", "adaptive_quality", "adaptive_min_height", "adaptive_max_height", "exact_height", "layer_profile"}) own |= c.s(k, "") != j->cfg.s(k, "");
    if (own) {
        p.own_zb.resize(p.mesh.size()); p.own_h.resize(p.mesh.size());
        for (size_t k = 0; k < p.mesh.size(); ++k) layer_table(j->ocfg[k], &p.mesh[k], 1, p.own_zb[k], p.own_h[k], false);
        for (auto& c : p.oc) c.brick = false;                        // raised walls would be in the way of the thinner layers of the others
    }
    if (p.multi || flat) for (auto& c : p.oc) c.curve = {};
    p.slice_all();
    if (p.multi) {
        p.toolpaths_multi(); p.whole.clear(); p.pc = p.mc.slot[p.R.first_slot]; p.pc.b_first = p.mc.bed_first; p.pc.b_other = p.mc.bed_other;
    } else p.toolpaths();
    bool any = false; for (auto& m : p.mv) any |= m.role != TRAVEL;
    if (!any) throw std::runtime_error("no toolpath: the model may be too thin or empty");
    p.write(j->layer_g, j->at);
    if (p.peak > 0) {                                            // extras/curved_tops: the whole plate stays flat rather than a collision
        const CurveCfg& c = std::find_if(p.oc.begin(), p.oc.end(), [](auto& o) { return o.curve.on(); })->curve;
        if (cone_hits(j->R.view, TRAVEL, p.pc.bed_x, p.pc.bed_y, c.tip, c.cone, c.reach, c.slope, 2 * c.t + 0.1) > 0) {
            j->mesh = std::move(p.mesh); j->vols = std::move(p.vols); j->paint = std::move(p.paint); j->colors = std::move(p.colors);
            j->R = Result(); j->R.warnings = "curved_hit:0\n"; return false;
        }
    }
    p.progress(1.0);
    return true;
}
// Returns 0, or 1 on error (csl_error), or 2 when cancelled by the callback.
API int csl_run(csl_job* j, int (*cb)(double)) {
    try { if (!slice_plate(j, cb, false)) slice_plate(j, cb, true); return 0; }
    catch (const Cancelled&) { return 2; }
    catch (const std::exception& e) { j->R.error = e.what(); return 1; }
}
API const char* csl_error(csl_job* j) { return j->R.error.c_str(); }
API const char* csl_warnings(csl_job* j) { return j->R.warnings.c_str(); }
API const char* csl_gcode(csl_job* j, int64_t* n) { *n = (int64_t)j->R.gcode.size(); return j->R.gcode.data(); }
API const float* csl_moves(csl_job* j, int64_t* n) { *n = (int64_t)j->R.view.size() / 13; return j->R.view.data(); }
API const float* csl_layers(csl_job* j, int64_t* n) { *n = (int64_t)j->R.layers.size() / 5; return j->R.layers.data(); }
// out[0..3]: time s, filament mm, height mm, contact mm2; [4..9] bounds; [10..22] mm3 per role; [23..36] seconds per role.
API void csl_stats(csl_job* j, double* out) {
    auto& r = j->R; out[0] = r.time; out[1] = r.fil_mm; out[2] = r.height; out[3] = r.contact;
    for (int i = 0; i < 6; ++i) out[4 + i] = r.bounds[i];
    for (int i = 0; i < TRAVEL; ++i) out[10 + i] = r.role_mm3[i];
    for (int i = 0; i <= TRAVEL; ++i) out[23 + i] = r.role_t[i];
}
// out[0..2]: changes, first filament, last filament; [3..7] tower x, y, width, depth, height; then per filament: [8..] printed mm, [24..] of which tower, [40..] purged by the machine.
API void csl_filaments(csl_job* j, double* out) {
    auto& r = j->R; out[0] = r.changes; out[1] = r.first_slot; out[2] = r.last_slot; for (int i = 0; i < 5; ++i) out[3 + i] = r.tower[i];
    for (int i = 0; i < 16; ++i) { out[8 + i] = r.slot_mm[i]; out[24 + i] = r.slot_tower[i]; out[40 + i] = r.slot_flush[i]; }
}

API csl::ViewResult* csl_view(const char* text, int64_t n, double filament_diameter) {
    auto* r = new csl::ViewResult(); parse_gcode(text, (size_t)n, filament_diameter, *r); return r;
}
API void csl_view_free(csl::ViewResult* r) { delete r; }
API const float* csl_view_moves(csl::ViewResult* r, int64_t* n) { *n = (int64_t)r->view.size() / 13; return r->view.data(); }
API const float* csl_view_layers(csl::ViewResult* r, int64_t* n) { *n = (int64_t)r->layers.size() / 5; return r->layers.data(); }

// what: 1 heatshrink 11/4, 2 heatshrink 12/4, 3 MeatPack; negative: the way back, `size` being the length of the result.
API std::string* csl_pack(const char* data, int64_t n, int what, int64_t size) {
    std::string s(data, (size_t)n); int w = std::abs(what) == 1 ? 11 : 12;
    return new std::string(what == 3 ? meat(s) : what == -3 ? unmeat(s) : what > 0 ? shrink(s, w, 4) : expand(s, w, 4, (size_t)size));
}
API const char* csl_pack_data(std::string* s, int64_t* n) { *n = (int64_t)s->size(); return s->data(); }
API void csl_pack_free(std::string* s) { delete s; }

// Two closed halves of a mesh cut by the plane z. The soups belong to the handle.
struct csl_halves { std::vector<float> lower, upper; };
API csl_halves* csl_cut(const float* xyz, int64_t ntri, double z) {
    auto* r = new csl_halves(); Mesh m; m.load(xyz, (size_t)ntri); m.cut_at(z, r->lower, r->upper); return r;
}
// The same with pegs and holes on both faces (Mesh::read_joints).
API csl_halves* csl_cut_joined(const float* xyz, int64_t ntri, double z, const double* low, int64_t nlow, const double* up, int64_t nup) {
    auto* r = new csl_halves(); Mesh m; m.load(xyz, (size_t)ntri); m.cut_at(z, r->lower, r->upper, Mesh::read_joints(low, nlow), Mesh::read_joints(up, nup)); return r;
}
// Section at a height, in `lower`: rank of the contour, x, y of each point. Three values a point, whole triples of points.
API csl_halves* csl_section(const float* xyz, int64_t ntri, double z) {
    auto* r = new csl_halves(); Mesh m; m.load(xyz, (size_t)ntri); int n = 0;
    for (auto& p : m.section_at(z)) { for (auto& q : p) for (double v : {(double)n, mm((double)q.x), mm((double)q.y)}) r->lower.push_back((float)v); ++n; }
    while (r->lower.size() % 9) r->lower.push_back(-1); return r;
}
// Which of these places have material all around a contour, from a height to another one.
API void csl_fits(const float* xyz, int64_t ntri, const double* ring, int m, const double* at, int count, double z0, double z1, double margin, uint8_t* out) {
    Mesh mesh; mesh.load(xyz, (size_t)ntri); const int steps = std::max(1, (int)std::ceil(std::abs(z1 - z0) / 0.4)); std::fill(out, out + count, (uint8_t)1);
    Paths64 in, last;                                                // what every height has: a place inside it is inside each of them
    for (int s = 0; s <= steps && (s == 0 || !in.empty()); ++s) {
        Paths64 raw = mesh.section_at(z0 + (z1 - z0) * s / steps); if (s && raw == last) continue;
        const Paths64 here = offs(raw, -margin); in = s ? inter(in, here) : here; last = std::move(raw);
    }
    const RegionIndex room(in);
    parallel_for(count, [&](int k) {
        Path64 p; for (int j = 0; j < m; ++j) p.emplace_back(su(ring[2 * j] + at[2 * k]), su(ring[2 * j + 1] + at[2 * k + 1]));
        for (size_t j = 0; j < p.size() && out[k]; ++j) if (!room.inside(p[j]) || room.crosses(p[j], p[(j + 1) % p.size()])) out[k] = 0;
        if (out[k]) for (auto& hole : in) if (PointInPolygon(hole[0], p) == PointInPolygonResult::IsInside) { out[k] = 0; break; }       // a void inside the contour
    });
}
// Fewer triangles, in `lower`.
API csl_halves* csl_simplify(const float* xyz, int64_t ntri, double tolerance, int64_t target) {
    auto* r = new csl_halves(); Mesh m; m.load(xyz, (size_t)ntri); Simplifier s(m, tolerance); s.run((size_t)std::max<int64_t>(target, 4)); s.write(r->lower); return r;
}
// Pockets that a flat roof closes, in `lower`, nine values each: height of the roof, depth, area, middle, smallest and largest corners.
API csl_halves* csl_pockets(const float* xyz, int64_t ntri, double width, double depth) {
    auto* r = new csl_halves(); Mesh m; m.load(xyz, (size_t)ntri); const double step = std::max(0.1, (m.zmax - m.zmin) / 1500);
    std::vector<double> zs; for (double z = m.zmin + step / 2; z < m.zmax; z += step) zs.push_back(z);
    std::atomic<int> bad{0}; auto S = m.slice(zs, bad, [] {}); const int n = (int)S.size(); std::vector<std::vector<float>> found(n);
    parallel_for(n - 1, [&](int i) {
        for (auto& R : islands(opening(diff(S[i + 1], S[i]), width / 2))) {
            const double a = area_mm2(R); if (a < 0.7 * width * width) continue;
            double edge = 0; for (auto& p : R) edge += mm(Length(p, true));
            if (area_mm2(inter(offs(R, 0.3), S[i])) < 0.6 * 0.3 * edge) continue;          // open on its sides
            int k = i; while (k >= 0 && area_mm2(inter(R, S[k])) < 0.2 * a) --k;
            if (k < 0 || (i - k) * step < depth) continue;                                 // no floor, or a mere line
            if (area_mm2(inter(R, S[std::max(0, k - 1)])) < 0.6 * a) continue;
            Rect64 b = GetBounds(R); const double c[] = {m.zmin + (i + 1) * step, (i - k) * step, a, mm(b.left + b.right) / 2, mm(b.top + b.bottom) / 2, mm((double)b.left), mm((double)b.top), mm((double)b.right), mm((double)b.bottom)};
            for (double v : c) found[i].push_back((float)v);
        }
    });
    for (auto& f : found) r->lower.insert(r->lower.end(), f.begin(), f.end());
    return r;
}
API void csl_cut_free(csl_halves* r) { delete r; }
API const float* csl_cut_part(csl_halves* r, int upper, int64_t* ntri) {
    auto& v = upper ? r->upper : r->lower; *ntri = (int64_t)v.size() / 9; return v.data();
}

// Shadow of a triangle soup on squares of `cell` mm, from x0, y0. whole: every square that it touches; otherwise the
// squares whose middle is in it.
// Height of the material that stands on the bed at the middle of each square, up to its first underside; 0 where nothing touches the bed.
API void csl_columns(const float* xyz, int64_t ntri, double cell, double x0, double y0, int nx, int ny, float* out) {
    std::vector<std::vector<std::pair<float, int8_t>>> hit((size_t)nx * ny); std::fill(out, out + (size_t)nx * ny, 0.f);
    for (int64_t t = 0; t < ntri; ++t) {
        const float* p = xyz + t * 9; const double ax = p[0], ay = p[1], bx = p[3], by = p[4], cx = p[6], cy = p[7], A = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax);
        if (std::abs(A) < 1e-12) continue;
        // Middles are moved by a hair: they then never fall on an edge of a drawing in round numbers.
        const double ex = x0 + 0.5 * cell + 1.234e-5, ey = y0 + 0.5 * cell + 2.345e-5;
        const int i0 = std::max(0, (int)std::ceil((std::min({ax, bx, cx}) - ex) / cell)), i1 = std::min(nx - 1, (int)std::floor((std::max({ax, bx, cx}) - ex) / cell));
        const int j0 = std::max(0, (int)std::ceil((std::min({ay, by, cy}) - ey) / cell)), j1 = std::min(ny - 1, (int)std::floor((std::max({ay, by, cy}) - ey) / cell));
        for (int j = j0; j <= j1; ++j) for (int i = i0; i <= i1; ++i) {
            const double x = ex + i * cell, y = ey + j * cell, u = ((bx - x) * (cy - y) - (by - y) * (cx - x)) / A, v = ((cx - x) * (ay - y) - (cy - y) * (ax - x)) / A, w = 1 - u - v;
            if (u >= 0 && v >= 0 && w >= 0) hit[(size_t)j * nx + i].emplace_back((float)(u * p[2] + v * p[5] + w * p[8]), (int8_t)(A > 0 ? 1 : -1));       // up: leaves the material
        }
    }
    for (size_t k = 0; k < hit.size(); ++k) {
        auto& h = hit[k]; if (h.empty()) continue;
        std::sort(h.begin(), h.end(), [](auto& a, auto& b) { return a.first < b.first || (a.first == b.first && a.second < b.second); }); if (h[0].first > 0.05f) continue;
        int in = 0; for (auto& [z, s] : h) { in -= s; if (in <= 0) { out[k] = z; break; } }
    }
}

API void csl_shadow(const float* xyz, int64_t ntri, double cell, double x0, double y0, int nx, int ny, int whole, uint8_t* out) {
    auto mark = [&](double x, double y) { int i = (int)std::floor(x), j = (int)std::floor(y); if (i >= 0 && j >= 0 && i < nx && j < ny) out[(size_t)j * nx + i] = 1; };
    for (int64_t t = 0; t < ntri; ++t) {
        double q[3][2]; for (int k = 0; k < 3; ++k) { q[k][0] = (xyz[t * 9 + k * 3] - x0) / cell; q[k][1] = (xyz[t * 9 + k * 3 + 1] - y0) / cell; }
        if (whole) for (int k = 0; k < 3; ++k) {
            const double *a = q[k], *b = q[(k + 1) % 3]; int n = std::max(1, (int)std::ceil(2 * std::max(std::abs(b[0] - a[0]), std::abs(b[1] - a[1]))));
            for (int s = 0; s <= n; ++s) mark(a[0] + (b[0] - a[0]) * s / n, a[1] + (b[1] - a[1]) * s / n);
        }
        double A = (q[1][0] - q[0][0]) * (q[2][1] - q[0][1]) - (q[1][1] - q[0][1]) * (q[2][0] - q[0][0]); if (std::abs(A) < 1e-12) continue;
        int j0 = std::max(0, (int)std::floor(std::min({q[0][1], q[1][1], q[2][1]}))), j1 = std::min(ny - 1, (int)std::ceil(std::max({q[0][1], q[1][1], q[2][1]})));
        for (int j = j0; j <= j1; ++j) {                             // from one side to the other on the line of the middles
            double y = j + 0.5, lo = 1e300, hi = -1e300;
            for (int k = 0; k < 3; ++k) { const double *a = q[k], *b = q[(k + 1) % 3]; if ((a[1] > y) != (b[1] > y)) { double x = a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1]); lo = std::min(lo, x); hi = std::max(hi, x); } }
            for (int i = std::max(0, (int)std::ceil(lo - 0.5)); i <= std::min(nx - 1, (int)std::floor(hi - 0.5)); ++i) out[(size_t)j * nx + i] = 1;
        }
    }
}

// Isometric picture of a triangle soup: size x size RGBA, transparent background.
API void csl_picture(const float* xyz, int64_t ntri, int size, uint8_t* rgba) {
    const int S = 3, n = size * S;
    const double a = -60 * PI_ / 180, b = 32 * PI_ / 180, ca = std::cos(a), sa = std::sin(a), cb = std::cos(b), sb = std::sin(b);
    auto project = [&](const float* p, double* o) {
        double d = p[0] * ca + p[1] * sa;
        o[0] = -p[0] * sa + p[1] * ca; o[1] = -d * sb + p[2] * cb; o[2] = d * cb + p[2] * sb; };
    double lo[2] = {1e300, 1e300}, hi[2] = {-1e300, -1e300}, q[3][3];
    for (int64_t i = 0; i < ntri * 3; ++i) { project(xyz + i * 3, q[0]); for (int k = 0; k < 2; ++k) { lo[k] = std::min(lo[k], q[0][k]); hi[k] = std::max(hi[k], q[0][k]); } }
    double scale = 0.92 * n / std::max({hi[0] - lo[0], hi[1] - lo[1], 1e-6});
    double ox = n / 2.0 - scale * (lo[0] + hi[0]) / 2, oy = n / 2.0 + scale * (lo[1] + hi[1]) / 2;
    std::vector<float> depth((size_t)n * n, -1e30f), shade((size_t)n * n, 0.f);
    for (int64_t i = 0; i < ntri; ++i) {
        const float* p = xyz + i * 9;
        for (int k = 0; k < 3; ++k) { project(p + k * 3, q[k]); q[k][0] = ox + scale * q[k][0]; q[k][1] = oy - scale * q[k][1]; }
        double ux = p[3] - p[0], uy = p[4] - p[1], uz = p[5] - p[2], vx = p[6] - p[0], vy = p[7] - p[1], vz = p[8] - p[2];
        double nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx, l = std::sqrt(nx * nx + ny * ny + nz * nz);
        if (l <= 0) continue;
        float sh = (float)(0.45 + 0.40 * std::max(0.0, (0.35 * nx - 0.5 * ny + 0.8 * nz) / l) + 0.15 * std::max(0.0, (nx * ca * cb + ny * sa * cb + nz * sb) / l));
        double A = (q[1][0] - q[0][0]) * (q[2][1] - q[0][1]) - (q[1][1] - q[0][1]) * (q[2][0] - q[0][0]);
        if (std::abs(A) < 1e-9) continue;
        int x0 = std::max(0, (int)std::floor(std::min({q[0][0], q[1][0], q[2][0]}))), x1 = std::min(n - 1, (int)std::ceil(std::max({q[0][0], q[1][0], q[2][0]})));
        int y0 = std::max(0, (int)std::floor(std::min({q[0][1], q[1][1], q[2][1]}))), y1 = std::min(n - 1, (int)std::ceil(std::max({q[0][1], q[1][1], q[2][1]})));
        for (int y = y0; y <= y1; ++y) for (int x = x0; x <= x1; ++x) {
            double px = x + 0.5, py = y + 0.5;
            double w1 = ((px - q[0][0]) * (q[2][1] - q[0][1]) - (py - q[0][1]) * (q[2][0] - q[0][0])) / A;
            double w2 = ((q[1][0] - q[0][0]) * (py - q[0][1]) - (q[1][1] - q[0][1]) * (px - q[0][0])) / A;
            if (w1 < 0 || w2 < 0 || w1 + w2 > 1) continue;
            float z = (float)(q[0][2] + w1 * (q[1][2] - q[0][2]) + w2 * (q[2][2] - q[0][2]));
            size_t k = (size_t)y * n + x; if (z > depth[k]) { depth[k] = z; shade[k] = sh; }
        }
    }
    for (int y = 0; y < size; ++y) for (int x = 0; x < size; ++x) {
        double s = 0; int c = 0;
        for (int j = 0; j < S; ++j) for (int i = 0; i < S; ++i) { float v = shade[(size_t)(y * S + j) * n + x * S + i]; if (v > 0) { s += v; ++c; } }
        uint8_t g = c ? (uint8_t)std::min(255.0, 235 * s / c) : 0, *o = rgba + ((size_t)y * size + x) * 4;
        o[0] = o[1] = o[2] = g; o[3] = (uint8_t)(255 * c / (S * S));
    }
}
