// pairx: joint synthesis of several targets through one shared deep helper h.
// For every target t (exclusive cone X_t, size c_t) list the helpers h with t = h (op) y, y an existing value
// (cost 0) or a one-step value (cost 1). Helpers that appear for >= 2 targets S are candidates: rebuild h with
// at most  sum_{t in S} c_t - sum_{t in S} (1 + cost y_t) - 1  instructions (exact meet-in-the-middle, depth <= 4)
// from the values left after deleting all cones of S. Output uses the conex candidate format.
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
static inline ll inv(u64 t, u64 c, int f) {
    switch (f) {
        case 0: return t > c ? (ll)(t - c) : -1;
        case 1: return c > t ? (ll)(c - t) : -1;
        case 2: return t <= L - c ? (ll)(t + c) : -1;
        case 3: return t % c == 0 ? (ll)(t / c) : -1;
        case 4: return c % t == 0 ? (ll)(c / t) : -1;
        default: return t <= L / c ? (ll)(t * c) : -1;
    }
}
static const char OPC[4] = {'+', '-', '*', '/'};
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
struct Hash {
    vector<u64> k; vector<int> v; u64 mask = 0; int bits = 0;
    void init(size_t n) { bits = 4; while ((1ULL << bits) < 2 * n + 8) bits++; mask = (1ULL << bits) - 1; k.assign(mask + 1, 0); v.assign(mask + 1, -1); }
    inline size_t slot(u64 x) const { return (x * 0x9E3779B97F4A7C15ULL) >> (64 - bits); }
    inline int get(u64 x) const { size_t i = slot(x); while (k[i]) { if (k[i] == x) return v[i]; i = (i + 1) & mask; } return -1; }
    inline bool put(u64 x, int val) { size_t i = slot(x); while (k[i]) { if (k[i] == x) return false; i = (i + 1) & mask; } k[i] = x; v[i] = val; return true; }
};
typedef tuple<char, u64, u64, u64> Ins;

// pool + one-step layer
struct Layer {
    vector<u64> R; Hash HR; vector<u64> v1; vector<int> a1, b1; vector<uint8_t> o1; Hash H1;
    void build(const vector<u64>& pool) {
        R = pool; int n = R.size(); HR.init(n); for (int i = 0; i < n; i++) HR.put(R[i], i);
        v1.clear(); a1.clear(); b1.clear(); o1.clear(); H1.init((size_t)n * n * 3 + 16);
        for (int i = 0; i < n; i++) for (int j = 0; j < n; j++) for (int op = 0; op < 4; op++) {
            if ((op == 0 || op == 2) && j < i) continue;
            ll v = ap(op, R[i], R[j]); if (v < 0 || HR.get(v) >= 0) continue;
            if (H1.put(v, v1.size())) { v1.push_back(v); a1.push_back(i); b1.push_back(j); o1.push_back(op); }
        }
    }
    void l1ins(int q, vector<Ins>& ins) const { ins.push_back({OPC[o1[q]], R[a1[q]], R[b1[q]], v1[q]}); }
    // smallest k <= kmax building tv from the pool; instructions appended
    int search(u64 tv, int kmax, vector<Ins>& ins) const {
        int n = R.size(), m1 = v1.size();
        auto emit = [&](int f, u64 c, u64 y, u64 res) { char op; u64 a, b; formIns(f, c, y, op, a, b); ins.push_back({op, a, b, res}); };
        if (HR.get(tv) >= 0) return 0;
        if (kmax >= 1) { int q = H1.get(tv); if (q >= 0) { l1ins(q, ins); return 1; } }
        if (kmax >= 2) for (int r = 0; r < n; r++) for (int f = 0; f < 6; f++) {
            ll y = inv(tv, R[r], f); if (y <= 0) continue; int q = H1.get(y);
            if (q >= 0) { l1ins(q, ins); emit(f, R[r], y, tv); return 2; } }
        if (kmax >= 3) {
            for (int x = 0; x < m1; x++) for (int f = 0; f < 6; f++) {
                ll y = inv(tv, v1[x], f); if (y <= 0) continue; int q = H1.get(y);
                if (q >= 0) { l1ins(x, ins); if (q != x) l1ins(q, ins); emit(f, v1[x], y, tv); return 3; } }
            for (int r = 0; r < n; r++) for (int f = 0; f < 6; f++) {
                ll u = inv(tv, R[r], f); if (u <= 0 || HR.get(u) >= 0) continue;
                for (int r2 = 0; r2 < n; r2++) for (int f2 = 0; f2 < 6; f2++) {
                    ll y = inv(u, R[r2], f2); if (y <= 0) continue; int q = H1.get(y);
                    if (q >= 0) { l1ins(q, ins); emit(f2, R[r2], y, u); emit(f, R[r], u, tv); return 3; } } }
        }
        if (kmax >= 4) {
            for (int r = 0; r < n; r++) for (int f = 0; f < 6; f++) {
                ll u = inv(tv, R[r], f); if (u <= 0 || HR.get(u) >= 0) continue;
                for (int x = 0; x < m1; x++) for (int f2 = 0; f2 < 6; f2++) {
                    ll y = inv(u, v1[x], f2); if (y <= 0) continue; int q = H1.get(y);
                    if (q >= 0) { l1ins(x, ins); if (q != x) l1ins(q, ins); emit(f2, v1[x], y, u); emit(f, R[r], u, tv); return 4; } } }
            for (int x = 0; x < m1; x++) for (int f = 0; f < 6; f++) {
                ll u = inv(tv, v1[x], f); if (u <= 0 || HR.get(u) >= 0) continue;
                for (int r = 0; r < n; r++) for (int f2 = 0; f2 < 6; f2++) {
                    ll y = inv(u, R[r], f2); if (y <= 0) continue; int q = H1.get(y);
                    if (q >= 0) { l1ins(x, ins); if (q != x) l1ins(q, ins); emit(f2, R[r], y, u); emit(f, v1[x], u, tv); return 4; } } }
        }
        return -1;
    }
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

struct Pre { u64 h; int t; int yref; uint8_t f, ycost; };   // yref: pool index (ycost 0) or L1 index (ycost 1)

int main(int argc, char** argv) {
    int maxK = 4, maxCand = 400, verbose = 0;
    for (int i = 1; i < argc; i++) { string a = argv[i];
        if (a == "--maxk") maxK = atoi(argv[++i]); else if (a == "--cand") maxCand = atoi(argv[++i]); else if (a == "--verbose") verbose = 1; }
    ios::sync_with_stdio(false);
    Puzzle P;
    while (readP(cin, P)) {
        L = P.L;
        vector<u64> reg(P.regs, 0);
        unordered_map<u64, int> id; vector<u64> val; vector<array<ll, 2>> dep; vector<int> isStart;
        auto getId = [&](u64 v) { auto it = id.find(v); if (it != id.end()) return it->second; int i = val.size(); id[v] = i; val.push_back(v); dep.push_back({-1, -1}); isStart.push_back(0); return i; };
        for (size_t i = 0; i < P.start.size(); i++) { reg[i] = P.start[i]; isStart[getId(P.start[i])] = 1; }
        vector<int> order;
        for (auto& ins : P.prog) {
            u64 a = reg[ins[1]], b = reg[ins[2]]; int op = ins[0] == '+' ? 0 : ins[0] == '-' ? 1 : ins[0] == '*' ? 2 : 3;
            ll v = ap(op, a, b); bool fresh = !id.count((u64)v); int x = getId((u64)v);
            if (fresh) { dep[x] = {(ll)id[a], (ll)id[b]}; order.push_back(x); }
            reg[ins[3]] = (u64)v;
        }
        int N = val.size();
        vector<int> tIdx; for (u64 t : P.targets) { auto it = id.find(t); if (it != id.end() && !isStart[it->second]) tIdx.push_back(it->second); }
        sort(tIdx.begin(), tIdx.end()); tIdx.erase(unique(tIdx.begin(), tIdx.end()), tIdx.end());
        int nt = tIdx.size(); if (nt > 64) { cout << "E " << P.id << "\n"; continue; }
        vector<u64> owner(N, 0); vector<int> tbit(N, -1); for (int i = 0; i < nt; i++) tbit[tIdx[i]] = i;
        for (int i = (int)order.size() - 1; i >= 0; i--) {
            int x = order[i]; if (tbit[x] >= 0) owner[x] |= 1ULL << tbit[x];
            if (!owner[x]) continue;
            for (int s = 0; s < 2; s++) { int d = dep[x][s]; if (d >= 0 && !isStart[d]) owner[d] |= owner[x]; }
        }
        vector<char> needed(N, 0); for (int x = 0; x < N; x++) needed[x] = isStart[x] || owner[x];
        vector<int> cone(nt, 0); vector<int> coneOf(N, -1);
        for (int x = 0; x < N; x++) if (!isStart[x] && owner[x] && __builtin_popcountll(owner[x]) == 1) { int t = __builtin_ctzll(owner[x]); cone[t]++; coneOf[x] = t; }
        // global layer: every needed value except cone-internal helpers (targets stay; they are pool members for others)
        vector<u64> pool; for (int x = 0; x < N; x++) if (needed[x] && (coneOf[x] < 0 || tbit[x] >= 0)) pool.push_back(val[x]);
        Layer G; G.build(pool);
        // preimages
        vector<Pre> pre;
        unordered_set<u64> tvals; for (int ti = 0; ti < nt; ti++) tvals.insert(val[tIdx[ti]]);
        vector<char> l1ok(G.v1.size(), 1);
        for (size_t q = 0; q < G.v1.size(); q++) if (tvals.count(G.R[G.a1[q]]) || tvals.count(G.R[G.b1[q]])) l1ok[q] = 0;
        for (int ti = 0; ti < nt; ti++) {
            if (cone[ti] < 2) continue;
            u64 tv = val[tIdx[ti]];
            for (int r = 0; r < (int)G.R.size(); r++) { if (tvals.count(G.R[r])) continue; for (int f = 0; f < 6; f++) { ll h = inv(tv, G.R[r], f); if (h > 1 && G.HR.get(h) < 0) pre.push_back({(u64)h, ti, r, (uint8_t)f, 0}); } }
            for (int q = 0; q < (int)G.v1.size(); q++) if (l1ok[q]) for (int f = 0; f < 6; f++) { ll h = inv(tv, G.v1[q], f); if (h > 1 && G.HR.get(h) < 0) pre.push_back({(u64)h, ti, q, (uint8_t)f, 1}); }
        }
        sort(pre.begin(), pre.end(), [](const Pre& a, const Pre& b) { return a.h < b.h || (a.h == b.h && a.ycost < b.ycost); });
        // candidate groups
        struct Cand { u64 h; vector<Pre> use; int budget; };
        vector<Cand> cands;
        for (size_t i = 0; i < pre.size();) {
            size_t j = i; while (j < pre.size() && pre[j].h == pre[i].h) j++;
            if (j - i >= 2) {
                vector<Pre> use; u64 seen = 0;
                for (size_t k = i; k < j; k++) if (!(seen >> pre[k].t & 1)) { seen |= 1ULL << pre[k].t; use.push_back(pre[k]); }
                if (use.size() >= 2) {
                    int budget = -1; for (auto& u : use) budget += cone[u.t] - 1 - u.ycost;
                    if (budget >= 1) cands.push_back({pre[i].h, use, budget});
                }
            }
            i = j;
        }
        sort(cands.begin(), cands.end(), [](const Cand& a, const Cand& b) { return a.budget > b.budget; });
        if (verbose) cerr << "S " << P.id << " targets " << nt << " pool " << pool.size() << " L1 " << G.v1.size() << " pre " << pre.size() << " cands " << cands.size() << "\n";
        int emitted = 0;
        for (size_t ci = 0; ci < cands.size() && (int)ci < maxCand; ci++) {
            auto& C = cands[ci];
            // pool without the cones of S
            u64 mask = 0; for (auto& u : C.use) mask |= 1ULL << u.t;
            vector<u64> pool2; for (int x = 0; x < N; x++) if (needed[x] && !(owner[x] && !isStart[x] && (owner[x] & ~mask) == 0)) pool2.push_back(val[x]);
            // y operands must survive the deletion
            unordered_set<u64> alive(pool2.begin(), pool2.end());
            bool ok = true; vector<Ins> tail;
            for (auto& u : C.use) {
                u64 y; if (u.ycost == 0) { y = G.R[u.yref]; if (!alive.count(y)) { ok = false; break; } }
                else { y = G.v1[u.yref]; if (!alive.count(G.R[G.a1[u.yref]]) || !alive.count(G.R[G.b1[u.yref]])) { ok = false; break; } G.l1ins(u.yref, tail); }
                char op; u64 a, b; formIns(u.f, C.h, y, op, a, b); tail.push_back({op, a, b, val[tIdx[u.t]]});
            }
            if (!ok) continue;
            int kmax = min(maxK, C.budget);
            Layer Lh; Lh.build(pool2);
            vector<Ins> ins; int k = Lh.search(C.h, kmax, ins);
            if (verbose) cerr << "  cand h=" << C.h << " n=" << C.use.size() << " budget=" << C.budget << " k=" << k << "\n";
            if (k < 0) continue;
            for (auto& z : tail) ins.push_back(z);
            vector<Ins> clean; unordered_set<u64> seen2(pool2.begin(), pool2.end());
            for (auto& z : ins) if (!seen2.count(get<3>(z))) { seen2.insert(get<3>(z)); clean.push_back(z); }
            int cs = 0; for (auto& u : C.use) cs += cone[u.t];
            if ((int)clean.size() >= cs) continue;
            cout << "C " << P.id << " " << val[tIdx[C.use[0].t]] << " " << clean.size() << " " << cs << "\nX";
            for (int x = 0; x < N; x++) if (owner[x] && !isStart[x] && (owner[x] & ~mask) == 0) cout << " " << val[x];
            cout << "\n";
            for (auto& z : clean) cout << "I " << get<0>(z) << " " << get<1>(z) << " " << get<2>(z) << " " << get<3>(z) << "\n";
            cout.flush(); emitted++;
        }
        if (verbose) cerr << "  emitted " << emitted << "\n";
        cout << "E " << P.id << "\n"; cout.flush();
    }
    return 0;
}
