// seqsyn.cpp - from-scratch constructive builder (our own code, new basins instead of the public lineage).
// Targets are built one by one from a bounded pool of live values (LRU, <= ACT values so the 48-register limit
// holds). Each target: exact meet-in-the-middle over pool / one-step / two-step values (cost <= 5); otherwise
// "approximate, then fix the residual": t = A*B +- r or t = A +- r with A, B cheap, r solved recursively.
// Input: triwalk block format ("P id k s.. m t.. limit regs n" + n program lines, the program is ignored).
// Output: "R id 99999 n" + n lines "op i j d" for the best of --tries randomized builds.
// Build: g++ -O3 -march=native -std=c++17 -o bin/seqsyn engines/seqsyn.cpp
#include <bits/stdc++.h>
using namespace std;
typedef unsigned long long u64; typedef __int128 i128;
static mt19937_64 rng(1);
static double now() { return chrono::duration<double>(chrono::steady_clock::now().time_since_epoch()).count(); }

struct Node { u64 v; char op; int a, b; };
struct Ex { u64 v; char op; int a, b; int lvl; };   // a/b: >=0 node id, <0: -(index+1) into the expression table

static u64 LIM;
static inline bool apply(char op, u64 a, u64 b, u64& r) {
    switch (op) {
        case '+': r = a + b; return r <= LIM;
        case '-': if (a <= b) return false; r = a - b; return true;
        case '*': { i128 p = (i128)a * b; if (p > LIM) return false; r = (u64)p; return true; }
        default: if (!b || a % b) return false; r = a / b; return true;
    }
}
// all (op, y, yFirst) with x op y = t (yFirst=0) or y op x = t (yFirst=1)
static inline int inverses(u64 t, u64 x, u64* ys, char* ops, bool* yf) {
    int n = 0;
    if (t > x) { ys[n] = t - x; ops[n] = '+'; yf[n++] = 0; }
    if (x > t) { ys[n] = x - t; ops[n] = '-'; yf[n++] = 0; }
    if (t + x <= LIM) { ys[n] = t + x; ops[n] = '-'; yf[n++] = 1; }
    if (x > 1 && t % x == 0) { ys[n] = t / x; ops[n] = '*'; yf[n++] = 0; }
    if (t > 0 && x % t == 0 && x / t > 1) { ys[n] = x / t; ops[n] = '/'; yf[n++] = 0; }
    if ((i128)t * x <= LIM && x > 1) { ys[n] = t * x; ops[n] = '/'; yf[n++] = 1; }
    return n;
}

struct Builder {
    vector<Node> nodes; unordered_map<u64, int> idx; vector<int> act; int ACT; int nstart;
    vector<Ex> ex; unordered_map<u64, int> h1, h2;   // value -> ex index
    vector<pair<u64, int>> sorted12;                  // (value, ex index or node id ~) for nearest search

    int addNode(u64 v, char op, int a, int b) { auto it = idx.find(v); if (it != idx.end()) return it->second;
        nodes.push_back({v, op, a, b}); int id = nodes.size() - 1; idx[v] = id; return id; }
    void touch(int id) { auto it = find(act.begin(), act.end(), id); if (it != act.end()) act.erase(it); act.push_back(id);
        while ((int)act.size() > ACT) { for (size_t i = 0; i < act.size(); i++) if (act[i] >= nstart) { act.erase(act.begin() + i); break; } } }
    void tables(bool two) {
        ex.clear(); h1.clear(); h2.clear(); sorted12.clear();
        const char OPS[4] = {'+', '-', '*', '/'};
        for (size_t i = 0; i < act.size(); i++) for (size_t j = 0; j < act.size(); j++) for (char op : OPS) {
            if (j < i && (op == '+' || op == '*')) continue;
            u64 r; if (!apply(op, nodes[act[i]].v, nodes[act[j]].v, r) || r == 0 || idx.count(r) || h1.count(r)) continue;
            ex.push_back({r, op, act[i], act[j], 1}); h1[r] = ex.size() - 1; }
        size_t n1 = ex.size();
        if (two) for (size_t k = 0; k < n1; k++) for (int a : act) for (char op : OPS) for (int s = 0; s < 2; s++) {
            u64 x = nodes[a].v, y = ex[k].v, r; bool ok = s ? apply(op, y, x, r) : apply(op, x, y, r);
            if (!ok || r == 0 || idx.count(r) || h1.count(r) || h2.count(r)) continue;
            ex.push_back(s ? Ex{r, op, -(int)k - 1, a, 2} : Ex{r, op, a, -(int)k - 1, 2}); h2[r] = ex.size() - 1; }
        for (int a : act) sorted12.push_back({nodes[a].v, ~a});
        for (size_t k = 0; k < ex.size(); k++) sorted12.push_back({ex[k].v, (int)k});
        sort(sorted12.begin(), sorted12.end());
    }
    // reference: node id (>=0) or expression (~k encoded as -(k+1)); cost of a reference
    int refCost(int r) const { return r >= 0 ? 0 : ex[-r - 1].lvl; }
    int refOf(u64 v) { auto it = idx.find(v); if (it != idx.end()) return it->second;
        auto a = h1.find(v); if (a != h1.end()) return -a->second - 1; auto b = h2.find(v); if (b != h2.end()) return -b->second - 1; return INT_MIN; }
    u64 refVal(int r) const { return r >= 0 ? nodes[r].v : ex[-r - 1].v; }
    int materialize(int r) {   // returns node id
        if (r >= 0) { touch(r); return r; }
        Ex e = ex[-r - 1]; int a = materialize(e.a), b = materialize(e.b);
        int id = addNode(e.v, e.op, a, b); touch(id); return id; }
    // exact search: best (cost, op, refA, refB) with refA op refB = t, cost <= 5
    bool exact(u64 t, int& bc, char& bop, int& ba, int& bb) {
        bc = 99; u64 ys[6]; char ops[6]; bool yf[6];
        auto consider = [&](int ra, u64 x) { int n = inverses(t, x, ys, ops, yf); int ca = refCost(ra);
            for (int q = 0; q < n; q++) { int rb = refOf(ys[q]); if (rb == INT_MIN) continue; int c = ca + refCost(rb) + 1;
                if (c < bc || (c == bc && (rng() & 1))) { bc = c; bop = ops[q]; if (yf[q]) { ba = rb; bb = ra; } else { ba = ra; bb = rb; } } } };
        for (int a : act) consider(a, nodes[a].v);
        for (size_t k = 0; k < ex.size(); k++) consider(-(int)k - 1, ex[k].v);
        return bc < 99;
    }
    int nearest(u64 q) { auto it = lower_bound(sorted12.begin(), sorted12.end(), make_pair(q, INT_MIN));
        int best = -1; u64 bd = ~0ULL;
        for (int s = -2; s <= 1; s++) { auto j = it + s; if (j < sorted12.begin() || j >= sorted12.end()) continue;
            u64 d = j->first > q ? j->first - q : q - j->first; if (d < bd) { bd = d; best = j - sorted12.begin(); } }
        return best; }
    int encRef(int s) { int e = sorted12[s].second; return e < 0 ? ~e : -e - 1; }
    int mk(char op, int ra, int rb) { u64 r; if (!apply(op, refVal(ra), refVal(rb), r)) return INT_MIN;
        ex.push_back({r, op, ra, rb, refCost(ra) + refCost(rb) + 1}); return -(int)ex.size(); }
    int lookup2(u64 v) { auto it = idx.find(v); if (it != idx.end()) return it->second; auto a = h1.find(v); if (a != h1.end()) return -a->second - 1;
        auto b = h2.find(v); if (b != h2.end()) return -b->second - 1; return INT_MIN; }
    // deep exact search: smallest-cost expression for t up to cost MAXC (6), returns ref or INT_MIN
    int deep(u64 t, long long budget6) {
        u64 ys[6]; char ops[6]; bool yf[6]; u64 zs[6]; char ops2[6]; bool yf2[6];
        int r = lookup2(t); if (r != INT_MIN) return r;                                  // cost <= 2
        size_t nex = ex.size(); vector<int> c1, c2; for (size_t k = 0; k < nex; k++) (ex[k].lvl == 1 ? c1 : c2).push_back(-(int)k - 1);
        auto pair = [&](int ra, int rb, int q) { return yf[q] ? mk(ops[q], rb, ra) : mk(ops[q], ra, rb); };
        int bestR = INT_MIN, bestC = 99;
        auto offer = [&](int ref) { if (ref == INT_MIN) return; int c = refCost(ref); if (c < bestC) { bestC = c; bestR = ref; } };
        // X op Y with X in pool/C1/C2 and Y in pool/C1/C2  (cost up to 5)
        for (int pass = 0; pass < 3; pass++) {
            const vector<int>* L = pass == 0 ? nullptr : pass == 1 ? &c1 : &c2;
            size_t n = pass == 0 ? act.size() : L->size();
            for (size_t i = 0; i < n; i++) { int ra = pass == 0 ? act[i] : (*L)[i]; int ca = refCost(ra); if (ca + 1 >= bestC) break;
                int m = inverses(t, refVal(ra), ys, ops, yf);
                for (int q = 0; q < m; q++) { int rb = lookup2(ys[q]); if (rb == INT_MIN || ca + refCost(rb) + 1 >= bestC) continue; offer(pair(ra, rb, q)); } }
        }
        if (bestC <= 4) return bestR;
        // a op (b op Y), Y in C1/C2: cost up to 2+... (chains), and a op (X op Y) with X in C1, Y in C2 (cost 5)
        for (int a : act) { int m = inverses(t, nodes[a].v, ys, ops, yf);
            for (int q = 0; q < m; q++) { u64 y = ys[q];
                for (int b : act) { int m2 = inverses(y, nodes[b].v, zs, ops2, yf2);
                    for (int q2 = 0; q2 < m2; q2++) { int rw = lookup2(zs[q2]); if (rw == INT_MIN || refCost(rw) + 2 >= bestC) continue;
                        int inner = yf2[q2] ? mk(ops2[q2], rw, b) : mk(ops2[q2], b, rw); if (inner == INT_MIN) continue;
                        offer(yf[q] ? mk(ops[q], inner, a) : mk(ops[q], a, inner)); } }
                if (bestC <= 5) continue;
                for (int rx : c1) { int m2 = inverses(y, refVal(rx), zs, ops2, yf2);
                    for (int q2 = 0; q2 < m2; q2++) { int rw = lookup2(zs[q2]); if (rw == INT_MIN || refCost(rw) + 3 >= bestC) continue;
                        int inner = yf2[q2] ? mk(ops2[q2], rw, rx) : mk(ops2[q2], rx, rw); if (inner == INT_MIN) continue;
                        offer(yf[q] ? mk(ops[q], inner, a) : mk(ops[q], a, inner)); } } } }
        if (bestC <= 5) return bestR;
        // cost 6: a op (X op Y), X, Y in C2 (sampled to the budget)
        long long work = 0;
        vector<int> xs = c2; shuffle(xs.begin(), xs.end(), rng);
        for (int a : act) { int m = inverses(t, nodes[a].v, ys, ops, yf);
            for (int q = 0; q < m && work < budget6; q++) { u64 y = ys[q];
                size_t lim = min(xs.size(), (size_t)(budget6 / max<size_t>(1, act.size() * 3)));
                for (size_t i = 0; i < lim; i++) { int rx = xs[i]; work += 6; int m2 = inverses(y, refVal(rx), zs, ops2, yf2);
                    for (int q2 = 0; q2 < m2; q2++) { auto it = h2.find(zs[q2]); if (it == h2.end()) continue; int rw = -it->second - 1;
                        int inner = yf2[q2] ? mk(ops2[q2], rw, rx) : mk(ops2[q2], rx, rw); if (inner == INT_MIN) continue;
                        offer(yf[q] ? mk(ops[q], inner, a) : mk(ops[q], a, inner)); if (bestC <= 6) goto done6; } } } }
        done6:
        return bestR;
    }
    long long BUDGET6 = 200000000;
    // build value t (adds nodes), returns node id
    int build(u64 t, int depth) {
        auto it = idx.find(t); if (it != idx.end()) { touch(it->second); return it->second; }
        tables(true);
        int r = deep(t, depth == 0 ? BUDGET6 : BUDGET6 / 20);
        if (r != INT_MIN && (refCost(r) <= 6 || depth > 3)) { int id = materialize(r); touch(id); return id; }
        int exactCost = r == INT_MIN ? 99 : refCost(r);
        double bestE = exactCost; int mA = INT_MIN, mB = INT_MIN; u64 mr = 0; bool plus = true, mul = false;
        auto est = [](u64 x) { return x == 0 ? 0.0 : x < 64 ? 1.0 : 1.0 + (63 - __builtin_clzll(x)) / 8.0; };
        { int s = nearest(t); int ra = encRef(s); u64 A = refVal(ra); u64 d = A > t ? A - t : t - A;
          double e = refCost(ra) + 1 + est(d); if (e < bestE) { bestE = e; mA = ra; mul = false; mr = d; plus = A < t; } }
        vector<int> cand; for (int a : act) cand.push_back(a); for (size_t k = 0; k < ex.size(); k++) if (ex[k].lvl == 1) cand.push_back(-(int)k - 1);
        for (int ra : cand) { u64 A = refVal(ra); if (A < 2) continue; u64 q = t / A; if (q < 2) continue;
            for (u64 qq : {q, q + 1}) { int s = nearest(qq); if (s < 0) continue; int rb = encRef(s); u64 B = refVal(rb);
                i128 P = (i128)A * B; if (P > LIM || P == 0) continue; u64 Pv = (u64)P; u64 d = Pv > t ? Pv - t : t - Pv;
                double e = refCost(ra) + refCost(rb) + 2 + est(d) + (d == 0 ? -1 : 0);
                if (e < bestE - 1e-9) { bestE = e; mA = ra; mB = rb; mul = true; mr = d; plus = Pv < t; } } }
        if (mA == INT_MIN) { int id = materialize(r); touch(id); return id; }
        int A = mul ? addProd(mA, mB) : materialize(mA);
        if (mr == 0) { touch(A); return A; }
        int rr = build(mr, depth + 1);
        touch(A);
        int id = plus ? addNode(t, '+', A, rr) : addNode(t, '-', A, rr); touch(id); return id;
    }
    int addProd(int ra, int rb) { u64 v = refVal(ra) * refVal(rb); int a = materialize(ra), b = materialize(rb); int id = addNode(v, '*', a, b); touch(id); return id; }
};

struct Puzzle { string id; vector<u64> st, tg; u64 lim; int regs; };
static bool readPuzzle(istream& in, Puzzle& p) {
    string tag; if (!(in >> tag)) return false; int k, m, n; in >> p.id >> k; p.st.resize(k); for (auto& x : p.st) in >> x;
    in >> m; p.tg.resize(m); for (auto& x : p.tg) in >> x; in >> p.lim >> p.regs >> n;
    for (int i = 0; i < n; i++) { string op; int a, b, c; in >> op >> a >> b >> c; } return true; }

// emit in creation order with register allocation; empty on failure
static vector<array<int, 4>> emit(const Builder& B, const Puzzle& p) {
    int N = B.nodes.size(); vector<int> last(N, -1);
    for (int i = B.nstart; i < N; i++) { last[B.nodes[i].a] = i; last[B.nodes[i].b] = i; }
    vector<int> reg(N, -1); vector<int> freeR; for (int r = p.regs - 1; r >= (int)p.st.size(); r--) freeR.push_back(r);
    for (int i = 0; i < B.nstart; i++) { reg[i] = i; if (last[i] < 0) freeR.push_back(i); }
    vector<array<int, 4>> out;
    for (int i = B.nstart; i < N; i++) { const Node& x = B.nodes[i];
        int ra = reg[x.a], rb = reg[x.b];
        if (last[x.a] == i) freeR.push_back(ra); if (last[x.b] == i && x.b != x.a) freeR.push_back(rb);
        if (freeR.empty()) return {};
        // lowest free register
        auto mi = min_element(freeR.begin(), freeR.end()); int d = *mi; freeR.erase(mi); reg[i] = d;
        if (last[i] < 0) freeR.push_back(d);
        out.push_back({x.op, ra, rb, d}); }
    return out;
}

int main(int argc, char** argv) {
    double secs = 30; int act = 40; u64 seed = 1; int order = 0; int verbose = 0; long long budget = 200000000;
    for (int i = 1; i < argc; i++) { string a = argv[i];
        if (a == "--verbose") verbose = 1; else if (a == "--budget") budget = atoll(argv[++i]); else if (a == "--time") secs = atof(argv[++i]); else if (a == "--act") act = atoi(argv[++i]); else if (a == "--seed") seed = atoll(argv[++i]); else if (a == "--order") order = atoi(argv[++i]); }
    rng.seed(seed); Puzzle p;
    while (readPuzzle(cin, p)) {
        LIM = p.lim; double t0 = now(); vector<array<int, 4>> best; int tries = 0;
        while (now() - t0 < secs || best.empty()) { tries++;
            Builder B; B.ACT = act; B.BUDGET6 = budget; for (u64 s : p.st) { int id = B.addNode(s, 's', -1, -1); B.act.push_back(id); } B.nstart = B.nodes.size();
            vector<u64> T = p.tg; if (order == 0) shuffle(T.begin(), T.end(), rng); else sort(T.begin(), T.end());
            if (order == 2) { // small first, random within thirds
                for (size_t s = 0; s < 3; s++) shuffle(T.begin() + T.size() * s / 3, T.begin() + T.size() * (s + 1) / 3, rng); }
            for (u64 t : T) { size_t n0 = B.nodes.size(); B.build(t, 0); if (verbose) cerr << "t " << (63 - __builtin_clzll(t)) << "b cost " << B.nodes.size() - n0 << " act " << B.act.size() << " c1 " << B.h1.size() << " c2 " << B.h2.size() << "\n"; }
            auto prog = emit(B, p);
            if (!prog.empty() && (best.empty() || prog.size() < best.size())) best = prog;
            if (tries > 100000) break; }
        if (best.empty()) { cerr << p.id << " failed\n"; continue; }
        cerr << p.id << " tries " << tries << " len " << best.size() << "\n";
        cout << "R " << p.id << " 99999 " << best.size() << "\n";
        for (auto& x : best) cout << (char)x[0] << " " << x[1] << " " << x[2] << " " << x[3] << "\n";
        cout.flush();
    }
}
