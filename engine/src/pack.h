// Compression used by the binary G-code of Prusa (extras/binary_gcode): LZSS bit stream of heatshrink, and the packing of
// two characters in one byte of MeatPack. Written from the description of the formats.
#pragma once
#include <cstdint>
#include <string>
#include <vector>

namespace csl {
struct BitWriter {
    std::string out; uint32_t acc = 0; int n = 0;
    void put(uint32_t v, int bits) { while (bits-- > 0) { acc = acc << 1 | (v >> bits & 1); if (++n == 8) { out += (char)acc; acc = 0; n = 0; } } }
    void end() { if (n) { out += (char)(acc << (8 - n)); n = 0; acc = 0; } }
};
// Literals: 1 + 8 bits. Copies: 0 + distance - 1 on `window` bits + length - 1 on `ahead` bits.
inline std::string shrink(const std::string& s, int window, int ahead) {
    BitWriter w; const size_t n = s.size(), far_ = (size_t)1 << window, most = (size_t)1 << ahead;
    std::vector<int64_t> head(1 << 15, -1), prev(n, -1);
    auto key = [&](size_t i) { return ((uint32_t)(uint8_t)s[i] * 506832829u ^ (uint32_t)(uint8_t)s[i + 1] * 2654435761u ^ (uint32_t)(uint8_t)s[i + 2] * 40503u) >> 17; };
    auto learn = [&](size_t i) { if (i + 2 < n) { auto& h = head[key(i)]; prev[i] = h; h = (int64_t)i; } };
    for (size_t i = 0; i < n;) {
        size_t best = 0, from = 0;
        if (i + 2 < n) { int tries = 64;
            for (int64_t j = head[key(i)]; j >= 0 && i - (size_t)j <= far_ && tries-- > 0; j = prev[(size_t)j]) {
                size_t l = 0; while (l < most && i + l < n && s[(size_t)j + l] == s[i + l]) ++l;
                if (l > best) { best = l; from = (size_t)j; if (l == most) break; } } }
        if (best >= 3) { w.put(0, 1); w.put((uint32_t)(i - from - 1), window); w.put((uint32_t)best - 1, ahead); for (size_t k = 0; k < best; ++k) learn(i + k); i += best; }
        else { w.put(1, 1); w.put((uint8_t)s[i], 8); learn(i); ++i; }
    }
    w.end(); return w.out;
}
inline std::string expand(const std::string& s, int window, int ahead, size_t size) {
    std::string out; size_t bit = 0; const size_t all = s.size() * 8;
    auto get = [&](int bits, uint32_t& v) { if (bit + bits > all) return false; v = 0; while (bits-- > 0) { v = v << 1 | ((uint8_t)s[bit >> 3] >> (7 - (bit & 7)) & 1); ++bit; } return true; };
    uint32_t tag, a, b;
    while (out.size() < size && get(1, tag)) {
        if (tag) { if (!get(8, a)) break; out += (char)a; continue; }
        if (!get(window, a) || !get(ahead, b)) break;
        for (size_t k = 0, d = (size_t)a + 1; k <= b; ++k) out += out.size() >= d ? out[out.size() - d] : '\0';
    }
    return out;
}
// Lines of G-code two characters per byte, comments left as they are; the spaces of the G lines are left out.
inline std::string meat(const std::string& text) {
    static const char* T = "0123456789.E\nGX"; std::string out("\xff\xff\xfb\xff\xff\xf7", 6); bool packing = true;
    auto code = [&](char c) { for (int k = 0; k < 15; ++k) if (T[k] == c) return k; return 15; };
    auto mode = [&](bool on) { if (on != packing) { out += on ? "\xff\xff\xfb" : "\xff\xff\xfa"; packing = on; } };
    for (size_t p = 0; p < text.size();) {
        size_t e = text.find('\n', p); if (e == std::string::npos) e = text.size();
        std::string l = text.substr(p, e - p); p = e + 1;
        size_t a = l.find_first_not_of(" \t\r"); if (a == std::string::npos) continue; l.erase(0, a);
        if (l[0] == ';') { mode(false); while (!l.empty() && l.back() == '\r') l.pop_back(); out += l; out += '\n'; continue; }
        size_t c = l.find(';'); if (c != std::string::npos) l.erase(c);
        while (!l.empty() && (l.back() == ' ' || l.back() == '\t' || l.back() == '\r')) l.pop_back();
        if (l.empty()) continue;
        if (l[0] == 'G') { std::string q; for (char ch : l) if (ch != ' ') q += ch; l = std::move(q); }
        l += '\n'; if (l.size() % 2) l += '\n';
        mode(true);
        for (size_t i = 0; i < l.size(); i += 2) { int u = code(l[i]), v = code(l[i + 1]); out += (char)(v << 4 | u); if (u == 15) out += l[i]; if (v == 15) out += l[i + 1]; }
    }
    return out;
}
inline std::string unmeat(const std::string& s) {
    static const char* T = "0123456789. \nGX"; std::string out, line; bool on = false, tight = false; size_t i = 0; const size_t n = s.size();
    auto put = [&](char c) {
        if (c != '\n') { line += c; return; }
        if (line.empty()) return;
        if (line[0] == 'G' && line.find(' ') == std::string::npos) for (size_t k = 0; k < line.size(); ++k) { if (k && std::isalpha((unsigned char)line[k])) out += ' '; out += line[k]; }
        else out += line;
        out += '\n'; line.clear(); };
    while (i < n) {
        if (i + 2 < n && (uint8_t)s[i] == 0xff && (uint8_t)s[i + 1] == 0xff) {
            switch ((uint8_t)s[i + 2]) { case 251: on = true; break; case 250: on = false; break; case 249: on = tight = false; break; case 247: tight = true; break; case 246: tight = false; break; default: break; }
            i += 3; continue; }
        uint8_t b = (uint8_t)s[i++]; if (!on) { put((char)b); continue; }
        for (int half : {b & 15, b >> 4}) { if (half == 15) { if (i < n) put(s[i++]); } else put(half == 11 && tight ? 'E' : T[half]); }
    }
    if (!line.empty()) put('\n');
    return out;
}
}  // namespace csl
