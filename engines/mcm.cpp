// mcm.cpp - Hcub-style multiple-constant synthesis (after Voronenko & Pueschel, "Multiplierless multiple constant
// multiplication", ACM TALG 2007), generalized to the Elf calculator ops + - * / (exact) under a value limit.
// Our own code. Builds a given constant set K from the start values with as few operations as it can:
//   loop: (1) add every remaining constant that is one op from the ready set R ("optimal part");
//         (2) otherwise add the successor s in A(R) = {r1 op r2} with the largest joint benefit
//             B(s) = sum_t 10^-d'(t) * (d(t) - d'(t)) over all remaining constants t, with exact distances 1 and 2
//             (d = 2 iff some s in A(R) makes t one op away) and a size-based estimate beyond;
//         (3) no successor helps: step toward the cheapest far constant (closest value / quotient).
// Input (stdin), one case per line group:  id limit nstart s.. nK k..
// Output: "M id n" then n lines "op a b v" (values, not registers) in build order; best of --tries randomized runs.
#include <bits/stdc++.h>
using namespace std;
typedef unsigned long long u64; typedef __int128 i128;
static mt19937_64 rng(1); static u64 LIM;
static inline bool ap(char op, u64 a, u64 b, u64& r) {
    switch (op) { case '+': r = a + b; return r <= LIM && r > a;
        case '-': if (a <= b) return false; r = a - b; return true;
        case '*': { if (a < 2 || b < 2) return false; i128 p = (i128)a * b; if (p > LIM) return false; r = (u64)p; return true; }
        default: if (b < 2 || a % b) return false; r = a / b; return true; } }
// y such that x op y = t or y op x = t
static inline int inv(u64 t, u64 x, u64* ys) {
    int n = 0; if (t > x) ys[n++] = t - x; if (x > t) ys[n++] = x - t; if (t + x <= LIM) ys[n++] = t + x;
    if (x > 1 && t % x == 0 && t / x > 1) ys[n++] = t / x; if (t > 1 && x % t == 0 && x / t > 1) ys[n++] = x / t;
    if (x > 1 && (i128)t * x <= LIM) ys[n++] = t * x; return n; }
struct Step { char op; u64 a, b, v; };
static const char OPS[4] = {'+', '-', '*', '/'};

struct Run {
    vector<u64> R; unordered_set<u64> Rs; vector<u64> T; vector<Step> steps;
    unordered_map<u64, Step> S;   // successors
    int sampleR = 40; double wFar = 0.0;
    void add(const Step& s) { if (Rs.count(s.v)) return; R.push_back(s.v); Rs.insert(s.v); steps.push_back(s);
        T.erase(remove(T.begin(), T.end(), s.v), T.end()); }
    void succ() { S.clear(); S.reserve(R.size() * R.size() * 3);
        for (size_t i = 0; i < R.size(); i++) for (size_t j = 0; j < R.size(); j++) for (char op : OPS) {
            if (j < i && (op == '+' || op == '*')) continue; u64 r;
            if (ap(op, R[i], R[j], r) && !Rs.count(r)) S.emplace(r, Step{op, R[i], R[j], r}); } }
    bool optimal() { bool any = false; for (;;) { bool f = false;
            for (u64 t : vector<u64>(T)) { auto it = S.find(t); if (it != S.end()) { add(it->second); f = any = true; } }
            if (!f) return any; succ(); } }
    void step() {
        // D1 map: value y -> targets t with y op r = t (r in R): adding y makes t distance 1
        unordered_map<u64, vector<int>> D1; D1.reserve(T.size() * R.size() * 6); u64 ys[6];
        for (size_t ti = 0; ti < T.size(); ti++) for (u64 r : R) { int n = inv(T[ti], r, ys); for (int q = 0; q < n; q++) D1[ys[q]].push_back(ti); }
        // current distance: 2 if some successor is in D1(t), else 3+ (far)
        vector<int> d(T.size(), 4);
        for (auto& kv : S) { auto it = D1.find(kv.first); if (it != D1.end()) for (int ti : it->second) d[ti] = 2; }
        vector<u64> Rsub = R; shuffle(Rsub.begin(), Rsub.end(), rng); if ((int)Rsub.size() > sampleR) Rsub.resize(sampleR);
        double bestB = 0; const Step* best = nullptr; vector<int> nd(T.size());
        for (auto& kv : S) { u64 s = kv.first; double B = 0;
            auto it = D1.find(s); if (it != D1.end()) for (int ti : it->second) if (d[ti] > 1) { nd[ti] = 1; }
            // distance 2 after adding s: (s op r) in D1(t), r in Rsub or r = s
            for (int pass = 0; pass <= (int)Rsub.size(); pass++) { u64 r = pass < (int)Rsub.size() ? Rsub[pass] : s;
                for (char op : OPS) for (int o = 0; o < 2; o++) { u64 y; if (!(o ? ap(op, r, s, y) : ap(op, s, r, y))) continue;
                    if (Rs.count(y) || S.count(y)) continue; auto jt = D1.find(y); if (jt == D1.end()) continue;
                    for (int ti : jt->second) if (d[ti] > 2 && nd[ti] == 0) nd[ti] = 2; } }
            if (it != D1.end()) for (int ti : it->second) if (nd[ti] == 1) { B += 0.1 * (d[ti] - 1); nd[ti] = 0; }
            for (size_t ti = 0; ti < T.size(); ti++) if (nd[ti] == 2) { B += 0.01 * (d[ti] - 2); nd[ti] = 0; }
            if (B > bestB + 1e-12 || (B > 0 && fabs(B - bestB) < 1e-12 && (rng() & 1))) { bestB = B; best = &kv.second; } }
        if (best) { add(*best); return; }
        // far: move toward the smallest remaining constant: the successor nearest to it, or a factor of it
        u64 t = *min_element(T.begin(), T.end()); const Step* pick = nullptr; double bd = 1e30;
        for (auto& kv : S) { u64 s = kv.first; double dist;
            if (s <= t) { u64 q = t / s, rr = t - q * s; dist = log2((double)min(rr, s - rr) + 1) + (q > 1 ? 1.0 : 0.0) + (q > 1 && !Rs.count(q) ? 1.0 : 0); }
            else dist = log2((double)(s - t) + 1) + 0.5;
            dist += 0.3 * (rng() % 1000) / 1000.0;
            if (dist < bd) { bd = dist; pick = &kv.second; } }
        add(*pick);
    }
    int solve(const vector<u64>& st, const vector<u64>& K, int cap) {
        for (u64 s : st) { R.push_back(s); Rs.insert(s); }
        for (u64 k : K) if (!Rs.count(k)) T.push_back(k);
        sort(T.begin(), T.end()); T.erase(unique(T.begin(), T.end()), T.end());
        succ();
        while (!T.empty() && (int)steps.size() < cap) { if (optimal()) { if (T.empty()) break; } step(); succ(); }
        return T.empty() ? steps.size() : INT_MAX;
    }
};

int main(int argc, char** argv) {
    double secs = 10; int sampleR = 40; u64 seed = 1; int cap = 100000;
    for (int i = 1; i < argc; i++) { string a = argv[i];
        if (a == "--time") secs = atof(argv[++i]); else if (a == "--sample") sampleR = atoi(argv[++i]); else if (a == "--seed") seed = atoll(argv[++i]); else if (a == "--cap") cap = atoi(argv[++i]); }
    rng.seed(seed); string id;
    while (cin >> id) { int ns, nk; cin >> LIM >> ns; vector<u64> st(ns); for (auto& x : st) cin >> x; cin >> nk; vector<u64> K(nk); for (auto& x : K) cin >> x;
        auto t0 = chrono::steady_clock::now(); vector<Step> best; int bestN = INT_MAX, tries = 0;
        while (tries == 0 || chrono::duration<double>(chrono::steady_clock::now() - t0).count() < secs) { tries++;
            Run r; r.sampleR = sampleR; int n = r.solve(st, K, min(cap, bestN));
            if (n < bestN) { bestN = n; best = r.steps; } }
        cerr << id << " tries " << tries << " ops " << (bestN == INT_MAX ? -1 : bestN) << "\n";
        if (bestN == INT_MAX) continue;
        cout << "M " << id << " " << best.size() << "\n"; for (auto& s : best) cout << s.op << " " << s.a << " " << s.b << " " << s.v << "\n"; cout.flush(); }
}
