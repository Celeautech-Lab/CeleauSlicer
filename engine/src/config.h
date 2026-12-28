// Settings received from the application as "key=value" lines. The defaults live in one
// place only (src/slicer/schema.py): a missing key is an error, never a silent default.
#pragma once
#include <stdexcept>
#include <string>
#include <unordered_map>

namespace csl {
class Config {
    std::unordered_map<std::string, std::string> kv_;
public:
    explicit Config(const char* text) {
        std::string s(text ? text : "");
        size_t p = 0;
        while (p < s.size()) {
            size_t e = s.find('\n', p); if (e == std::string::npos) e = s.size();
            size_t q = s.find('=', p);
            if (q != std::string::npos && q < e) kv_[s.substr(p, q - p)] = s.substr(q + 1, e - q - 1);
            p = e + 1;
        }
    }
    const std::string& s(const char* k) const {
        auto it = kv_.find(k);
        if (it == kv_.end()) throw std::runtime_error(std::string("missing setting: ") + k);
        return it->second;
    }
    double d(const char* k) const {
        const std::string& v = s(k);
        // Locale independent parsing ("0.2" whatever the system decimal separator).
        size_t i = 0; bool neg = false; double r = 0, f = 1;
        if (i < v.size() && (v[i] == '-' || v[i] == '+')) neg = v[i++] == '-';
        size_t digits = 0;
        for (; i < v.size() && isdigit((unsigned char)v[i]); ++i, ++digits) r = r * 10 + (v[i] - '0');
        if (i < v.size() && v[i] == '.') for (++i; i < v.size() && isdigit((unsigned char)v[i]); ++i, ++digits) r += (v[i] - '0') * (f /= 10);
        if (!digits || i != v.size()) throw std::runtime_error(std::string("invalid number for ") + k + ": " + v);
        return neg ? -r : r;
    }
    int i(const char* k) const { return (int)std::llround(d(k)); }
    bool b(const char* k) const { return s(k) == "1"; }
    // Settings of the features of src/extras: absent, hence without effect, once the feature is removed.
    bool has(const char* k) const { return kv_.count(k) > 0; }
    double d(const char* k, double without) const { return has(k) ? d(k) : without; }
    bool b(const char* k, bool without) const { return has(k) ? b(k) : without; }
    std::string s(const char* k, const char* without) const { return has(k) ? s(k) : without; }
};
}  // namespace csl
