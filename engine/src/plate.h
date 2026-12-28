// Per-object slicing pipeline: sections -> walls -> surfaces -> toolpaths.
#pragma once
#include <memory>
#include <random>
#include <string>
#include "check.h"
#include "config.h"
#include "curved.h"
#include "fronts.h"
#include "patterns.h"
#include "medial.h"
#include "mesh.h"
#include "multi.h"
#include "interlock.h"
#include "support.h"

namespace csl {
enum Role : uint8_t { OUTER, INNER, OVERHANG, SOLID, TOP, BRIDGE, SPARSE, GAP, SUPPORT, IFACE, SKIRT, IRON, TOWER, TRAVEL };

// Cross-section of a line of width w and height h: rectangle with rounded ends.
inline double line_area(double w, double h) { return w > h ? (w - h) * h + PI_ * h * h / 4 : PI_ * w * h / 4; }
inline double line_spacing(double w, double h) { return w - h * (1 - PI_ / 4); }

struct ObjCfg {
    int walls, top_n, bottom_n; double top_mm, bottom_mm;
    double w_outer, w_inner, w_infill, w_solid, w_top, w_support, w_first;
    double density, infill_angle, overlap; std::string pattern, top_pattern, bottom_pattern;
    bool avoid, adapt, outer_first, thin_walls, gap_fill, ironing, vase, fuzzy, detect_overhang;
    double iron_spacing, iron_flow, fuzzy_amp, fuzzy_step;
    double xy_comp, elephant, bridge_flow, nozzle, flow;
    std::string seam;
    bool gradual = false;                                     // extras/overhang_steps
    double bare_bridge = 0;                                   // extras/bare_bridges: longest one, 0 = all supported
    bool brick = false;                                       // extras/brick
    bool check = false;                                       // extras/print_check
    bool trees = false; double trees_angle = 40;              // extras/tree_infill
    int raft = 0; double raft_wide = 3;                       // extras/raft: layers under the object, how far they go around it
    int every = 1; double thick_most = 0.8;                   // extras/thick_infill: layers printed at once, thickest line (share of the nozzle)
    double small_speed = 1, small_len = 0;                    // extras/small_walls: share of the speed, longest contour (mm)
    double ears = 0;                                          // extras/brim_ears: sharpest angle that still gets no brim, 0 = brim all around
    double hole_comp = 0, hole_max = 0;                       // extras/holes: on the diameter
    double scarf = 0, scarf_angle = 0;                        // extras/scarf: length, 0 = usual seam
    double dense_walls, dense_top, dense_density;             // extras/dense_skin
    CurveCfg curve;                                           // extras/curved_tops
    double brim, brim_gap, sup_density, iface_density, paint_depth;
    double arc_speed = 0, arc_pitch = 0, arc_most = 0;        // extras/arc_overhangs
    int mix = -1, mix_own = 1, mix_other = 1; double lock_width = 0, lock_depth = 0;      // extras/mix_filaments, extras/interlock
    int slot, wall_slot, infill_slot, sup_slot, iface_slot;   // filaments, -1: the one of the object
    SupportCfg sup;
    double v_outer, v_inner, v_overhang, v_solid, v_top, v_bridge, v_sparse, v_gap, v_support, v_iface, v_iron, v_first;
    explicit ObjCfg(const Config& c) {
        walls = c.i("wall_count"); top_n = c.i("top_layers"); bottom_n = c.i("bottom_layers");
        top_mm = c.d("top_thickness"); bottom_mm = c.d("bottom_thickness");
        w_outer = c.d("outer_wall_width"); w_inner = c.d("inner_wall_width"); w_infill = c.d("infill_width");
        w_solid = c.d("solid_infill_width"); w_top = c.d("top_surface_width"); w_support = c.d("support_width");
        w_first = c.d("first_layer_width");
        density = std::clamp(c.d("infill_density") / 100, 0.0, 1.0); pattern = c.s("infill_pattern"); top_pattern = c.s("top_pattern", "zigzag"); bottom_pattern = c.s("bottom_pattern", "zigzag");
        infill_angle = c.d("infill_angle"); overlap = walls > 0 ? c.d("infill_overlap") / 100 : 0;
        avoid = c.b("avoid_crossing_walls"); adapt = c.b("adaptive_walls"); outer_first = c.s("wall_order") == "outer_first"; thin_walls = c.b("thin_walls"); gap_fill = c.b("gap_fill");
        ironing = c.b("ironing"); iron_spacing = c.d("ironing_spacing"); iron_flow = c.d("ironing_flow") / 100;
        vase = c.b("spiral_vase"); fuzzy = c.b("fuzzy_skin"); fuzzy_amp = c.d("fuzzy_skin_thickness"); fuzzy_step = c.d("fuzzy_skin_distance");
        detect_overhang = c.b("detect_overhangs");
        xy_comp = c.d("xy_compensation"); elephant = c.d("elephant_foot"); bridge_flow = c.d("bridge_flow") / 100;
        nozzle = c.d("nozzle_diameter"); flow = c.d("flow_ratio"); seam = c.s("seam_position");
        slot = c.i("slot"); wall_slot = c.i("wall_filament") - 1; infill_slot = c.i("infill_filament") - 1;
        sup_slot = c.i("support_filament") - 1; iface_slot = c.i("support_interface_filament") - 1; paint_depth = c.d("paint_depth");
        if (c.b("arc_overhangs", false) && !vase) { arc_speed = std::max(0.1, c.d("arc_speed", 5)); arc_pitch = nozzle * std::clamp(c.d("arc_spacing", 90), 40.0, 120.0) / 100; arc_most = c.d("arc_reach", 0); }
        mix = (int)c.d("mix_filament", 0) - 1; mix_own = (int)c.d("mix_own_layers", 1); mix_other = (int)c.d("mix_other_layers", 1);
        if (c.b("interlock", false)) lock_width = c.d("interlock_width", 0.8), lock_depth = c.d("interlock_depth", 1.6);
        gradual = c.b("overhang_gradual", false);
        bare_bridge = c.b("support_skip_bridges", false) ? c.d("support_bridge_max", 0) : 0;
        brick = c.b("brick_layers", false);
        check = c.b("print_check", false);
        trees = c.b("tree_infill", false); trees_angle = c.d("tree_infill_angle", 40);
        raft = vase ? 0 : (int)c.d("raft_layers", 0); raft_wide = c.d("raft_expansion", 3);
        every = (int)c.d("infill_every", 1); thick_most = c.d("infill_thickest", 80) / 100;
        small_speed = c.d("small_speed", 100) / 100; small_len = 2 * PI_ * c.d("small_radius", 0);
        ears = c.b("brim_ears", false) ? c.d("brim_ears_angle", 125) : 0;
        hole_comp = c.d("hole_compensation", 0); hole_max = c.d("hole_max", 0);
        scarf = c.b("scarf_seam", false) ? c.d("scarf_length", 0) : 0; scarf_angle = c.d("scarf_angle", 180);
        dense_walls = c.d("dense_walls", 0); dense_top = c.d("dense_top", 0); dense_density = std::clamp(c.d("dense_density", 0) / 100, 0.01, 1.0);
        if (c.b("curved_tops", false)) {
            auto slope = [](double a) { return std::tan(std::clamp(a, 0.0, 80.0) * PI_ / 180); };
            curve.sheets = std::clamp(c.i("curved_sheets"), 1, 8); curve.cone = slope(c.d("nozzle_angle", 0)); curve.reach = c.d("nozzle_reach", 0); curve.tip = c.d("nozzle_flat", 0) / 2;
            curve.slope = std::min(slope(c.d("curved_slope", 0)), curve.cone); curve.speed = c.d("curved_speed", 0); curve.az = c.d("z_acceleration", 0); curve.solo = c.b("one_by_one", false); curve.t = c.d("layer_height");
        }
        brim = c.d("brim_width"); brim_gap = c.d("brim_gap");
        sup_density = std::clamp(c.d("support_density") / 100, 0.02, 1.0);
        iface_density = std::clamp(c.d("support_interface_density") / 100, 0.05, 1.0);
        sup.enable = c.b("support_enable"); sup.tree = c.s("support_type") == "tree"; sup.plate_only = c.b("support_plate_only");
        sup.threshold = c.d("support_threshold"); sup.xy_gap = c.d("support_xy_gap"); sup.z_gap = c.d("support_z_gap");
        sup.iface_layers = c.i("support_interface_layers"); sup.width = w_support;
        sup.tip_dist = c.d("support_tip_distance"); sup.branch_max_r = c.d("support_branch_diameter") / 2;
        // Branches and gaps that a large nozzle can draw.
        sup.grow = std::max(1.0, nozzle / 0.6); sup.tip_dist = std::max(sup.tip_dist, 5 * nozzle); sup.branch_max_r = std::max(sup.branch_max_r, 1.5 * nozzle);
        v_outer = c.d("outer_wall_speed"); v_inner = c.d("inner_wall_speed"); v_overhang = c.d("overhang_speed");
        v_solid = c.d("solid_infill_speed"); v_top = c.d("top_surface_speed"); v_bridge = c.d("bridge_speed");
        v_sparse = c.d("infill_speed"); v_gap = c.d("gap_fill_speed"); v_support = c.d("support_speed");
        v_iface = c.d("support_interface_speed"); v_iron = c.d("ironing_speed"); v_first = c.d("first_layer_speed");
        if (vase) { walls = 1; top_n = 0; top_mm = 0; density = 0; sup.enable = false; thin_walls = gap_fill = false; }
        for (double w : {w_outer, w_inner, w_infill, w_solid, w_top, w_support, w_first})
            if (w < 0.05) throw std::runtime_error("line widths must be at least 0.05 mm");
    }
    double speed(Role r) const {
        switch (r) {
            case OUTER: return v_outer; case INNER: return v_inner; case OVERHANG: return v_overhang;
            case SOLID: return v_solid; case TOP: return v_top; case BRIDGE: return v_bridge;
            case SPARSE: return v_sparse; case GAP: return v_gap; case SUPPORT: return v_support;
            case IFACE: return v_iface; case IRON: return v_iron; default: return v_first;
        }
    }
};

// Volume that changes the objects it crosses instead of being printed.
enum VolumeKind { NEGATIVE = 1, BLOCKER = 2, ENFORCER = 3, INFILL = 4, SETTINGS = 5 };       // SETTINGS: its pattern is a whole configuration
struct Volume { int kind; Mesh mesh; double density = 0; std::string pattern; };
// Touch of the brush: sphere of radius r, BLOCKER, ENFORCER or SEAM.
constexpr int SEAM = 4;
struct Dab { int kind; double x, y, z, r; };

struct ExPath {
    Path64 p; double w = 0, h = 0, area = 0; Role role = SPARSE;
    double speed = 0;                // 0: the one of its role
    double lift = 0, thick = 1;      // printed above its layer (mm), share of the layer height it fills
    std::vector<double> ws;          // local widths (variable width lines)
    std::vector<float> share;        // per segment: part of the thickness it fills (bevelled seam)
    std::vector<char> over;          // per segment: hangs over nothing (1), or 2 to 5: by a quarter, a half, three quarters, whole
};
struct Loop { ExPath path; int depth; bool hole; };
// Settings of an object between two heights (extras/height_ranges).
struct Range { double z0, z1; ObjCfg c; };
inline const ObjCfg& config_at(const ObjCfg& c, const std::vector<Range>& ranges, double z) { for (auto& r : ranges) if (z >= r.z0 && z < r.z1) return r.c; return c; }
struct Island {
    std::vector<Loop> loops;
    std::vector<std::vector<ExPath>> fronts;                         // printed before the walls, one after the other (fronts.h)
    std::vector<ExPath> gaps, solid, bridge, sparse, top, iron;
    Paths64 room;                    // place left for what is drawn over several layers (extras/tree_infill, extras/thick_infill)
    Pt anchor; int slot = 0; bool in_order = false, top_free = false; const ObjCfg* own = nullptr;       // own: settings of the zone it is in (extras/settings_zone); in_order: first layer drawn line after line, top_free: top drawn in any order
};
struct ObjLayer { std::vector<Island> isl; std::vector<ExPath> support; RegionIndex outline; };
struct SlicedObj {
    std::vector<Paths64> S; std::vector<ObjLayer> L; Paths64 foot; std::atomic<int> repaired{0};
    double contact_mm2 = 0; std::string warn; std::vector<Trouble> trouble; std::vector<std::unique_ptr<ObjCfg>> zone_cfg;
    std::vector<Curved> curved; std::vector<Paths64> under_curves; double curved_mm2 = 0, stepped_mm2 = 0;      // extras/curved_tops
};

class ObjectSlicer {
    const ObjCfg& c; const std::vector<Range>& ranges; const std::vector<double>&zb, &h; SlicedObj& o; std::function<void()> tick;
    std::vector<Paths64> dense, block, force; const Volume* infill_vol = nullptr; std::vector<Regions> parts; std::vector<std::vector<Paths64>> zones;
    int base = 0; Paths64 under;                             // layers of the raft, and their outline
public:
    std::vector<Around> around;                              // other objects of the plate, for extras/curved_tops
    ObjectSlicer(const ObjCfg& c_, const std::vector<Range>& r_, const std::vector<double>& zb_, const std::vector<double>& h_, SlicedObj& o_, std::function<void()> t)
        : c(c_), ranges(r_), zb(zb_), h(h_), o(o_), tick(std::move(t)) {}

    void run(const Mesh& m, const std::vector<Volume>& vols = {}, const std::vector<Dab>& paint = {}, const Colors& colors = {}) {
        int n = (int)zb.size();
        std::vector<double> zs(n);
        for (int i = 0; i < n; ++i) zs[i] = zb[i] + h[i] / 2;
        o.S = m.slice(zs, o.repaired, tick);
        std::atomic<int> ignore{0};
        for (auto& v : vols) {
            auto V = v.mesh.slice(zs, ignore, tick);
            if (v.kind == SETTINGS) { zones.push_back(std::move(V)); o.zone_cfg.push_back(std::make_unique<ObjCfg>(Config(v.pattern.c_str()))); continue; }
            if (v.kind == NEGATIVE) parallel_for(n, [&](int i) { if (!V[i].empty()) o.S[i] = opening(diff(o.S[i], V[i]), 0.005); });
            else {
                auto& into = v.kind == BLOCKER ? block : v.kind == ENFORCER ? force : dense;
                if (v.kind == INFILL) infill_vol = &v;
                if (into.empty()) into.resize(n);
                for (int i = 0; i < n; ++i) into[i] = uni(into[i], V[i]);
            }
        }
        if (!paint.empty()) {
            if (block.empty()) block.resize(n);
            if (force.empty()) force.resize(n);
            parallel_for(n, [&](int i) {
                Paths64 b, f;
                for (auto& d : paint) {
                    if (d.kind == SEAM) continue;
                    double q = d.r * d.r - (zs[i] - d.z) * (zs[i] - d.z);
                    if (q > 1e-4) (d.kind == BLOCKER ? b : f).push_back(circle(Pt(su(d.x), su(d.y)), std::sqrt(q), 24));
                }
                if (!b.empty()) block[i] = uni(block[i], uni(b));
                if (!f.empty()) force[i] = uni(force[i], uni(f));
            });
        }
        if ((colors.any() || c.mix >= 0) && !c.vase) {
            double top = 0, low = 0; for (int k = 0; k < c.top_n && k < n; ++k) top += h[n - 1 - k]; for (int k = 0; k < c.bottom_n && k < n; ++k) low += h[k];
            Colorist col(colors, o.S, zs, h, c.slot, c.w_outer, c.paint_depth > 0 ? c.paint_depth : std::max(0.8, c.w_outer + (c.walls - 1) * c.w_inner), std::max(top, c.top_mm), std::max(low, c.bottom_mm));
            if (c.mix >= 0) col.blend(c.mix, c.mix_own, c.mix_other);
            parts.resize(n); parallel_for(n, [&](int i) { tick(); parts[i] = col.layer(i); });
            if (c.lock_width > 0) Interlock{std::max(c.lock_width, 1.8 * c.w_outer), c.lock_depth, c.w_outer + (c.walls - 1) * c.w_inner, c.w_outer, std::max(top, c.top_mm), std::max(low, c.bottom_mm)}
                .run(parts, o.S, zs, h, [&](int k, auto&& f) { parallel_for(k, [&](int i) { tick(); f(i); }); });
        }
        if (c.xy_comp != 0) parallel_for(n, [&](int i) { o.S[i] = uni(offs(o.S[i], c.xy_comp)); });
        if (c.hole_comp != 0) parallel_for(n, [&](int i) {
            Paths64 solid, holes;
            for (auto& p : o.S[i]) {
                Rect64 b = GetBounds(p);
                bool hole = !IsPositive(p) && (c.hole_max <= 0 || mm(std::max(b.right - b.left, b.bottom - b.top)) <= c.hole_max + 0.05);
                if (hole) { Path64 q = p; std::reverse(q.begin(), q.end()); holes.push_back(std::move(q)); } else solid.push_back(p);
            }
            if (!holes.empty()) o.S[i] = diff(solid, offs(holes, c.hole_comp / 2, JoinType::Round));
        });
        if (n) o.contact_mm2 = area_mm2(o.S[0]);
        if (c.elephant > 0 && n) {
            // Only where the footprint stays wide enough to be printed.
            Paths64 s = offs(o.S[0], -c.elephant);
            Paths64 thin = diff(o.S[0], offs(opening(o.S[0], c.w_first + c.elephant), 0.01));
            o.S[0] = uni(s, thin);
        }
        if (!parts.empty() && (c.xy_comp != 0 || c.elephant > 0 || c.hole_comp != 0)) parallel_for(n, [&](int i) { if (i == 0 || c.xy_comp != 0 || c.hole_comp != 0) refit(parts[i], o.S[i], std::max(c.xy_comp, -c.hole_comp / 2)); });
        if (c.bare_bridge > 0 && c.sup.enable) {
            if (block.empty()) block.resize(n);
            parallel_for(n - 1, [&](int k) { Paths64 b = bridged(k + 1, c.bare_bridge); if (!b.empty()) block[k + 1] = uni(block[k + 1], b); });
        }
        base = std::min(c.raft, n);
        if (c.arc_speed > 0) {
            arched.resize(n);
            parallel_for(n - 1, [&](int k) { tick(); arched[k + 1] = arched_over(k + 1); });
            if (c.sup.enable) { if (block.empty()) block.resize(n); for (int k = 0; k < n; ++k) if (!arched[k].empty()) block[k] = uni(block[k], arched[k]); }
        }
        SupportLayers sup;
        if (!base) {
            sup = make_supports(o.S, h, c.sup, tick, block, force);
            if (c.check) o.trouble = look_for_trouble(o.S, zb, h, sup, c.sup.z_gap, [&](int i) { return held(i); });
        } else {                                             // the object starts on the raft as on the bed
            auto up = [&](const auto& v) { using V = std::decay_t<decltype(v)>; return v.empty() ? V() : V(v.begin() + base, v.end()); };
            std::vector<Paths64> S = up(o.S); std::vector<double> H = up(h), Z = up(zb);
            sup = make_supports(S, H, c.sup, tick, up(block), up(force));
            if (c.check) o.trouble = look_for_trouble(S, Z, H, sup, c.sup.z_gap, [&](int i) { return held(i + base); });
            sup.base.insert(sup.base.begin(), base, Paths64()); sup.iface.insert(sup.iface.begin(), base, Paths64());
            Paths64 feet = o.S[base]; append(feet, sup.base[base]); append(feet, sup.iface[base]);
            under = offs(uni(feet), c.raft_wide, JoinType::Round); o.contact_mm2 = area_mm2(under);
        }
        if (c.curve.on() && !c.vase && c.top_n > 0 && parts.empty() && n > 2) {
            bool cut = false; for (auto& v : vols) cut |= v.kind == NEGATIVE;
            CurvePlanner p(m, o.S, zb, h, c.curve, sup, around, c.w_top, c.infill_angle, c.overlap, tick); p.run(cut || c.xy_comp != 0 || c.hole_comp != 0, c.xy_comp);
            o.stepped_mm2 = p.refused; for (auto& q : p.parts) o.curved_mm2 += q.area;
            if (!p.parts.empty()) { parallel_for(n, [&](int i) { if (!p.away[i].empty()) o.S[i] = opening(diff(o.S[i], p.away[i]), 0.05); }); o.curved = std::move(p.parts); o.under_curves = std::move(p.hidden); }
        }
        o.L.resize(n);
        parallel_for(n, [&](int i) { tick(); layer(i); supports(i, sup); });
        if (n) { o.foot = base ? under : uni(o.S[0], uni(sup.base[0], sup.iface[0])); }
    }

private:
    const ObjCfg& at(int i) const { return config_at(c, ranges, zb[i] + h[i] / 2); }
    double wd(double w, int i) const { return i == 0 ? c.w_first : w; }
    ExPath make(Path64 p, double w, double hh, Role r, double area = -1) const {
        ExPath e; e.p = std::move(p); e.w = w; e.h = hh; e.role = r;
        e.area = (area >= 0 ? area : line_area(w, hh)) * c.flow; return e;
    }
    void wide(std::vector<ExPath>& out, const std::vector<WideLine>& ls, double hh, bool from_spacing) const {
        for (auto& l : ls) {
            ExPath e = make(l.pts, 0, hh, GAP);
            double s = 0;
            for (double w : l.w) {
                w = std::max(w + (from_spacing ? hh * (1 - PI_ / 4) : 0), 0.6 * hh);
                e.ws.push_back(w); s += w;
            }
            e.w = s / l.w.size(); e.area = line_area(e.w, hh) * c.flow;
            out.push_back(std::move(e));
        }
    }
    Paths64 cover(int i, int dir, int count, double min_mm) const {
        // Common area of the next layers above (dir=1) or below (dir=-1).
        Paths64 r; double t = 0; int n = (int)o.S.size();
        for (int k = 1; k <= count || t + 1e-6 < min_mm; ++k) {
            int j = i + dir * k;
            if (count == 0) break;
            if (j < 0 || j >= n || o.S[j].empty()) return {};
            r = k == 1 ? o.S[j] : inter(r, o.S[j]);
            if (r.empty()) return {};
            t += h[j];
        }
        return r;
    }
    void fuzzy(Path64& p, unsigned seed) const {
        std::minstd_rand rng(seed); std::uniform_real_distribution<double> u(0, 1);
        Path64 q; double left = u(rng) * c.fuzzy_step * SC;
        for (size_t i = 0, n = p.size(); i < n; ++i) {
            Pt a = p[i], b = p[(i + 1) % n]; double l = dist(a, b);
            if (l < 1) continue;
            for (; left < l; left += (0.75 + 0.5 * u(rng)) * c.fuzzy_step * SC) {
                double r = (u(rng) * 2 - 1) * c.fuzzy_amp / 2 * SC, t = left / l;
                q.emplace_back((int64_t)(a.x + t * (b.x - a.x) + r * (b.y - a.y) / l), (int64_t)(a.y + t * (b.y - a.y) - r * (b.x - a.x) / l));
            }
            left -= l;
        }
        if (q.size() > 3) p = std::move(q);
    }
    // Variable width: where two walls of the same rank face each other, with nothing in between,
    // each one takes half of the thickness left. Their outer edge does not move.
    void share(std::vector<ExPath*> walls, const Paths64& cl, double w, double s) const {
        const double lo = 0.55 * s, hi = 1.5 * s;                 // facing distances that are absorbed
        Paths64 narrow = diff(cl, offs(opening(cl, hi / 2), 0.01));
        if (narrow.empty()) return;
        RegionIndex zone(offs(narrow, 0.05)), all(cl);
        for (ExPath* e : walls) {
            const Path64 p = e->p; size_t n = p.size();
            Path64 q; std::vector<double> ws; bool any = false;
            auto dir = [&](size_t i) { const Pt &a = p[i % n], &b = p[(i + 1) % n]; double l = std::max(1.0, dist(a, b));
                                       return V2{(b.x - a.x) / l, (b.y - a.y) / l}; };
            auto put = [&](const Pt& a, V2 d, bool usable) {
                double extra = 0;
                if (usable && zone.inside(Pt((int64_t)(a.x - d.y * 0.02 * SC), (int64_t)(a.y + d.x * 0.02 * SC)))) {
                    double t, ex, ey, reach = hi * SC;
                    Pt b((int64_t)(a.x - d.y * reach), (int64_t)(a.y + d.x * reach));
                    if (all.first_hit(a, b, t, ex, ey) && t * hi >= lo && (ex * d.x + ey * d.y) / std::hypot(ex, ey) < -0.8)
                        extra = (t * hi - s) / 2;
                }
                any |= extra != 0;
                q.emplace_back((int64_t)(a.x - d.y * extra / 2 * SC), (int64_t)(a.y + d.x * extra / 2 * SC));
                ws.push_back(w + extra);
            };
            for (size_t i = 0; i < n; ++i) {
                const Pt &a = p[i], &b = p[(i + 1) % n]; V2 d = dir(i), u = dir(i + n - 1);
                double turn = u.x * d.x + u.y * d.y, l = dist(a, b);
                V2 m{u.x + d.x, u.y + d.y}; double ml = std::hypot(m.x, m.y);
                if (ml > 1e-6) { m.x /= ml; m.y /= ml; }
                put(a, m, turn > 0.7);                            // sharp corners keep their width
                int k = l > 0.8 * SC ? (int)std::ceil(l / (0.5 * SC)) : 1;
                bool near_ = false;
                for (int j = 1; j < k && !near_; ++j) near_ = zone.inside(Pt((int64_t)(a.x + (b.x - a.x) * double(j) / k - d.y * 0.02 * SC), (int64_t)(a.y + (b.y - a.y) * double(j) / k + d.x * 0.02 * SC)));
                if (near_) for (int j = 1; j < k; ++j) put(Pt((int64_t)(a.x + (b.x - a.x) * double(j) / k), (int64_t)(a.y + (b.y - a.y) * double(j) / k)), d, true);
            }
            if (!any) continue;
            // Drops the samples that change neither the shape nor the width.
            Path64 kp; std::vector<double> kw; size_t m = q.size(), last = 0;
            for (size_t i = 0; i < m; ++i) {
                if (i) {
                    const Pt &a = q[last], &b = q[(i + 1) % m]; double l = std::max(1.0, dist(a, b));
                    double off = std::abs(double(b.x - a.x) * double(q[i].y - a.y) - double(b.y - a.y) * double(q[i].x - a.x)) / l;
                    double wl = ws[last] + (ws[(i + 1) % m] - ws[last]) * std::min(1.0, dist(a, q[i]) / l);
                    if (off < 0.002 * SC && std::abs(wl - ws[i]) < 0.008 && i + 1 < m) continue;
                }
                kp.push_back(q[i]); kw.push_back(ws[i]); last = i;
            }
            e->p = std::move(kp); e->ws = std::move(kw);
        }
    }
    // Splits the walls into short segments where they leave the layer below.
    void mark_overhang(ExPath& e, const RegionIndex& below, const RegionIndex& hang, const std::vector<RegionIndex>& steps) const {
        Path64 q; std::vector<char> ov; std::vector<double> ws; bool any = false; size_t n = e.p.size();
        for (size_t i = 0; i < n; ++i) {
            Pt a = e.p[i], b = e.p[(i + 1) % n]; double l = dist(a, b);
            Pt m((a.x + b.x) / 2, (a.y + b.y) / 2);
            bool near_ = hang.inside(a) || hang.inside(b) || hang.inside(m) || hang.crosses(a, b);
            int k = near_ ? std::max(1, (int)std::ceil(l / (0.8 * SC))) : 1;
            for (int s = 0; s < k; ++s) {
                Pt p0((int64_t)(a.x + (b.x - a.x) * double(s) / k), (int64_t)(a.y + (b.y - a.y) * double(s) / k));
                Pt pm((int64_t)(a.x + (b.x - a.x) * (s + 0.5) / k), (int64_t)(a.y + (b.y - a.y) * (s + 0.5) / k));
                char out = near_ && !below.inside(pm);
                if (near_ && !steps.empty()) { out = 0; for (size_t q = 0; q < steps.size() && !steps[q].inside(pm); ++q) out = char(q + 2); }
                any |= out != 0; q.push_back(p0); ov.push_back(out);
                if (!e.ws.empty()) ws.push_back(e.ws[i] + (e.ws[(i + 1) % n] - e.ws[i]) * double(s) / k);
            }
        }
        if (any) { e.p = std::move(q); e.over = std::move(ov); e.ws = std::move(ws); }
    }
    static double bridge_angle(const Paths64& zone, const RegionIndex& below, double fallback, double* share = nullptr) {
        double best = -1, ang = fallback;
        for (int k = 0; k < 36; ++k) {
            double a = k * 5.0, len = 0, good = 0;
            double ca = std::cos(a * PI_ / 180), sa = std::sin(a * PI_ / 180);
            for (auto& l : fill_lines(zone, a, 0.8, 0, true, false)) {
                double d = dist(l[0], l[1]); len += d;
                auto held = [&](const Pt& p, double s) {
                    return below.inside(Pt(p.x + (int64_t)(s * 0.3 * SC * ca), p.y + (int64_t)(s * 0.3 * SC * sa)));
                };
                if (held(l[0], -1) && held(l[1], 1)) good += d;
            }
            if (len <= 0) continue;
            // Highest share of lines held at both ends, then the shortest spans.
            double mean = len / std::max(1.0, double(fill_lines(zone, a, 0.8, 0, true, false).size()));
            double score = good / len - 1e-3 * mm(mean) / 10;
            if (score > best) { best = score; ang = a; if (share) *share = good / len; }
        }
        return ang;
    }

    // Fronts over this hanging area, empty when it is better bridged. `room`: where the lines may go.
    std::vector<Paths64> fronts(const Paths64& z, const Paths64& room, const RegionIndex& below) const {
        double share = 0; bridge_angle(z, below, 0, &share); if (share >= 0.5) return {};
        return grow_fronts(offs(inter(offs(z, 1.2), room), -c.arc_pitch / 2 + c.overlap * c.arc_pitch), front_seed(z, below, c.arc_pitch), c.arc_pitch, c.arc_most, tick);
    }
    // What the fronts of layer i cover, known before the supports are.
    std::vector<Paths64> arched;
    Paths64 arched_over(int i) const {
        Paths64 out; if (o.S[i].empty() || o.S[i - 1].empty() || i <= base) return out;
        const double walls = c.walls ? c.w_outer + (c.walls - 1) * c.w_inner : 0; RegionIndex below;
        for (auto& z : islands(diff(o.S[i], o.S[i - 1]))) {
            Paths64 in = opening(inter(z, offs(o.S[i], -walls)), 0.4 * c.w_solid); if (area_mm2(in) < 0.8) continue;
            if (below.empty()) below.build(o.S[i - 1]);
            bool all = true; for (auto& one : islands(in)) all &= area_mm2(one) < 0.8 || !fronts(one, offs(o.S[i], -walls), below).empty();
            if (all) append(out, z);
        }
        return out.empty() ? out : uni(out, inter(offs(out, 1.5 * c.w_support), o.S[i - 1]));
    }
    Paths64 held(int i) const { Paths64 b = bridged(i, 40); return arched.empty() || arched[i].empty() ? b : uni(b, arched[i]); }
    // Lines of layer i held at both ends and short enough, as areas.
    Paths64 bridged(int i, double longest) const {
        Paths64 lines, out, hole = opening(diff(o.S[i], o.S[i - 1]), 0.02);
        if (hole.empty() || o.S[i - 1].empty()) return out;
        RegionIndex below(o.S[i - 1]); const double pitch = 0.4;
        for (auto& z : islands(hole)) {
            if (area_mm2(z) < 0.5) continue;
            double a = bridge_angle(z, below, 0) * PI_ / 180, cx = 0.3 * SC * std::cos(a), cy = 0.3 * SC * std::sin(a);
            for (auto& l : fill_lines(z, a * 180 / PI_, pitch, 0, true, false)) {
                auto held = [&](const Pt& p) { return below.inside(Pt(p.x + (int64_t)cx, p.y + (int64_t)cy)) || below.inside(Pt(p.x - (int64_t)cx, p.y - (int64_t)cy)); };
                if (mm(dist(l[0], l[1])) <= longest && held(l[0]) && held(l[1])) lines.push_back(l);
            }
        }
        if (lines.empty()) return out;
        out = uni(InflatePaths(lines, 1.2 * pitch * SC, JoinType::Miter, EndType::Square));
        return uni(inter(out, hole), inter(offs(out, 1.5 * c.w_support), o.S[i - 1]));
    }

    void layer(int i) {
        ObjLayer& L = o.L[i]; const ObjCfg& c = at(i);
        const Paths64& S = o.S[i];
        L.outline.build(S);
        if (S.empty()) return;
        if (c.avoid) L.outline.around = SimplifyPaths(offs(S, -0.8 * wd(c.w_outer, i)), 0.02 * SC);
        std::vector<std::pair<int, Paths64>> areas;                 // (filament, area)
        if (parts.empty() || parts[i].empty()) areas.emplace_back(c.slot, S); else for (auto& [s, a] : parts[i]) areas.emplace_back(s, a);
        for (size_t z = 0; z < zones.size() && !c.vase; ++z) {       // each zone is cut out of the part, with walls of its own
            if (zones[z][i].empty()) continue;
            std::vector<std::pair<int, Paths64>> in, out;
            for (auto& [s, a] : areas) {
                Paths64 mine = opening(inter(a, zones[z][i]), 0.1), rest = opening(diff(a, mine), 0.02);
                if (!mine.empty()) in.emplace_back(s, std::move(mine)); if (!rest.empty()) out.emplace_back(s, std::move(rest));
            }
            areas = std::move(out); if (!in.empty()) walls_of(i, in, *o.zone_cfg[z], o.zone_cfg[z].get());
        }
        if (!areas.empty()) walls_of(i, areas, c, nullptr);
    }

    // Walls and surfaces of these areas of a layer, with one configuration.
    void walls_of(int i, const std::vector<std::pair<int, Paths64>>& areas, const ObjCfg& c, const ObjCfg* own) {
        ObjLayer& L = o.L[i]; const Paths64& S = o.S[i];
        double hh = h[i];
        double we = wd(c.w_outer, i), wi = wd(c.w_inner, i);
        double se = line_spacing(we, hh), si = line_spacing(wi, hh);
        RegionIndex below, hang; std::vector<RegionIndex> steps;
        bool check = i > base && c.detect_overhang;
        if (check) {
            Paths64 d = opening(diff(S, o.S[i - 1]), 0.02);
            if (d.empty()) check = false;
            else { below.build(o.S[i - 1]); hang.build(offs(d, 0.05 + (c.gradual ? we / 2 : 0)));
                   if (c.gradual) { steps.resize(4); for (int q = 0; q < 4; ++q) steps[q].build(offs(o.S[i - 1], we * (q - 1) / 4)); } }
        }
        int walls = c.walls;
        if (c.vase && i < c.bottom_n) walls = 1;
        std::vector<Paths64> isl; std::vector<int> slot;
        for (auto& [s, a] : areas) for (auto& one : islands(a)) { isl.push_back(std::move(one)); slot.push_back(s); }
        std::vector<Paths64> infill(isl.size());
        size_t before = L.isl.size(); L.isl.resize(before + isl.size());
        for (size_t k = 0; k < isl.size(); ++k) {
            Island& I = L.isl[before + k]; I.anchor = isl[k][0][0]; I.slot = slot[k]; I.own = own;
            Paths64 prev, room = isl[k];           // room: area not yet covered
            std::vector<WideLine> gaps;
            for (int d = 0; d < walls; ++d) {
                double w = d ? wi : we, s = d ? si : se;
                double in = d == 0 ? we / 2 : d == 1 ? (se + si) / 2 : si;
                double mg = 0.3 * s;               // two facing lines keep 60 % of a pitch
                Paths64 cl = offs(offs(d ? prev : isl[k], -(in + mg)), mg);
                Paths64 done = offs(cl, d ? s / 2 : w / 2);
                Paths64 rest = diff(room, offs(done, 0.01));
                if (d == 0 ? c.thin_walls : c.gap_fill)
                    for (auto& g : medial_lines(opening(rest, 0.03), std::max(d ? (c.adapt ? 0.5 * (d == 1 ? se : si) : 0.12) : 0.18, 0.6 * hh - (d ? hh * (1 - PI_ / 4) : 0)), 1.7 * w, 0.5)) {
                        if (d) gaps.push_back(std::move(g)); else wide(I.gaps, {g}, hh, false);
                    }
                if (cl.empty()) { room.clear(); prev.clear(); break; }
                std::vector<Loop> ring; std::vector<ExPath*> wall;
                for (auto& p : cl) ring.push_back({make(p, w, hh, d ? INNER : OUTER), d, !IsPositive(p)});
                for (auto& l : ring) wall.push_back(&l.path);
                bool rough = d == 0 && c.fuzzy && i > 0;
                if (c.adapt && !rough && !c.vase) share(wall, cl, w, s);
                for (auto& lp : ring) {
                    if (rough) fuzzy(lp.path.p, (unsigned)(i * 7919 + I.loops.size() + 1));
                    if (check) mark_overhang(lp.path, below, hang, steps);
                    I.loops.push_back(std::move(lp));
                }
                prev = cl; room = offs(cl, -s / 2);
            }
            if (!room.empty() && walls > 0) {
                Paths64 op = opening(room, 0.45 * si);
                if (c.gap_fill)
                    for (auto& g : medial_lines(opening(diff(room, offs(op, 0.01)), 0.03), std::max(c.adapt ? 0.5 * (walls == 1 ? se : si) : 0.12, 0.6 * hh - hh * (1 - PI_ / 4)), 1.7 * wi, 0.5)) gaps.push_back(std::move(g));
                room = op;
            }
            wide(I.gaps, gaps, hh, true);
            infill[k] = std::move(room);
        }
        surfaces(i, infill, c, before);
    }

    void surfaces(int i, std::vector<Paths64>& infill, const ObjCfg& c, size_t before) {
        ObjLayer& L = o.L[i];
        double hh = h[i];
        double ws = wd(c.w_solid, i), wt = wd(c.w_top, i), wp = wd(c.w_infill, i);
        double ss = line_spacing(ws, hh), st = line_spacing(wt, hh), sp = line_spacing(wp, hh);
        int n = (int)o.S.size();
        bool vase_body = c.vase && i >= c.bottom_n;
        if (vase_body) return;
        Paths64 above = cover(i, 1, c.top_n, c.top_mm), under = cover(i, -1, c.bottom_n, c.bottom_mm);
        if (!o.under_curves.empty()) {                               // the curved sheets count among the top layers, two flat ones at least hold them
            Paths64 z; double t = 0; for (int k = i; k < n && (k <= i + c.top_n || t < c.top_mm); t += h[k++]) z = uni(z, o.under_curves[k]);
            if (!z.empty()) above = uni(above, inter(z, cover(i, 1, std::max(c.top_n - c.curve.sheets, std::min(c.top_n, 2)), std::max(0.0, c.top_mm - c.curve.sheets * c.curve.t))));
        }
        bool all_top = c.top_n > 0, all_bottom = c.bottom_n > 0;
        Paths64 roof; if (c.dense_top > 0) { double t = 0; for (int k = 1; k <= c.top_n && i + k < n; ++k) t += h[i + k]; roof = cover(i, 1, 1, std::max(t, c.top_mm) + c.dense_top); }
        Paths64 core[2]; const bool nested = c.density < 0.999 && (c.pattern == "adaptive_cubic" || c.pattern == "support_cubic");
        if (nested) for (int q = 0; q < 2; ++q) {                       // what is farther from every surface than most of a small cube, then two
            const double d = (q ? 6 : 2) * sp / c.density; core[q] = cover(i, 1, 1, d);
            if (c.pattern == "adaptive_cubic") core[q] = offs(inter(core[q], cover(i, -1, 1, d)), -d);
        }
        RegionIndex below; if (i > 0) below.build(o.S[i - 1]);
        for (size_t k = 0; k < infill.size(); ++k) {
            const Paths64& R = infill[k]; Island& I = L.isl[before + k];
            if (R.empty()) continue;
            Paths64 solid;
            if (c.density >= 0.999) solid = R;
            else {
                if (all_top) append(solid, diff(R, above));
                if (all_bottom) append(solid, diff(R, under));
                solid = opening(uni(solid), 0.02);
                // One line of anchorage into the sparse infill.
                if (!solid.empty()) solid = inter(offs(solid, std::max(ss, 0.6)), R);
                Paths64 sparse = opening(diff(R, solid), sp * 0.6);
                sparse = drop_small(sparse, c.density > 0 ? 8.0 : 0.0);
                solid = solid.empty() && sparse.empty() ? Paths64{} : diff(R, sparse);
                if (c.density <= 0) solid = opening(solid, 0.05);
                if (c.density > 0) {
                    auto fill = [&](const Paths64& z, const std::string& pattern, double density) {
                        if (c.trees && density == c.density) { append(I.room, z); return; }
                        if (c.every > 1 && !c.trees && &c == &this->c && density == c.density && pattern == c.pattern) { append(I.room, z); return; }
                        Paths64 zone = offs(z, -sp / 2 + c.overlap * sp);
                        if (nested && pattern == c.pattern && density == c.density) {
                            for (auto& p : fill_nested(zone, diff(zone, core[0]), diff(zone, core[1]), sp / density, c.infill_angle, zb[i] + hh)) I.sparse.push_back(make(std::move(p), wp, hh, SPARSE));
                            return;
                        }
                        for (auto& p : fill_pattern(zone, pattern, density, sp, c.infill_angle, zb[i] + hh, i))
                            I.sparse.push_back(make(std::move(p), wp, hh, SPARSE));
                    };
                    if (infill_vol && !dense[i].empty()) {
                        Paths64 in = opening(inter(sparse, dense[i]), sp * 0.6);
                        fill(in, infill_vol->pattern, infill_vol->density);
                        fill(opening(diff(sparse, in), sp * 0.3), c.pattern, c.density);
                    } else if (c.dense_walls > 0 || c.dense_top > 0) {
                        Paths64 zone; if (c.dense_walls > 0) zone = diff(R, offs(R, -c.dense_walls));
                        if (c.dense_top > 0) zone = uni(zone, diff(R, roof));
                        Paths64 in = opening(inter(sparse, zone), sp * 0.6);
                        fill(in, c.pattern, c.dense_density);
                        fill(opening(diff(sparse, in), sp * 0.3), c.pattern, c.density);
                    } else fill(sparse, c.pattern, c.density);
                }
            }
            if (solid.empty()) continue;
            Paths64 bridges;
            if (i > base) {
                Paths64 u = opening(diff(R, o.S[i - 1]), ss * 0.8);
                for (auto& z : islands(u)) {
                    if (area_mm2(z) < 0.8) continue;
                    Paths64 zone = inter(offs(z, 1.2), R);
                    if (c.arc_speed > 0) if (auto lines = fronts(z, R, below); !lines.empty()) {
                        for (auto& front : lines) { I.fronts.emplace_back(); for (auto& p : front) { I.fronts.back().push_back(make(std::move(p), c.nozzle, c.nozzle, BRIDGE, PI_ / 4 * c.nozzle * c.nozzle * c.bridge_flow)); I.fronts.back().back().speed = c.arc_speed; } }
                        bridges = uni(bridges, zone); continue;
                    }
                    double ang = bridge_angle(z, below, c.infill_angle + 90 * (i % 2));
                    double area = PI_ / 4 * c.nozzle * c.nozzle * c.bridge_flow, used, pitch = c.nozzle;
                    zone = diff(zone, bridges);
                    for (auto& p : fill_lines(offs(zone, -pitch / 2 + c.overlap * pitch), ang, pitch, 0, true, true, &used))
                        I.bridge.push_back(make(std::move(p), c.nozzle, c.nozzle, BRIDGE, area * used / pitch));
                    bridges = uni(bridges, zone);
                }
                solid = diff(solid, bridges);
            }
            Paths64 top;
            if (c.top_n > 0) {
                top = i + 1 < n ? diff(solid, o.S[i + 1]) : solid;
                top = inter(offs(opening(top, st * 0.8), st * 0.5), solid);
                if (!o.under_curves.empty()) top = diff(top, o.under_curves[i]);
                solid = diff(solid, top);
            }
            double ang = c.infill_angle + 90 * (i % 2);
            auto lines = [&](const Paths64& z, double w, double s, Role r, std::vector<ExPath>& out, const std::string& pattern) {
                for (auto& one : islands(opening(z, 0.1 * s))) {
                    double used; bool ordered;
                    Paths64 f = offs(one, -s / 2 + c.overlap * s);
                    for (auto& p : fill_surface_of(f, pattern, pattern == "aligned" ? c.infill_angle : ang, s, &used, &ordered))
                        out.push_back(make(std::move(p), w - (s - used), hh, r, used * hh));
                }
            };
            lines(solid, ws, ss, SOLID, I.solid, i > base ? "zigzag" : c.bottom_pattern); I.in_order = i <= base && c.bottom_pattern.rfind("monotonic", 0) == 0;
            lines(top, wt, st, TOP, I.top, c.top_pattern); I.top_free = c.top_pattern == "concentric" || c.top_pattern == "hilbert" || c.top_pattern == "archimedean" || c.top_pattern == "octagram";
            if (c.ironing && !top.empty())
                for (auto& p : fill_lines(offs(top, -c.nozzle / 2), ang + 90, c.iron_spacing, 0, true, true))
                    I.iron.push_back(make(std::move(p), c.iron_spacing, hh, IRON, c.iron_spacing * hh * c.iron_flow));
        }
    }

    void supports(int i, const SupportLayers& sup) {
        auto& out = o.L[i].support;
        double hh = h[i], w = wd(c.w_support, i), s = line_spacing(w, hh);
        if (i < base) {                                      // raft: wide lines on the bed, open ones, then a closed layer that the object lies on
            const bool last = i == base - 1; double used = s; Paths64 in = offs(under, -w / 2);
            for (auto p : in) { p.push_back(p.front()); out.push_back(make(std::move(p), w, hh, last ? IFACE : SUPPORT)); }
            in = offs(in, -0.8 * s); const double angle = 90 * ((base - i) % 2);
            for (auto& p : last ? fill_lines(in, angle, s, 0, true, true, &used) : fill_lines(in, angle, s / (i ? 0.45 : 0.75), 0, false, true)) out.push_back(make(std::move(p), w, hh, last ? IFACE : SUPPORT));
            return;
        }
        const Paths64 &B = sup.base[i], &F = sup.iface[i];
        if (!B.empty()) {
            Paths64 in = offs(B, -w / 2);
            if (c.sup.tree) {
                Paths64 loops = in, in2 = offs(in, -s);
                if (i == 0) loops = fill_concentric(in, s);
                else {
                    for (auto& p : loops) p.push_back(p.front());
                    // Second wall in the thick branches.
                    for (auto p : in2) if (std::abs(Area(p)) / (SC * SC) > 1.5) { p.push_back(p.front()); loops.push_back(p); }
                }
                for (auto& p : loops) out.push_back(make(std::move(p), w, hh, SUPPORT));
            } else {
                double den = i == 0 ? std::max(c.sup_density, 0.4) : c.sup_density;
                for (auto& p : fill_lines(in, 0, s / den, 0, false, true)) out.push_back(make(std::move(p), w, hh, SUPPORT));
            }
        }
        if (!F.empty())
            for (auto& p : fill_lines(offs(F, -w / 2), i % 2 ? 90 : 0, s / c.iface_density, 0, false, true))
                out.push_back(make(std::move(p), w, hh, IFACE));
    }
};
}  // namespace csl
