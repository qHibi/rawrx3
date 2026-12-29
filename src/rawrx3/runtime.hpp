// rawrx3 runtime: reference counting GC, checked math, containers. :3
#include <chrono>
#include <thread>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <algorithm>
#include <cerrno>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <functional>
#include <iostream>
#include <string>
#include <tuple>
#include <type_traits>
#include <unordered_map>
#include <utility>
#include <vector>
#ifdef _WIN32
#define WIN32_LEAN_AND_MEAN
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <io.h>
#include <windows.h>
#else
#include <unistd.h>
#endif

namespace rawr {

inline std::vector<std::string>& program_args() { static std::vector<std::string> a; return a; }

// ---------------------------------------------------------------- colors
// Panics are colored on terminals. A program's own stdout is never colored,
// unless it asks for it through nya.pwinting. NO_COLOR=1 turns everything off.
inline bool colors(int fd) {
    const char* no = std::getenv("NO_COLOR");
    if (no && *no) return false;
    const char* force = std::getenv("FORCE_COLOR");
    const bool forced = force && *force && std::string(force) != "0";
#ifdef _WIN32
    const bool tty = _isatty(fd) != 0;
    if (tty || forced) {  // let the Windows console read ANSI codes
        HANDLE h = GetStdHandle(fd == 2 ? STD_ERROR_HANDLE : STD_OUTPUT_HANDLE);
        DWORD mode = 0;
        if (GetConsoleMode(h, &mode)) SetConsoleMode(h, mode | 0x0004);
    }
#else
    const bool tty = isatty(fd) != 0;
#endif
    return forced || tty;
}
// the rawrx3 line that is running, for panics
inline const char*& here() { static const char* at = ""; return at; }
struct Where;
inline Where*& innermost() { static Where* w = nullptr; return w; }
struct Where {  // one running function; gives the line back to the caller at the end
    const char* at = here();  // the line that called it
    const char* name;
    Where* up = innermost();
    explicit Where(const char* n) : name(n) { innermost() = this; }
    ~Where() { here() = at; innermost() = up; }
};

[[noreturn]] inline void panic(const std::string& msg) {
    std::cout.flush();
    const bool on = colors(2);
    const std::string at = *here() ? std::string(" at ") + here() : "";
    std::fprintf(stderr, "%spanic >w<%s : %s%s\n", on ? "\033[1;91m" : "", at.c_str(), msg.c_str(),
                 on ? "\033[0m" : "");
    int shown = 0, more = 0;  // how we got here, newest first
    for (const Where* w = innermost(); w; w = w->up) {
        if (shown == 12) { ++more; continue; }
        ++shown;
        std::fprintf(stderr, "%s  in %s%s%s%s\n", on ? "\033[2;35m" : "", w->name, *w->at ? ", called fwom " : "",
                     w->at, on ? "\033[0m" : "");
    }
    if (more) std::fprintf(stderr, "  ...and %d mowe\n", more);
    std::exit(101);
}

inline std::string from_c(const char* s) { return s ? s : ""; }  // strings from C++ headers

// ---------------------------------------------------------------- GC
// shared by an object and its weak pointers; outlives the object if needed
struct WeakCtl {
    bool alive;
    std::size_t n;
    static void release(WeakCtl* c) { if (c && --c->n == 0) delete c; }
};

struct Obj {
    std::size_t rc = 0;
    WeakCtl* ctl = nullptr;
    WeakCtl* weak_ctl() { if (!ctl) ctl = new WeakCtl{true, 1}; return ctl; }
    static long long& live() { static long long n = 0; return n; }
    Obj() { ++live(); }
    Obj(const Obj&) = delete;
    virtual bool same(const Obj&) const { return false; }  // enyums compare by vawue
    virtual ~Obj() { --live(); if (ctl) { ctl->alive = false; WeakCtl::release(ctl); } }
};

template <class T>
struct Rc {
    T* p = nullptr;
    Rc() = default;
    explicit Rc(T* ptr) : p(ptr) { inc(); }
    Rc(const Rc& o) : p(o.p) { inc(); }
    Rc(Rc&& o) noexcept : p(o.p) { o.p = nullptr; }
    Rc& operator=(Rc o) noexcept { std::swap(p, o.p); return *this; }
    ~Rc() { if (p && --static_cast<Obj*>(p)->rc == 0) delete static_cast<Obj*>(p); }
    T* operator->() const { if (!p) panic("used befowe initiawized"); return p; }
    bool operator==(const Rc& o) const {
        return p == o.p || (p && o.p && static_cast<const Obj*>(p)->same(*static_cast<const Obj*>(o.p)));
    }
private:
    void inc() { if (p) ++static_cast<Obj*>(p)->rc; }
};

// ---------------------------------------------------------------- null + results
template <class T>
struct Opt {
    bool has = false;
    T v{};
    static Opt some(T x) { Opt o; o.has = true; o.v = std::move(x); return o; }
    bool operator==(const Opt& o) const { return has == o.has && (!has || v == o.v); }
    T get() const { if (!has) panic("unwrapped a NYone value"); return v; }
};

template <class T, class E>
struct Res {
    bool is_ok = false;
    T v{};
    E e{};
    static Res ok(T x) { Res r; r.is_ok = true; r.v = std::move(x); return r; }
    static Res err(E x) { Res r; r.e = std::move(x); return r; }
};

template <class T>
struct Weak {  // does not keep its target alive
    T* p = nullptr;
    WeakCtl* c = nullptr;
    Weak() = default;
    explicit Weak(const Rc<T>& r) : p(r.p) {
        if (p) { c = static_cast<Obj*>(p)->weak_ctl(); ++c->n; }
    }
    Weak(const Weak& o) : p(o.p), c(o.c) { if (c) ++c->n; }
    Weak& operator=(Weak o) noexcept { std::swap(p, o.p); std::swap(c, o.c); return *this; }
    ~Weak() { WeakCtl::release(c); }
    bool alive() const { return c && c->alive; }
    Opt<Rc<T>> upgrade() const { return alive() ? Opt<Rc<T>>::some(Rc<T>(p)) : Opt<Rc<T>>(); }
    bool operator==(const Weak& o) const { return c == o.c; }
};

// a variable captured (and changed) by closures lives in a Cell
template <class T> struct Cell : Obj {
    T v;
    explicit Cell(T x) : v(std::move(x)) {}
};
template <class T> Rc<Cell<T>> cell(T v) { return Rc<Cell<T>>(new Cell<T>(std::move(v))); }

template <class F> void check_fn(const F& f) { if (!f) panic("used befowe initiawized"); }

// ---------------------------------------------------------------- integers
template <class T> constexpr bool is_neg(T x) {
    if constexpr (T(-1) < T(0)) return x < T(0);
    else return false;
}
template <class T> T add(T a, T b) { T r; if (__builtin_add_overflow(a, b, &r)) panic("integew ovewflow"); return r; }
template <class T> T sub(T a, T b) { T r; if (__builtin_sub_overflow(a, b, &r)) panic("integew ovewflow"); return r; }
template <class T> T mul(T a, T b) { T r; if (__builtin_mul_overflow(a, b, &r)) panic("integew ovewflow"); return r; }
template <class T> void check_div(T a, T b) {
    if (b == T(0)) panic("divided by zewo");
    if constexpr (T(-1) < T(0)) {
        T unused;
        if (b == T(-1) && __builtin_sub_overflow(T(0), a, &unused)) panic("integew ovewflow");
    }
}
template <class T> T div(T a, T b) { check_div(a, b); return static_cast<T>(a / b); }
template <class T> T mod(T a, T b) { check_div(a, b); return static_cast<T>(a % b); }

// bits shifted past the edge are dwopped on purpose; a silly count is a bug
template <class T> T shl(T a, long long n) {
    if (n < 0 || n >= static_cast<long long>(sizeof(T) * 8)) panic("shift count out of wange");
    return static_cast<T>(static_cast<std::make_unsigned_t<T>>(a) << n);
}
template <class T> T shr(T a, long long n) {
    if (n < 0 || n >= static_cast<long long>(sizeof(T) * 8)) panic("shift count out of wange");
    return static_cast<T>(a >> n);
}

// pwease "ALLOW_OVERFLOW": the same, but numbers wrap around
template <class T> T wrap_add(T a, T b) { T r; (void)__builtin_add_overflow(a, b, &r); return r; }
template <class T> T wrap_sub(T a, T b) { T r; (void)__builtin_sub_overflow(a, b, &r); return r; }
template <class T> T wrap_mul(T a, T b) { T r; (void)__builtin_mul_overflow(a, b, &r); return r; }
template <class T> T wrap_div(T a, T b) {
    if (b == T(0)) panic("divided by zewo");
    if constexpr (T(-1) < T(0)) { if (b == T(-1)) return wrap_sub(T(0), a); }
    return static_cast<T>(a / b);
}
template <class T> T wrap_mod(T a, T b) {
    if (b == T(0)) panic("divided by zewo");
    if constexpr (T(-1) < T(0)) { if (b == T(-1)) return T(0); }
    return static_cast<T>(a % b);
}

template <class D, class S> D cast(S s) {
    if constexpr (std::is_floating_point_v<D>) {
        return static_cast<D>(s);
    } else if constexpr (std::is_floating_point_v<S>) {
        const bool sign = D(-1) < D(0);
        const long double top = std::ldexp(1.0L, int(sizeof(D) * 8) - (sign ? 1 : 0));
        const long double t = std::trunc(static_cast<long double>(s));
        if (!(t >= (sign ? -top : 0.0L) && t < top)) panic("nyumbew does not fit in the tawget type");
        return static_cast<D>(t);
    } else {
        D d = static_cast<D>(s);
        if (static_cast<S>(d) != s || is_neg(d) != is_neg(s)) panic("nyumbew does not fit in the tawget type");
        return d;
    }
}

// ---------------------------------------------------------------- to string
struct Unit {};
inline int& show_depth() { static int d = 0; return d; }

inline std::string str(const std::string& s) { return s; }
template <class... T> std::string str(const std::tuple<T...>& t);
inline std::string str(bool b) { return b ? "Twue" : "Fawse"; }
inline std::string str(float f) { char b[64]; std::snprintf(b, sizeof b, "%g", double(f)); return b; }
inline std::string str(double f) { char b[64]; std::snprintf(b, sizeof b, "%.15g", f); return b; }
inline std::string str_u128(unsigned __int128 x, bool negative) {
    std::string out;
    do { out.insert(out.begin(), char('0' + int(x % 10))); x /= 10; } while (x);
    return negative ? "-" + out : out;
}
template <class T, std::enable_if_t<std::is_same_v<T, __int128> || std::is_same_v<T, unsigned __int128> ||
                                    (std::is_integral_v<T> && !std::is_same_v<T, bool>), int> = 0>
std::string str(T x) {
    bool n = is_neg(x);
    unsigned __int128 u = static_cast<unsigned __int128>(x);
    return str_u128(n ? static_cast<unsigned __int128>(0) - u : u, n);
}
template <class S> std::string str(const std::function<S>&) { return "<fn>"; }
template <class T> std::string str(const Weak<T>& w) { return w.alive() ? "Weak(awive)" : "Weak(gone)"; }
template <class T> std::string str(const Rc<T>& r) {
    if (!r.p) return "NYone";
    if (show_depth() > 8) return "...";
    ++show_depth();
    std::string s = r.p->show();
    --show_depth();
    return s;
}
template <class T> std::string str(const Opt<T>& o) { return o.has ? "Some(" + str(o.v) + ")" : "NYone"; }
template <class T, class E> std::string str(const Res<T, E>& r) {
    return r.is_ok ? "Ok(" + str(r.v) + ")" : "Err(" + str(r.e) + ")";
}

template <class... T> std::string str(const std::tuple<T...>& t) {
    std::string out;
    std::apply([&](const auto&... item) { ((out += (out.empty() ? "" : ", ") + str(item)), ...); }, t);
    return "(" + out + ")";
}

// ---------------------------------------------------------------- strings
inline long long len(const std::string& s) {  // counts UTF-8 code points
    long long n = 0;
    for (unsigned char c : s) if ((c & 0xC0) != 0x80) ++n;
    return n;
}
// A port of uwufy.py (the ruleset in docs/uwufy.md); tests compare the two.
namespace uw {
inline bool upper(char c) { return c >= 'A' && c <= 'Z'; }
inline bool lower(char c) { return c >= 'a' && c <= 'z'; }
inline bool alpha(char c) { return upper(c) || lower(c); }
inline bool digit(char c) { return c >= '0' && c <= '9'; }
inline bool start(char c) { return alpha(c) || c == '_'; }
inline char low(char c) { return upper(c) ? char(c - 'A' + 'a') : c; }
inline std::string low(std::string s) { for (char& c : s) c = low(c); return s; }
inline bool in(char c, const char* set) { for (; *set; ++set) if (low(c) == *set) return true; return false; }
inline bool vowel(char c) { return in(c, "aeiouy"); }
inline char w_of(char c) { return upper(c) ? 'W' : 'w'; }

inline int min_gap(std::size_t n) { return n <= 5 ? 4 : n <= 8 ? 3 : 2; }
inline bool digraph(const std::string& k, std::size_t i) {
    if (i < 2) return false;
    const std::string two = k.substr(i - 2, 2);
    return two == "th" || two == "sh" || two == "ph";
}
inline bool liquid_onset(const std::string& k, std::size_t i) {
    if (i == 0 || i + 1 >= k.size()) return false;
    if ((k[i] != 'r' && k[i] != 'l') || !vowel(k[i + 1]) || k[i - 1] == 'w') return false;
    return vowel(k[i - 1]) || in(k[i - 1], "bcdfgkpstvz") || digraph(k, i);
}
inline bool in_l_v_r_vv(const std::string& k, std::size_t i) {
    for (std::size_t back : {std::size_t(0), std::size_t(2)}) {
        if (i < back) continue;
        const std::size_t a = i - back;
        if (a + 4 < k.size() && k[a] == 'l' && vowel(k[a + 1]) && k[a + 2] == 'r' && vowel(k[a + 3]) && vowel(k[a + 4]))
            return true;
    }
    return false;
}
inline bool eligible(const std::string& k, std::size_t i) {
    const std::size_t n = k.size();
    const char ch = k[i];
    if (i == 0 || (ch != 'r' && ch != 'l') || (i == n - 1 && ch == 'r')) return false;
    const char prev = k[i - 1], nxt = i + 1 < n ? k[i + 1] : '\0';
    auto blocks = [](char c) { return c == 'w' || c == 'l' || c == 'r'; };
    if (blocks(prev) || (nxt && blocks(nxt))) return false;
    if (ch == 'l' && nxt && !vowel(nxt) && k.find('r') != std::string::npos) return false;
    if (in_l_v_r_vv(k, i)) return false;
    if (vowel(prev)) return true;
    const bool ambiguous = k == "grow" || k == "brew" || k == "crow" || k == "draw" || k == "flea" || k == "free" ||
                           k == "glow" || k == "pray" || k == "prod" || k == "slow" || k == "tray";
    if (ch == 'r' && nxt && vowel(nxt) && (n >= 5 || (n == 4 && !ambiguous)))
        return in(prev, "bcdfgkpstvz") || digraph(k, i);
    return false;
}

inline std::string word(const std::string& s, int level) {
    const std::size_t n = s.size();
    bool any_alpha = false, any_lower = false;
    for (char c : s) { any_alpha |= alpha(c); any_lower |= lower(c); }
    if (!any_alpha) return s;
    const std::string key = low(s);

    static const char* const table[][2] = {
        {"you", "chu"}, {"your", "chur"}, {"the", "da"}, {"this", "dis"}, {"that", "dat"},
        {"what", "wut"}, {"love", "wuv"}, {"please", "pwease"}, {"small", "smol"}, {"little", "wittwe"}};
    for (const auto& row : table) {
        if (level < 2 || key != row[0]) continue;
        std::string out = row[1];
        if (!any_lower) { for (char& c : out) c = char(c - 'a' + 'A'); return out; }
        bool title = upper(s[0]);
        for (std::size_t i = 1; i < n; ++i) title &= !upper(s[i]);
        if (title) out[0] = char(out[0] - 'a' + 'A');
        return out;
    }
    if (!any_lower && n <= 4) return s;

    std::string out = s;
    bool changed = false;
    if (n > 2) {
        // doubled liquids between vowels
        for (std::size_t i = 1; i + 2 < n;) {
            const char a = low(s[i]);
            if (in(s[i - 1], "aeiou") && (a == 'l' || a == 'r') && low(s[i + 1]) == a && vowel(s[i + 2])) {
                out[i] = w_of(s[i]);
                out[i + 1] = w_of(s[i + 1]);
                changed = true;
                i += 2;
            } else {
                ++i;
            }
        }
        // right to left, within a length-scaled budget
        if (!changed) {
            const int budget = n < 7 ? 1 : 2;
            int edits = 0;
            std::size_t last = 0;
            for (std::size_t i = n; i-- > 1 && edits < budget;) {
                if (!eligible(key, i)) continue;
                const bool override_gap = edits && last - i == 2 && liquid_onset(key, i) && liquid_onset(key, last);
                if (!override_gap && edits && int(last - i) < min_gap(n)) continue;
                out[i] = w_of(s[i]);
                last = i;
                ++edits;
                changed = true;
            }
        }
    }
    // ny
    if (level >= 3 || (level == 2 && !changed)) {
        for (std::size_t i = 0; i + 1 < out.size(); ++i) {
            if (low(out[i]) == 'n' && !(i > 0 && in(out[i - 1], "nkg")) && in(out[i + 1], "aou")) {
                out.insert(i + 1, 1, upper(out[i]) ? 'Y' : 'y');
                break;
            }
        }
    }
    return out;
}

// split camelCase; falls back to the whole segment when the pieces do not add up
inline std::string segment(const std::string& s, int level) {
    std::vector<std::string> parts;
    const std::size_t n = s.size();
    std::size_t i = 0, used = 0;
    while (i < n) {
        std::size_t end = i, run = i;
        while (run < n && upper(s[run])) ++run;
        if (run > i && run == n) end = run;
        else if (run - i >= 2 && lower(s[run])) end = run - 1;
        if (end == i) {
            std::size_t j = upper(s[i]) ? i + 1 : i;
            std::size_t k = j;
            while (k < n && lower(s[k])) ++k;
            if (k > j) end = k;
        }
        if (end == i) while (end < n && digit(s[end])) ++end;
        if (end == i) { ++i; continue; }
        parts.push_back(s.substr(i, end - i));
        used += end - i;
        i = end;
    }
    if (used != n) return word(s, level);
    std::string out;
    for (const auto& part : parts) out += word(part, level);
    return out;
}

inline std::string identifier(const std::string& s, int level) {
    std::string out;
    std::size_t from = 0;
    while (true) {
        std::size_t at = s.find('_', from);
        out += segment(s.substr(from, at == std::string::npos ? at : at - from), level);
        if (at == std::string::npos) return out;
        out += '_';
        from = at + 1;
    }
}
}  // namespace uw

inline std::string uwu(const std::string& s, int level = 2) {
    std::string out;
    int seen = 0;
    bool pending = false;
    for (std::size_t i = 0; i < s.size();) {
        if (!uw::start(s[i])) { out += s[i++]; continue; }
        std::size_t end = i + 1;
        while (end < s.size() && (uw::start(s[end]) || uw::digit(s[end]))) ++end;
        std::string token = uw::identifier(s.substr(i, end - i), level);
        if (level >= 3) {
            pending = ++seen % 15 == 0 || pending;
            bool letters = token.size() >= 3;
            for (char c : token) letters = letters && uw::alpha(c);
            const bool already = i >= 2 && s[i - 1] == '-' && uw::low(s[i - 2]) == uw::low(token[0]);
            if (pending && letters && !already) {
                token = std::string{token[0], '-'} + token;
                pending = false;
            }
        }
        out += token;
        i = end;
    }
    if (level >= 3 && !out.empty() && out.back() == '!') out += " >w<";
    return out;
}
inline std::string read_line() { std::string s; std::getline(std::cin, s); return s; }

// ---------------------------------------------------------------- Any
struct AnyBox : Obj { virtual std::string show() const = 0; };
template <class T> struct Boxed : AnyBox {
    T v;
    explicit Boxed(T x) : v(std::move(x)) {}
    std::string show() const override { return str(v); }
};
using Any = Rc<AnyBox>;
template <class T> Any to_any(T v) { return Any(new Boxed<T>(std::move(v))); }
template <class T> bool any_is(const Any& a) { return dynamic_cast<Boxed<T>*>(a.p) != nullptr; }
template <class T> T any_get(const Any& a) {
    if (!any_is<T>(a)) panic("Any howds a diffewent type");
    return static_cast<Boxed<T>*>(a.p)->v;
}

// ---------------------------------------------------------------- fixed size containers
template <class T, long long N = -1> struct List : Obj {  // List<T> (N = -1) and [T; N]
    std::vector<T> items;
    List() = default;
    explicit List(std::vector<T> v) : items(std::move(v)) {}
    template <class I> std::size_t at(I i) const {
        if (is_neg(i) || static_cast<unsigned __int128>(i) >= items.size())
            panic("index " + str(i) + " is out of bounds (len " + str(items.size()) + ")");
        return static_cast<std::size_t>(i);
    }
    bool has(const T& x) const { for (const auto& y : items) if (y == x) return true; return false; }
    Opt<T> pop() {
        if (items.empty()) return Opt<T>();
        T last = items.back();
        items.pop_back();
        return Opt<T>::some(last);
    }
    std::string show() const {
        std::string s = "[";
        for (std::size_t i = 0; i < items.size(); ++i) s += (i ? ", " : "") + str(T(items[i]));
        return s + "]";
    }
};
template <class T, long long N = -1> Rc<List<T, N>> repeat(const T& v, long long n) {
    if (n < 0) panic("negative length");
    return Rc<List<T, N>>(new List<T, N>(std::vector<T>(static_cast<std::size_t>(n), v)));
}

inline Rc<List<std::string>> chars(const std::string& s) {  // one string per UTF-8 character
    std::vector<std::string> out;
    for (unsigned char c : s) {
        if ((c & 0xC0) != 0x80 || out.empty()) out.emplace_back();
        out.back() += static_cast<char>(c);
    }
    return Rc<List<std::string>>(new List<std::string>(std::move(out)));
}

template <class T> Res<Rc<List<T>>, std::string> sorted(const Rc<List<T>>& list) {  // bubble sort
    std::vector<T> v = list->items;
    if constexpr (std::is_floating_point_v<T>) {
        for (T x : v)
            if (x != x) return Res<Rc<List<T>>, std::string>::err("can't sowt nyot-a-nyumbew");
    }
    bool swapped = true;
    for (std::size_t end = v.size(); swapped && end > 1; --end) {
        swapped = false;
        for (std::size_t i = 1; i < end; ++i)
            if (v[i] < v[i - 1]) { std::swap(v[i], v[i - 1]); swapped = true; }
    }
    return Res<Rc<List<T>>, std::string>::ok(Rc<List<T>>(new List<T>(std::move(v))));
}

template <class T>
Res<Rc<List<T>>, std::string> extended(const Rc<List<T>>& a, const Rc<List<T>>& b) {  // a new list
    if (a->items.size() + b->items.size() > 2147483647u)
        return Res<Rc<List<T>>, std::string>::err("that list would be too big");
    std::vector<T> v = a->items;
    v.insert(v.end(), b->items.begin(), b->items.end());
    return Res<Rc<List<T>>, std::string>::ok(Rc<List<T>>(new List<T>(std::move(v))));
}

template <class K> struct Hash {
    std::size_t operator()(const K& k) const {
        if constexpr (std::is_same_v<K, std::string>) return std::hash<std::string>()(k);
        else return std::hash<unsigned long long>()(static_cast<unsigned long long>(k));
    }
};

template <class K, class V> struct Map : Obj {  // fixed key set, insertion ordered
    std::vector<K> keys;
    std::vector<V> vals;
    std::unordered_map<K, std::size_t, Hash<K>> index;
    void init(const K& k, const V& v) {
        auto it = index.find(k);
        if (it != index.end()) { vals[it->second] = v; return; }
        index.emplace(k, keys.size());
        keys.push_back(k);
        vals.push_back(v);
    }
    bool has(const K& k) const { return index.count(k) != 0; }
    std::size_t at(const K& k) const {
        auto it = index.find(k);
        if (it == index.end()) panic("key " + str(k) + " is not in the HashMap");
        return it->second;
    }
    Opt<V> get(const K& k) const {
        auto it = index.find(k);
        return it == index.end() ? Opt<V>() : Opt<V>::some(vals[it->second]);
    }
    std::string show() const {
        std::string s = "{";
        for (std::size_t i = 0; i < keys.size(); ++i) s += (i ? ", " : "") + str(keys[i]) + ": " + str(V(vals[i]));
        return s + "}";
    }
};

// ---------------------------------------------------------------- natives of the standard library
namespace ny {
#define RAWR_MATH(f) inline double f(double x) { return std::f(x); }
RAWR_MATH(sqrt) RAWR_MATH(cbrt) RAWR_MATH(sin) RAWR_MATH(cos) RAWR_MATH(tan) RAWR_MATH(asin)
RAWR_MATH(acos) RAWR_MATH(atan) RAWR_MATH(exp) RAWR_MATH(log) RAWR_MATH(log2) RAWR_MATH(log10)
RAWR_MATH(floor) RAWR_MATH(ceil) RAWR_MATH(round) RAWR_MATH(trunc)
#undef RAWR_MATH
inline double pow(double a, double b) { return std::pow(a, b); }
inline double atan2(double a, double b) { return std::atan2(a, b); }
inline double fmod(double a, double b) { return std::fmod(a, b); }

inline void write(const std::string& s) { std::cout << s; }
inline void flush() { std::cout.flush(); }
inline void ewrite(const std::string& s) { std::cout.flush(); std::cerr << s; }
inline bool stdin_done() { return std::cin.peek() == std::char_traits<char>::eof(); }
inline std::string read_all() {
    return std::string(std::istreambuf_iterator<char>(std::cin), std::istreambuf_iterator<char>());
}
inline std::string paint(const std::string& s, const std::string& code) {  // asked for, so terminals get it
    static const bool on = colors(1);
    return on ? "\033[" + code + "m" + s + "\033[0m" : s;
}

inline std::filesystem::path file_path(const std::string& s) { return std::filesystem::u8path(s); }
inline Opt<std::string> read_file(const std::string& path) {
    std::error_code e;
    if (!std::filesystem::is_regular_file(file_path(path), e)) return Opt<std::string>();
    std::ifstream in(file_path(path), std::ios::binary);
    if (!in) return Opt<std::string>();
    return Opt<std::string>::some(std::string(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>()));
}
inline bool write_file(const std::string& path, const std::string& text, bool append) {
    std::ofstream out(file_path(path), std::ios::binary | (append ? std::ios::app : std::ios::trunc));
    out << text;
    out.close();
    return out.good();
}
inline bool exists(const std::string& p) { std::error_code e; return std::filesystem::exists(file_path(p), e); }
inline bool is_dir(const std::string& p) { std::error_code e; return std::filesystem::is_directory(file_path(p), e); }
inline bool remove(const std::string& p) { std::error_code e; return std::filesystem::remove(file_path(p), e); }
inline bool mkdir(const std::string& p) {
    std::error_code e;
    std::filesystem::create_directories(file_path(p), e);
    return !e && is_dir(p);
}
inline Rc<List<std::string>> list_dir(const std::string& p) {
    std::vector<std::string> names;
    std::error_code e;
    for (std::filesystem::directory_iterator it(file_path(p), e), end; !e && it != end; it.increment(e))
        names.push_back(it->path().filename().u8string());
    std::sort(names.begin(), names.end());
    return Rc<List<std::string>>(new List<std::string>(std::move(names)));
}

inline Rc<List<std::string>> args() { return Rc<List<std::string>>(new List<std::string>(program_args())); }
// a clock that never jumps, and a nap
inline int64_t millis() {
    return std::chrono::duration_cast<std::chrono::milliseconds>(
        std::chrono::steady_clock::now().time_since_epoch()).count();
}
inline void sleep(int64_t ms) {
    if (ms > 0) std::this_thread::sleep_for(std::chrono::milliseconds(ms));
}
inline void exit(int32_t code) { std::cout.flush(); std::exit(code); }

inline Rc<List<std::string>> split(const std::string& s, const std::string& sep) {
    std::vector<std::string> parts;
    std::size_t from = 0;
    for (std::size_t at; !sep.empty() && (at = s.find(sep, from)) != std::string::npos; from = at + sep.size())
        parts.push_back(s.substr(from, at - from));
    parts.push_back(s.substr(from));
    return Rc<List<std::string>>(new List<std::string>(std::move(parts)));
}
inline int32_t find(const std::string& s, const std::string& part) {  // in characters, like len
    const std::size_t at = s.find(part);
    return at == std::string::npos ? -1 : static_cast<int32_t>(len(s.substr(0, at)));
}
inline std::string slice(const std::string& s, int32_t from, int32_t to) {
    std::string out;
    int32_t n = -1;
    for (unsigned char c : s) {
        if ((c & 0xC0) != 0x80) ++n;
        if (n >= from && n < to) out += static_cast<char>(c);
    }
    return out;
}
inline Opt<int64_t> parse_int(const std::string& s) {
    if (s.empty() || std::isspace(static_cast<unsigned char>(s[0]))) return Opt<int64_t>();
    char* end = nullptr;
    errno = 0;
    const long long v = std::strtoll(s.c_str(), &end, 10);
    return errno || end != s.c_str() + s.size() ? Opt<int64_t>() : Opt<int64_t>::some(v);
}
inline Opt<double> parse_float(const std::string& s) {
    if (s.empty() || std::isspace(static_cast<unsigned char>(s[0]))) return Opt<double>();
    char* end = nullptr;
    const double v = std::strtod(s.c_str(), &end);
    return end != s.c_str() + s.size() ? Opt<double>() : Opt<double>::some(v);
}
inline int32_t count(const std::string& s, const std::string& part) {
    int32_t n = 0;
    if (part.empty()) return 0;
    for (std::size_t at = 0; (at = s.find(part, at)) != std::string::npos; at += part.size()) ++n;
    return n;
}
inline std::string replace(const std::string& s, const std::string& from, const std::string& to) {
    if (from.empty()) return s;
    std::string out;
    std::size_t done = 0;
    for (std::size_t at; (at = s.find(from, done)) != std::string::npos; done = at + from.size()) {
        out.append(s, done, at - done);
        out += to;
    }
    return out + s.substr(done);
}
inline bool ends_with(const std::string& s, const std::string& end) {
    return s.size() >= end.size() && s.compare(s.size() - end.size(), end.size(), end) == 0;
}
inline std::string trim(const std::string& s) {
    const std::size_t a = s.find_first_not_of(" \t\r\n");
    return a == std::string::npos ? "" : s.substr(a, s.find_last_not_of(" \t\r\n") - a + 1);
}
inline std::string upper(std::string s) { for (char& c : s) if (c >= 'a' && c <= 'z') c = char(c - 32); return s; }
inline std::string lower(std::string s) { for (char& c : s) if (c >= 'A' && c <= 'Z') c = char(c + 32); return s; }
inline std::string join(const std::vector<std::string>& parts, const std::string& sep) {
    std::string out;
    for (std::size_t i = 0; i < parts.size(); ++i) { if (i) out += sep; out += parts[i]; }
    return out;
}
inline std::string chaw_at(const std::string& s, long long index) {  // one UTF-8 character
    long long n = -1;
    std::size_t i = 0;
    for (; i < s.size(); ++i)
        if (((static_cast<unsigned char>(s[i]) & 0xC0) != 0x80 || i == 0) && ++n == index) break;
    if (index < 0 || i >= s.size())
        panic("index " + str(index) + " is out of bounds (len " + str(len(s)) + ")");
    std::size_t end = i + 1;
    while (end < s.size() && (static_cast<unsigned char>(s[end]) & 0xC0) == 0x80) ++end;
    return s.substr(i, end - i);
}
inline int32_t chaw_code(const std::string& s) {
    if (s.empty()) panic("an empty stwing has nyo chawacter code");
    const unsigned char first = static_cast<unsigned char>(s[0]);
    const int extra = first >= 0xF0 ? 3 : first >= 0xE0 ? 2 : first >= 0xC0 ? 1 : 0;
    int32_t code = extra ? first & (0x3F >> extra) : first;
    for (int i = 1; i <= extra && i < static_cast<int>(s.size()); ++i)
        code = (code << 6) | (static_cast<unsigned char>(s[i]) & 0x3F);
    return code;
}
inline std::string chaw(long long code) {  // the chawacter with this Unicode numbew
    if (code < 0 || code > 0x10FFFF || (code >= 0xD800 && code <= 0xDFFF))
        panic(str(code) + " is nyot a chawacter code");
    std::string out;
    auto add = [&](long long byte) { out += static_cast<char>(byte); };
    if (code < 0x80) add(code);
    else if (code < 0x800) { add(0xC0 | (code >> 6)); add(0x80 | (code & 0x3F)); }
    else if (code < 0x10000) { add(0xE0 | (code >> 12)); add(0x80 | ((code >> 6) & 0x3F)); add(0x80 | (code & 0x3F)); }
    else { add(0xF0 | (code >> 18)); add(0x80 | ((code >> 12) & 0x3F)); add(0x80 | ((code >> 6) & 0x3F)); add(0x80 | (code & 0x3F)); }
    return out;
}
}  // namespace ny

}  // namespace rawr
