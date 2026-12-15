// V0/V1 share STAGE=1. V2 borrows fields, V3 parses tenths, V4 changes the table.
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <limits>
#include <sstream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <type_traits>
#include <unordered_map>
#include <utility>
#include <vector>

using std::string;
using std::string_view;
static_assert(STAGE >= 1 && STAGE <= 4);
using Value = std::conditional_t<(STAGE < 3), double, int>;
using Sum = std::conditional_t<(STAGE < 3), double, int64_t>;

struct Stats {
    Value low = std::numeric_limits<Value>::max();
    Value high = std::numeric_limits<Value>::lowest();
    Sum sum = 0;
    int64_t n = 0;
#if STAGE < 3
    double correction = 0; // Kahan summation keeps decimal half-way cases stable.
#endif
    void add(Value x) {
        low = std::min(low, x);
        high = std::max(high, x);
#if STAGE < 3
        double y = x - correction;
        double next = sum + y;
        correction = (next - sum) - y;
        sum = next;
#else
        sum += x;
#endif
        ++n;
    }
};

using Row = std::pair<string, Stats>;
using Rows = std::vector<Row>;
struct Hash {
    using is_transparent = void;
    size_t operator()(string_view s) const noexcept { return std::hash<string_view>{}(s); }
};

class StandardTable {
    std::unordered_map<string, Stats, Hash, std::equal_to<>> data;
public:
    Stats& lookup(string_view key) {
        auto it = data.find(key);
        if (it != data.end()) return it->second;
        return data.try_emplace(string(key)).first->second;
    }
    Rows collect() const { return {data.begin(), data.end()}; }
};

class FlatTable {
    // Keys own their bytes. An empty key is reserved for a free slot.
    struct Slot {
        string key;
        Stats stats;
        size_t hash = 0;
    };
    std::vector<Slot> slots{64};
    size_t used = 0;

    size_t locate(string_view key, size_t h) const {
        const size_t mask = slots.size() - 1;
        size_t i = h & mask;
        while (!slots[i].key.empty() &&
               (slots[i].hash != h || slots[i].key != key))
            i = (i + 1) & mask;
        return i;
    }
    void grow() {
        std::vector<Slot> old(slots.size() * 2);
        old.swap(slots);
        for (auto& s : old)
            if (!s.key.empty()) {
                const auto i = locate(s.key, s.hash);
                slots[i] = std::move(s);
            }
    }
public:
    Stats& lookup(string_view key) {
        const size_t h = Hash{}(key);
        size_t i = locate(key, h);
        if (slots[i].key.empty()) {
            // Grow before crossing 70% occupancy, keeping a terminating free slot.
            if ((used + 1) * 10 > slots.size() * 7) {
                grow();
                i = locate(key, h);
            }
            slots[i].key.assign(key);
            slots[i].hash = h;
            ++used;
        }
        return slots[i].stats;
    }
    Rows collect() const {
        Rows out;
        out.reserve(used);
        for (const auto& s : slots)
            if (!s.key.empty()) out.emplace_back(s.key, s.stats);
        return out;
    }
};

bool digit(char c) { return c >= '0' && c <= '9'; }

// Restrict every stage to the same grammar: -?[0-9]{1,2}[.][0-9].
using Field = std::conditional_t<STAGE == 1, string, string_view>;
Value parse_value(const Field& text) {
    string_view s = text;
    const bool neg = !s.empty() && s.front() == '-';
    if (neg) s.remove_prefix(1);
    if ((s.size() != 3 && s.size() != 4) || s[s.size()-2] != '.' ||
        !digit(s[0]) || !digit(s.back()) || (s.size() == 4 && !digit(s[1])))
        throw std::runtime_error("invalid temperature");
#if STAGE == 1
    return std::stod(text);
#elif STAGE == 2
    // The view ends exactly at the terminator of the line's std::string.
    return std::strtod(text.data(), nullptr);
#else
    int whole = s.front() - '0';
    if (s.size() == 4) whole = 10 * whole + (s[1] - '0');
    int v = whole * 10 + (s.back() - '0');
    return neg ? -v : v;
#endif
}

int64_t ticks(Sum v) {
#if STAGE < 3
    // Restore the integer sum of tenths before rounding the mean.
    return std::llround(v * 10);
#else
    return v;
#endif
}
string decimal(int64_t v) {
    auto mag = std::abs(v);
    return (v < 0 ? "-" : "") + std::to_string(mag / 10) + "." + char('0' + mag % 10);
}

void output(Rows rows) {
    std::sort(rows.begin(), rows.end(), [](const auto& a, const auto& b) {
        return a.first < b.first;
    });
    std::cout << "station,min,mean,max,count,sum_tenths\n";
    for (const auto& [name, s] : rows) {
        int64_t sum = ticks(s.sum);
        int64_t mean = (std::abs(sum) + s.n / 2) / s.n;
        if (sum < 0) mean = -mean;
        std::cout << name << ',' << decimal(ticks(s.low)) << ',' << decimal(mean)
                  << ',' << decimal(ticks(s.high)) << ',' << s.n << ',' << sum << '\n';
    }
    std::cout.flush();
    if (!std::cout) throw std::runtime_error("output failed");
}

int main(int argc, char** argv) {
    if (argc != 2) { std::cerr << "usage: " << argv[0] << " FILE.csv\n"; return 2; }
    std::ios::sync_with_stdio(false);
    std::ifstream input(argv[1], std::ios::binary);
    if (!input) { std::cerr << "cannot open " << argv[1] << '\n'; return 2; }
    std::conditional_t<STAGE == 4, FlatTable, StandardTable> table;
    string line;
    int64_t row = 0;
#ifdef PROFILE
    using Clock = std::chrono::steady_clock;
    Clock::duration read{}, parse{}, update{};
    auto start = Clock::now();
#endif
    try {
        while (std::getline(input, line)) {
#ifdef PROFILE
            auto a = Clock::now();
            read += a - start;
#endif
            if (++row > 1000000000LL) throw std::runtime_error("row limit exceeded");
            if (!line.empty() && line.back() == '\r') line.pop_back();
#if STAGE == 1
            std::stringstream stream(line);
            string key, temp;
            std::getline(stream, key, ',');
            std::getline(stream, temp);
#else
            string_view view(line);
            auto sep = view.find(',');
            if (sep == view.npos) throw std::runtime_error("missing comma");
            auto key = view.substr(0, sep);
            auto temp = view.substr(sep + 1);
#endif
            if (key.empty() || key.find_first_of("\r\"\0", 0, 3) != string_view::npos)
                throw std::runtime_error("invalid station");
            const Value value = parse_value(temp);
#ifdef PROFILE
            auto b = Clock::now();
            parse += b - a;
#endif
            table.lookup(key).add(value);
#ifdef PROFILE
            start = Clock::now();
            update += start - b;
#endif
        }
        if (!input.eof() || input.bad()) throw std::runtime_error("read failed");
        output(table.collect());
#ifdef PROFILE
        auto ns = [](auto d) { return std::chrono::duration_cast<std::chrono::nanoseconds>(d).count(); };
        std::cerr << ns(read) << ',' << ns(parse) << ',' << ns(update) << '\n';
#endif
    } catch (const std::exception& e) {
        std::cerr << argv[1] << ": row " << row << ": " << e.what() << '\n';
        return 1;
    }
}
