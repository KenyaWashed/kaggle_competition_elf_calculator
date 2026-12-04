// conex: value-set cone exchange.
// For every target t of a program, take its exclusive cone X (values that only t needs, t included) and search
// for t again with k < |X| new instructions, using as operands ALL other values of the program (not only the
// registers live at one position). Candidates are printed; the Python driver re-schedules them into 48 registers
// and keeps the ones that replay correctly.
//
// Input (stdin): P-blocks   "P id k s1..sk m t1..tm L regs n" + n lines "op i j d"
// Output (stdout): for each candidate
//   C id target k |X|
//   X x1 x2 ...            (removed values)
//   I op a b c             (k lines, new instructions on values, in order)
#include <bits/stdc++.h>
using namespace std;
typedef unsigned long long u64;
typedef long long ll;

static u64 L;
static inline ll ap(int op, u64 a, u64 b) {
    u64 v;
    if (op == 0) v = a + b;
    else if (op == 1) { if (a <= b) return -1; v = a - b; }
    else if (op == 2) { if (b && a > L / b) return -1; v = a * b; }
    else { if (b == 0 || a % b) return -1; v = a / b; }
    if (v == 0 || v > L) return -1;
    return (ll)v;
}
// t = c (form) y  ->  y
static inline ll inv(u64 t, u64 c, int f) {
    switch (f) {
        case 0: return t > c ? (ll)(t - c) : -1;            // c + y
        case 1: return c > t ? (ll)(c - t) : -1;            // c - y
        case 2: return t <= L - c ? (ll)(t + c) : -1;       // y - c
        case 3: return t % c == 0 ? (ll)(t / c) : -1;       // c * y
        case 4: return c % t == 0 ? (ll)(c / t) : -1;       // c / y
        default: return t <= L / c ? (ll)(t * c) : -1;     // y / c
    }
}
static const char OPC[4] = {'+', '-', '*', '/'};
// instruction producing t from known operand c and y under form f
static inline void formIns(int f, u64 c, u64 y, char& op, u64& a, u64& b) {
    switch (f) {
        case 0: op = '+'; a = c; b = y; break;
        case 1: op = '-'; a = c; b = y; break;
        case 2: op = '-'; a = y; b = c; break;
        case 3: op = '*'; a = c; b = y; break;
        case 4: op = '/'; a = c; b = y; break;
        default: op = '/'; a = y; b = c; break;
    }
}

struct Hash {   // open addressing value -> int
    vector<u64> k; vector<int> v; u64 mask = 0; int bits = 0;
    void init(size_t n) { bits = 4; while ((1ULL << bits) < 2 * n + 8) bits++; mask = (1ULL << bits) - 1; k.assign(mask + 1, 0); v.assign(mask + 1, -1); }
    inline size_t slot(u64 x) const { return (x * 0x9E3779B97F4A7C15ULL) >> (64 - bits); }
    inline int get(u64 x) const { size_t i = slot(x); while (k[i]) { if (k[i] == x) return v[i]; i = (i + 1) & mask; } return -1; }
    inline bool put(u64 x, int val) { size_t i = slot(x); while (k[i]) { if (k[i] == x) return false; i = (i + 1) & mask; } k[i] = x; v[i] = val; return true; }
};

struct Puzzle { string id; vector<u64> start, targets; u64 L; int regs; vector<array<int, 4>> prog; };
static bool readP(istream& in, Puzzle& p) {
    string tag; if (!(in >> tag) || tag != "P") return false;
    int k, m, n; in >> p.id >> k; p.start.resize(k); for (auto& x : p.start) in >> x;
    in >> m; p.targets.resize(m); for (auto& x : p.targets) in >> x;
    in >> p.L >> p.regs >> n; p.prog.resize(n);
    for (auto& x : p.prog) { string op; in >> op >> x[1] >> x[2] >> x[3]; x[0] = op[0]; }
    return true;
}

int main(int argc, char** argv) {
    int maxK = 4; double tlimit = 1e9; int verbose = 0;
    for (int i = 1; i < argc; i++) { string a = argv[i]; if (a == "--maxk") maxK = atoi(argv[++i]); else if (a == "--time") tlimit = atof(argv[++i]); else if (a == "--verbose") verbose = 1; }
    ios::sync_with_stdio(false);
    Puzzle P;
    while (readP(cin, P)) {
        L = P.L; auto T0 = chrono::steady_clock::now();
        // replay: first derivation of every value
        vector<u64> reg(P.regs, 0); vector<char> def(P.regs, 0);
        unordered_map<u64, int> id; vector<u64> val; vector<array<ll, 2>> dep; vector<int> isStart;
        auto getId = [&](u64 v) { auto it = id.find(v); if (it != id.end()) return it->second; int i = val.size(); id[v] = i; val.push_back(v); dep.push_back({-1, -1}); isStart.push_back(0); return i; };
        for (size_t i = 0; i < P.start.size(); i++) { reg[i] = P.start[i]; def[i] = 1; int x = getId(P.start[i]); isStart[x] = 1; }
        vector<int> order;   // computed values in creation order
        for (auto& ins : P.prog) {
            u64 a = reg[ins[1]], b = reg[ins[2]]; int op = ins[0] == '+' ? 0 : ins[0] == '-' ? 1 : ins[0] == '*' ? 2 : 3;
            ll v = ap(op, a, b); if (v < 0) { cerr << "bad program " << P.id << "\n"; break; }
            bool fresh = !id.count((u64)v); int x = getId((u64)v);
            if (fresh) { dep[x] = {(ll)id[a], (ll)id[b]}; order.push_back(x); }
            reg[ins[3]] = (u64)v;
        }
        int N = val.size();
        // targets and needed values
        vector<int> tIdx; unordered_set<u64> tset(P.targets.begin(), P.targets.end());
        for (u64 t : P.targets) { auto it = id.find(t); if (it != id.end() && !isStart[it->second]) tIdx.push_back(it->second); }
        sort(tIdx.begin(), tIdx.end()); tIdx.erase(unique(tIdx.begin(), tIdx.end()), tIdx.end());
        int nt = tIdx.size();
        vector<u64> owner(N, 0);   // bitmask of targets that need the value (targets <= 64)
        vector<int> tbit(N, -1); for (int i = 0; i < nt; i++) tbit[tIdx[i]] = i;
        for (int i = (int)order.size() - 1; i >= 0; i--) {
            int x = order[i]; if (tbit[x] >= 0) owner[x] |= 1ULL << tbit[x];
            if (!owner[x]) continue;
            for (int s = 0; s < 2; s++) { int d = dep[x][s]; if (d >= 0 && !isStart[d]) owner[d] |= owner[x]; }
        }
        vector<char> needed(N, 0); for (int x = 0; x < N; x++) needed[x] = isStart[x] || owner[x];

        for (int ti = 0; ti < nt; ti++) {
            if (chrono::duration<double>(chrono::steady_clock::now() - T0).count() > tlimit) break;
            int t = tIdx[ti]; u64 tv = val[t];
            vector<int> X; for (int x = 0; x < N; x++) if (!isStart[x] && owner[x] == (1ULL << ti)) X.push_back(x);
            int cs = X.size(); int kmax = min(maxK, cs - 1); if (kmax < 1) continue;
            vector<char> inX(N, 0); for (int x : X) inX[x] = 1;
            vector<u64> R; for (int x = 0; x < N; x++) if (needed[x] && !inX[x]) R.push_back(val[x]);
            int n = R.size();
            Hash HR; HR.init(n); for (int i = 0; i < n; i++) HR.put(R[i], i);
            // L1
            vector<u64> v1; vector<int> a1, b1; vector<uint8_t> o1; Hash H1; H1.init((size_t)n * n * 3 + 16);
            for (int i = 0; i < n; i++) for (int j = 0; j < n; j++) for (int op = 0; op < 4; op++) {
                if ((op == 0 || op == 2) && j < i) continue;
                ll v = ap(op, R[i], R[j]); if (v < 0 || HR.get(v) >= 0) continue;
                if (H1.put(v, v1.size())) { v1.push_back(v); a1.push_back(i); b1.push_back(j); o1.push_back(op); }
            }
            int m1 = v1.size();
            // result: list of instructions
            vector<tuple<char, u64, u64, u64>> ins; bool found = false; int kf = 0;
            auto l1ins = [&](int q) { ins.push_back({OPC[o1[q]], R[a1[q]], R[b1[q]], v1[q]}); };
            auto emit = [&](int f, u64 c, u64 y, u64 res) { char op; u64 a, b; formIns(f, c, y, op, a, b); ins.push_back({op, a, b, res}); };
            // k = 1
            { int q = H1.get(tv); if (q >= 0) { l1ins(q); found = true; kf = 1; } }
            // k = 2: t = r (f) y, y in L1
            if (!found && kmax >= 2)
                for (int r = 0; r < n && !found; r++) for (int f = 0; f < 6 && !found; f++) {
                    ll y = inv(tv, R[r], f); if (y <= 0) continue; int q = H1.get(y);
                    if (q >= 0) { l1ins(q); emit(f, R[r], y, tv); found = true; kf = 2; }
                }
            // k = 3: t = x (f) y with x, y in L1 ; t = r (f) [r2 (f2) y]
            if (!found && kmax >= 3) {
                for (int x = 0; x < m1 && !found; x++) for (int f = 0; f < 6 && !found; f++) {
                    ll y = inv(tv, v1[x], f); if (y <= 0) continue; int q = H1.get(y);
                    if (q >= 0) { l1ins(x); if (q != x) l1ins(q); emit(f, v1[x], y, tv); found = true; kf = 3; }
                }
                for (int r = 0; r < n && !found; r++) for (int f = 0; f < 6 && !found; f++) {
                    ll u = inv(tv, R[r], f); if (u <= 0 || HR.get(u) >= 0) continue;
                    for (int r2 = 0; r2 < n && !found; r2++) for (int f2 = 0; f2 < 6 && !found; f2++) {
                        ll y = inv(u, R[r2], f2); if (y <= 0) continue; int q = H1.get(y);
                        if (q >= 0) { l1ins(q); emit(f2, R[r2], y, u); emit(f, R[r], u, tv); found = true; kf = 3; }
                    }
                }
            }
            // k = 4: t = r (f) [x (f2) y] ; t = x (f) [r (f2) y]   (x, y in L1)
            if (!found && kmax >= 4) {
                for (int r = 0; r < n && !found; r++) for (int f = 0; f < 6 && !found; f++) {
                    ll u = inv(tv, R[r], f); if (u <= 0 || HR.get(u) >= 0) continue;
                    for (int x = 0; x < m1 && !found; x++) for (int f2 = 0; f2 < 6 && !found; f2++) {
                        ll y = inv(u, v1[x], f2); if (y <= 0) continue; int q = H1.get(y);
                        if (q >= 0) { l1ins(x); if (q != x) l1ins(q); emit(f2, v1[x], y, u); emit(f, R[r], u, tv); found = true; kf = 4; }
                    }
                }
                for (int x = 0; x < m1 && !found; x++) for (int f = 0; f < 6 && !found; f++) {
                    ll u = inv(tv, v1[x], f); if (u <= 0 || HR.get(u) >= 0) continue;
                    for (int r = 0; r < n && !found; r++) for (int f2 = 0; f2 < 6 && !found; f2++) {
                        ll y = inv(u, R[r], f2); if (y <= 0) continue; int q = H1.get(y);
                        if (q >= 0) { l1ins(x); if (q != x) l1ins(q); emit(f2, R[r], y, u); emit(f, v1[x], u, tv); found = true; kf = 4; }
                    }
                }
            }
            // k = 5: t = X (f) Y with X, Y in C2 = R (f) L1   (meet in the middle over a sorted C2; R12/R13 follow-up)
            size_t m2 = 0;
            if (!found && kmax >= 5) {
                vector<u64> c2; c2.reserve((size_t)n * m1 * 2);
                for (int r = 0; r < n; r++) for (int q = 0; q < m1; q++) for (int op = 0; op < 4; op++) for (int s = 0; s < 2; s++) {
                    if (s && (op == 0 || op == 2)) continue;
                    ll v = s ? ap(op, v1[q], R[r]) : ap(op, R[r], v1[q]); if (v < 0) continue;
                    if (HR.get(v) >= 0 || H1.get(v) >= 0) continue; c2.push_back((u64)v); }
                sort(c2.begin(), c2.end()); c2.erase(unique(c2.begin(), c2.end()), c2.end()); m2 = c2.size();
                auto inC2 = [&](u64 y) { return binary_search(c2.begin(), c2.end(), y); };
                // provenance of a C2 value: r (f) y, y in L1
                auto prov = [&](u64 v) { for (int r = 0; r < n; r++) for (int f = 0; f < 6; f++) { ll y = inv(v, R[r], f); if (y <= 0) continue; int q = H1.get(y);
                        if (q >= 0) { l1ins(q); emit(f, R[r], y, v); return true; } } return false; };
                for (size_t xi = 0; xi < m2 && !found; xi++) { u64 x = c2[xi];
                    for (int f = 0; f < 6 && !found; f++) { ll y = inv(tv, x, f); if (y <= 0 || ((f == 0 || f == 3) && (u64)y < x)) continue;   // symmetric forms: each pair once
                        if (!inC2((u64)y)) continue;
                        if (prov(x) && ((u64)y == x || prov((u64)y))) { emit(f, x, y, tv); found = true; kf = 5; } else ins.clear(); } }
            }
            if (verbose) cerr << "S " << P.id << " C2=" << m2 << " t=" << tv << " cone=" << cs << " pool=" << n << " L1=" << m1 << " found_k=" << (found ? kf : -1) << "\n";
            if (!found) continue;
            // dedupe values computed twice (e.g. the same L1 value used twice)
            vector<tuple<char, u64, u64, u64>> clean; unordered_set<u64> seen(R.begin(), R.end());
            for (auto& z : ins) if (!seen.count(get<3>(z))) { seen.insert(get<3>(z)); clean.push_back(z); }
            if ((int)clean.size() >= cs) continue;
            cout << "C " << P.id << " " << tv << " " << clean.size() << " " << cs << "\nX";
            for (int x : X) cout << " " << val[x];
            cout << "\n";
            for (auto& z : clean) cout << "I " << get<0>(z) << " " << get<1>(z) << " " << get<2>(z) << " " << get<3>(z) << "\n";
            cout.flush();
        }
        cout << "E " << P.id << "\n"; cout.flush();
    }
    return 0;
}
