// Reads any G-code back into drawable moves (reopened series, files of other slicers).
#pragma once
#include <cctype>
#include <cstdlib>
#include <cstring>
#include <string>
#include "plate.h"

namespace csl {
inline int role_of(const std::string& n) {
    auto has = [&](const char* s) { return n.find(s) != std::string::npos; };
    // Names written by CeleauSlicer / PrusaSlicer, OrcaSlicer / Bambu Studio, then Cura.
    if (has("Overhang")) return OVERHANG;
    if (has("External") || has("Outer wall") || has("WALL-OUTER")) return OUTER;
    if (has("erimeter") || has("Inner wall") || has("WALL-INNER")) return INNER;
    if (has("Ironing")) return IRON;
    if (has("ridge")) return BRIDGE;
    if (has("Top")) return TOP;
    if (has("interface") || has("INTERFACE")) return IFACE;
    if (has("upport") || has("SUPPORT")) return SUPPORT;
    if (has("rime tower") || has("ipe tower") || has("PRIME-TOWER")) return TOWER;
    if (has("Skirt") || has("Brim") || has("SKIRT")) return SKIRT;
    if (has("Gap")) return GAP;
    if (has("olid") || has("Bottom") || has("SKIN")) return SOLID;
    return SPARSE;
}

struct ViewResult { std::vector<float> view, layers; };

inline void parse_gcode(const char* t, size_t n, double fil_diam, ViewResult& R) {
    double x = 0, y = 0, z = 0, e = 0, f = 1500, w = 0.45, h = 0.2, lz = -1, fan = 0, ox = 0, oy = 0, oz = 0; int slot = 0;
    bool rel = false, rele = false, known = false; int role = SPARSE;
    bool tagged = false, marked = false; size_t layer_first = 0; double layer_t = 0;
    auto close = [&](double nz) {
        size_t c = R.view.size() / 13;
        if (lz >= 0 && c > layer_first) {
            float q[] = {(float)lz, (float)h, (float)layer_t, (float)layer_first, (float)c}; R.layers.insert(R.layers.end(), q, q + 5);
            layer_first = c; layer_t = 0;
        }
        lz = nz;
    };
    double area = PI_ * fil_diam * fil_diam / 4;
    for (size_t p = 0; p < n;) {
        const char* s = t + p; const char* end = (const char*)std::memchr(s, '\n', n - p);
        size_t len = end ? size_t(end - s) : n - p; p += len + 1;
        while (len && (s[len - 1] == '\r' || s[len - 1] == ' ')) --len;
        if (!len) continue;
        if (s[0] == ';') {
            std::string c(s, len);
            auto val = [&](const char* k, double& v) { if (c.rfind(k, 0) == 0) { v = std::atof(c.c_str() + std::strlen(k)); return true; } return false; };
            if (c.rfind(";TYPE:", 0) == 0) role = role_of(c.substr(6));
            else if (c.rfind("; FEATURE: ", 0) == 0) role = role_of(c.substr(11));
            else if (c == ";LAYER_CHANGE" || c.rfind(";LAYER:", 0) == 0 || c == "; CHANGE_LAYER") tagged = marked = true;
            else if (!val(";WIDTH:", w)) if (!val("; LINE_WIDTH: ", w)) if (!val(";HEIGHT:", h)) val("; LAYER_HEIGHT: ", h);
            continue;
        }
        char l = (char)std::toupper((unsigned char)s[0]);
        if (l == 'T' && len > 1 && std::isdigit((unsigned char)s[1])) { int k = std::atoi(std::string(s + 1, std::min<size_t>(len - 1, 6)).c_str()); if (k < 64) slot = k; continue; }
        if (l != 'G' && l != 'M') continue;
        size_t i = 1; int code = 0; while (i < len && std::isdigit((unsigned char)s[i])) code = code * 10 + (s[i++] - '0');
        if (i < len && s[i] != ' ' && s[i] != ';') continue;     // G92.1, macros...
        double v[26]; bool g[26] = {};
        while (i < len && s[i] != ';') {
            char k = (char)std::toupper((unsigned char)s[i]);
            if (k < 'A' || k > 'Z') { ++i; continue; }
            size_t j = i + 1; bool neg = false, digits = false; double r = 0, fr = 1;
            if (j < len && (s[j] == '-' || s[j] == '+')) neg = s[j++] == '-';
            while (j < len && std::isdigit((unsigned char)s[j])) { r = r * 10 + (s[j++] - '0'); digits = true; }
            if (j < len && s[j] == '.') for (++j; j < len && std::isdigit((unsigned char)s[j]); ++j) { r += (s[j] - '0') * (fr /= 10); digits = true; }
            if (digits) { v[k - 'A'] = neg ? -r : r; } else v[k - 'A'] = 0;
            g[k - 'A'] = true; i = std::max(j, i + 1);
        }
        auto X = 'X' - 'A', Y = 'Y' - 'A', Z = 'Z' - 'A', E = 'E' - 'A', F = 'F' - 'A', S = 'S' - 'A';
        if (l == 'M') {
            if (code == 82) rele = false; else if (code == 83) rele = true;
            else if (code == 106 && g[S]) fan = v[S] / 2.55; else if (code == 107) fan = 0;
            continue;
        }
        if (code == 90) { rel = false; continue; }
        if (code == 91) { rel = true; continue; }
        if (code == 28) { if (g[X] || !(g[Y] || g[Z])) x = 0; if (g[Y] || !(g[X] || g[Z])) y = 0; if (g[Z] || !(g[X] || g[Y])) z = 0; ox = oy = oz = 0; continue; }
        if (code == 92) { if (g[E]) e = v[E]; if (g[X]) ox = x - v[X]; if (g[Y]) oy = y - v[Y]; if (g[Z]) oz = z - v[Z]; continue; }
        if (code > 3) continue;
        double nx = g[X] ? (rel ? x + v[X] : v[X] + ox) : x, ny = g[Y] ? (rel ? y + v[Y] : v[Y] + oy) : y, nz = g[Z] ? (rel ? z + v[Z] : v[Z] + oz) : z;
        double de = g[E] ? (rele || rel ? v[E] : v[E] - e) : 0; if (g[E]) e = rele || rel ? e + v[E] : v[E];
        if (g[F] && v[F] > 0) f = v[F];
        double d = std::sqrt((nx - x) * (nx - x) + (ny - y) * (ny - y) + (nz - z) * (nz - z));
        bool print = de > 0 && std::hypot(nx - x, ny - y) > 1e-5;
        if (print && std::abs(nz - lz) > 1e-4) {
            if (!marked && lz >= 0 && nz > lz) h = std::clamp(nz - lz, 0.02, 2.0);
            // Inside a layer that the file marks, Z may move: curved surfaces, walls half a layer higher, spirals.
            if (tagged || (!marked && std::abs(nz - lz) > 0.021)) { close(nz); tagged = false; }
        }
        if ((code == 2 || code == 3) && !g['Z' - 'A']) {                          // an arc, drawn as short lines
            double i_ = g['I' - 'A'] ? v['I' - 'A'] : 0, j_ = g['J' - 'A'] ? v['J' - 'A'] : 0;
            if (g['R' - 'A'] && d > 1e-6) {                                       // by its radius: the short way, or the long one when it is negative
                double rr = std::max(std::abs(v['R' - 'A']), d / 2), up = std::sqrt(std::max(0.0, rr * rr - d * d / 4)) * ((code == 2) != (v['R' - 'A'] < 0) ? -1 : 1);
                i_ = (nx - x) / 2 - up * (ny - y) / d; j_ = (ny - y) / 2 + up * (nx - x) / d;
            }
            double rad = std::hypot(i_, j_), a0 = std::atan2(-j_, -i_), a1 = std::atan2(ny - y - j_, nx - x - i_), sweep = a1 - a0;
            if (code == 3 && sweep <= 1e-9) sweep += 2 * PI_; if (code == 2 && sweep >= -1e-9) sweep -= 2 * PI_;
            int parts = std::clamp((int)std::ceil(std::max(std::abs(sweep) / 0.12, std::abs(sweep) * rad / 2)), 1, 720);
            if (rad > 1e-6 && parts > 1) {
                double sx = x + i_, sy = y + j_, share = de / parts, part_t = rad * std::abs(sweep) / parts / (f / 60);
                for (int q = 1; q <= parts; ++q) {
                    double a = a0 + sweep * q / parts, qx = q == parts ? nx : sx + rad * std::cos(a), qy = q == parts ? ny : sy + rad * std::sin(a);
                    double r = de > 0 ? role : TRAVEL, ww = de > 0 ? w : 0; layer_t += part_t;
                    if (known || de > 0) { float o[] = {(float)x, (float)y, (float)z, (float)qx, (float)qy, (float)nz, (float)ww, de > 0 ? (float)h : 0, (float)(f / 60), (float)r, de > 0 ? (float)fan : 0, (float)part_t, (float)slot};
                        R.view.insert(R.view.end(), o, o + 13); known = true; }
                    x = qx; y = qy;
                }
                (void)share; z = nz; continue;
            }
        }
        double r = print ? role : de < 0 ? TRAVEL + 1 : de > 0 ? TRAVEL + 2 : TRAVEL, ww = 0, tt = (d > 0 ? d : std::abs(de)) / (f / 60);
        if (print) { ww = w; if (w <= 0) ww = de * area / d / h + h * (1 - PI_ / 4); }
        layer_t += tt;
        if (known || print) {
            float q[] = {(float)x, (float)y, (float)z, (float)nx, (float)ny, (float)nz, (float)ww, print ? (float)h : 0, (float)(f / 60), (float)r, print ? (float)fan : 0, (float)tt, (float)slot};
            R.view.insert(R.view.end(), q, q + 13); known = true;
        }
        x = nx; y = ny; z = nz;
    }
    close(-1);
}
}  // namespace csl
