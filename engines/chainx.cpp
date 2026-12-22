// chainx: rebuild a target's exclusive cone X with fewer instructions by meeting in the middle FROM THE TARGET SIDE.
// Only C2 = (V op V) op V is stored; the target is unwound by values of V and C1 = V op V:
//   k=5: t = C2 op C2                      (R14's shape)
//   k=5: t = (C2 op C1) op V, any order     z = inv(inv(t, v), c1) in C2      ~|V| |C1| |C2| combinations (~2^50)
//   k=6: t = (C2 op C1) op C1, (C2 op C2) op V, ((C2 op C1) op V) op V       ~|C1|^2 |C2| combinations (~2^57)
//   k=4: t = (C2 op V) op V, and t = C2 op C1 (sanity; the frontier should have none)
// Tables are built per target from the values outside X that do not descend from t.
// Input: P-blocks (see conex.cpp). Output: conex candidate blocks "C id t k |X|", "X ...", "I op a b c".
// Options: --min c (smallest cone tried, default 6) --gain g (need k <= |X| - g, default 1) --hits n (per target)
//          --secs s (per target) --k5 0/1 --k6 0/1 --win W (additive window 2^W)
#include <bits/stdc++.h>
#include <immintrin.h>
using namespace std;
typedef unsigned long long u64; typedef long long ll; typedef unsigned __int128 u128;
static u64 L;
static double now() { return chrono::duration<double>(chrono::steady_clock::now().time_since_epoch()).count(); }
static inline u64 ap(int op, u64 a, u64 b) {   // 0 = invalid
    if (op == 0) { u64 v = a + b; return v <= L ? v : 0; }
    if (op == 1) return a > b ? a - b : 0;
    if (op == 2) { u128 v = (u128)a * b; return v <= L ? (u64)v : 0; }
    return b && a % b == 0 ? a / b : 0;
}
static const char OPC[5] = "+-*/";
// every (op, x, y) with result t where one operand is c; other = the unknown operand
struct Inv { u64 y; int op; bool cFirst; };
static inline int inv(u64 t, u64 c, Inv* o) {
    int n = 0;
    if (t > c) o[n++] = {t - c, 0, true};
    if (c > t) o[n++] = {c - t, 1, true};
    if (t + c <= L) o[n++] = {t + c, 1, false};
    if (c > 1) {
        if (t >= c && t % c == 0) o[n++] = {t / c, 2, true};
        if (t <= L / c) o[n++] = {t * c, 3, false};
        if (c > t && c % t == 0) o[n++] = {c / t, 3, true};
    }
    return n;
}
struct Set {   // bloom bitmap in front of an exact open-addressing table
    vector<u64> bm, k; int bb = 0, kb = 0; u64 mask = 0;
    static inline u64 h(u64 x) { return x * 0x9E3779B97F4A7C15ULL; }
    void init(size_t n, int bits) { bb = bits; bm.assign(1ULL << (bb - 6), 0); kb = 4; while ((1ULL << kb) < n * 3 / 2) kb++; mask = (1ULL << kb) - 1; k.assign(mask + 1, 0); }
    bool put(u64 x) { size_t i = h(x) >> (64 - kb); while (k[i]) { if (k[i] == x) return false; i = (i + 1) & mask; } k[i] = x; u64 b = h(x) >> (64 - bb); bm[b >> 6] |= 1ULL << (b & 63); return true; }
    inline bool maybe(u64 x) const { u64 b = h(x) >> (64 - bb); return bm[b >> 6] >> (b & 63) & 1; }
    inline void pre(u64 x) const { __builtin_prefetch(&bm[(h(x) >> (64 - bb)) >> 6]); }
    bool exact(u64 x) const { size_t i = h(x) >> (64 - kb); while (k[i]) { if (k[i] == x) return true; i = (i + 1) & mask; } return false; }
};
struct Ins { int op; u64 a, b, c; };
typedef vector<Ins> Tree;

int main(int argc, char** argv) {
    int minCone = 6, gain = 1, maxHits = 50, k6 = 1, k5 = 1, W6 = 55; double secs = 60; u64 only = 0; int verbose = 0;
    for (int i = 1; i < argc; i++) { string a = argv[i];
        if (a == "--min") minCone = atoi(argv[++i]); else if (a == "--gain") gain = atoi(argv[++i]); else if (a == "--hits") maxHits = atoi(argv[++i]);
        else if (a == "--secs") secs = atof(argv[++i]); else if (a == "--k6") k6 = atoi(argv[++i]); else if (a == "--k5") k5 = atoi(argv[++i]); else if (a == "--win") W6 = atoi(argv[++i]); else if (a == "--only") only = strtoull(argv[++i], 0, 10); else if (a == "--verbose") verbose = 1; }
    string tag, id;
    while (cin >> tag >> id) {
        int k, m, R, n; cin >> k; vector<u64> st(k); for (auto& x : st) cin >> x; cin >> m; vector<u64> tg(m); for (auto& x : tg) cin >> x; cin >> L >> R >> n;
        vector<u64> reg(256, 0); for (int i = 0; i < k; i++) reg[i] = st[i];
        unordered_map<u64, array<u64, 2>> der; vector<u64> order; set<u64> S(st.begin(), st.end()), T(tg.begin(), tg.end());
        for (int i = 0; i < n; i++) { char op; int a, b, d; cin >> op >> a >> b >> d; u64 x = reg[a], y = reg[b]; int o = op == '+' ? 0 : op == '-' ? 1 : op == '*' ? 2 : 3; u64 v = ap(o, x, y); reg[d] = v; if (!S.count(v) && !der.count(v)) { der[v] = {x, y}; order.push_back(v); } }
        unordered_map<u64, vector<u64>> users; for (u64 v : order) { users[der[v][0]].push_back(v); if (der[v][1] != der[v][0]) users[der[v][1]].push_back(v); }
        struct Job { u64 t; set<u64> X; }; vector<Job> jobs;
        for (u64 t : order) if (T.count(t) && (!only || only == t)) { set<u64> X = {t};
            for (int i = (int)order.size() - 1; i >= 0; i--) { u64 v = order[i]; if (X.count(v) || T.count(v)) continue; auto& u = users[v]; if (u.empty()) continue; bool all = true; for (u64 x : u) if (!X.count(x)) all = false; if (all) X.insert(v); }
            if ((int)X.size() >= minCone) jobs.push_back({t, X}); }
        if (jobs.empty()) continue;
        double t0 = now(); vector<u64> V(st.begin(), st.end()); V.insert(V.end(), order.begin(), order.end()); sort(V.begin(), V.end()); V.erase(unique(V.begin(), V.end()), V.end());
        auto level1 = [&](const vector<u64>& A) { vector<u64> C; for (u64 a : A) for (u64 b : A) for (int o = 0; o < 4; o++) { if (o != 1 && o != 3 && b < a) continue; u64 r = ap(o, a, b); if (r) C.push_back(r); }
            sort(C.begin(), C.end()); C.erase(unique(C.begin(), C.end()), C.end()); return C; };
        vector<u64> C1 = level1(V);
        Set s1, s2; (void)t0;
        if (verbose) cerr << id << " V " << V.size() << " C1 " << C1.size() << " jobs " << jobs.size() << "\n";
        for (auto& J : jobs) {
            u64 t = J.t; int cs = J.X.size(); set<u64> bad = J.X; for (u64 v : order) if (v != t && !bad.count(v)) if (bad.count(der[v][0]) || bad.count(der[v][1])) bad.insert(v);
            vector<u64> W; for (u64 v : V) if (!bad.count(v)) W.push_back(v);
            C1 = level1(W); s1.init(C1.size(), 24); for (u64 x : C1) s1.put(x);
            vector<u64> dInv(C1.size()), dSh(C1.size()), dLim(C1.size());   // c | y  <=>  rotr(y * inverse(odd part), shift) <= (2^64-1) / c
            for (size_t i = 0; i < C1.size(); i++) { u64 c = C1[i]; int z = __builtin_ctzll(c); u64 o = c >> z, x = o; for (int k = 0; k < 6; k++) x *= 2 - o * x; dInv[i] = x; dSh[i] = z; dLim[i] = ~0ULL / c; }
            vector<u64> C2; C2.reserve(1 << 24);
            for (u64 c : C1) { for (u64 v : W) for (int o = 0; o < 4; o++) { u64 r = ap(o, c, v); if (r) C2.push_back(r); if (o == 1 || o == 3) { r = ap(o, v, c); if (r) C2.push_back(r); } }
                if (C2.size() > (1u << 26)) { sort(C2.begin(), C2.end()); C2.erase(unique(C2.begin(), C2.end()), C2.end()); } }
            sort(C2.begin(), C2.end()); C2.erase(unique(C2.begin(), C2.end()), C2.end());
            s2.init(C2.size(), 28); for (u64 x : C2) s2.put(x);
            ll tries = 0; set<u64> Wset(W.begin(), W.end()); int hits = 0; ll look = 0; double tj = now(); int kmax = cs - gain;
            auto out = [&](Tree tr) { set<u64> seen; Tree u; for (auto& x : tr) if (!Wset.count(x.c) && seen.insert(x.c).second) u.push_back(x); if ((int)u.size() > kmax) return;
                cout << "C " << id << " " << t << " " << u.size() << " " << cs << "\nX"; for (u64 x : J.X) cout << " " << x; cout << "\n"; for (auto& x : u) cout << "I " << OPC[x.op] << " " << x.a << " " << x.b << " " << x.c << "\n"; cout.flush(); hits++; };
            auto mk = [&](const Inv& q, u64 c, u64 r) { return q.cFirst ? Ins{q.op, c, q.y, r} : Ins{q.op, q.y, c, r}; };
            auto rec1 = [&](u64 x, Tree& tr) { if (Wset.count(x)) return true; Inv q[6]; for (u64 v : W) { int nq = inv(x, v, q); for (int i = 0; i < nq; i++) if (Wset.count(q[i].y)) { tr.push_back(mk(q[i], v, x)); return true; } } return false; };
            auto rec2 = [&](u64 x, Tree& tr) { if (rec1(x, tr)) return true; Inv q[6]; for (u64 v : W) { int nq = inv(x, v, q); for (int i = 0; i < nq; i++) if (s1.maybe(q[i].y) && s1.exact(q[i].y)) { Tree z; if (rec1(q[i].y, z)) { for (auto& y : z) tr.push_back(y); tr.push_back(mk(q[i], v, x)); return true; } } } return false; };
            // t = (z op c') op c with z in C2
            auto tryHit = [&](u64 c, const Inv& q1, u64 c2, const Inv& q2) { if (!s2.exact(q2.y)) return; tries++; Tree tr; if (!rec1(c, tr) || !rec1(c2, tr) || !rec2(q2.y, tr)) return; tr.push_back(mk(q2, c2, q1.y)); tr.push_back(mk(q1, c, t)); out(tr); };
            struct Pend { u64 c, c2; Inv q1, q2; }; static Pend buf[256]; int bp = 0; memset((void*)buf, 0, sizeof buf);
            auto probe = [&](u64 c, const Inv& q1, u64 c2, const Inv& q2) { Pend& p = buf[bp]; if (p.q2.y && s2.maybe(p.q2.y)) tryHit(p.c, p.q1, p.c2, p.q2); s2.pre(q2.y); p = {c, c2, q1, q2}; bp = (bp + 1) & 255; look++; };
            auto flush = [&] { for (auto& p : buf) { if (p.q2.y && s2.maybe(p.q2.y)) tryHit(p.c, p.q1, p.c2, p.q2); p.q2.y = 0; } };
            Inv q[6], r[6];
            if (kmax >= 4) for (u64 v : W) { int a = inv(t, v, q); for (int i = 0; i < a; i++) for (u64 w : W) { int b = inv(q[i].y, w, r); for (int j = 0; j < b; j++) probe(v, q[i], w, r[j]); } }
            flush(); int h4 = hits;
            if (k5 && kmax >= 5) {
                for (u64 x : C2) { int a = inv(t, x, q); for (int i = 0; i < a; i++) { look++; if (s2.maybe(q[i].y) && s2.exact(q[i].y)) { Tree tr; if (rec2(x, tr) && rec2(q[i].y, tr)) { tr.push_back(mk(q[i], x, t)); out(tr); } } } if (hits >= maxHits) break; }
                int h22 = hits;
                for (u64 v : W) { int a = inv(t, v, q); for (int i = 0; i < a; i++) for (u64 c : C1) { int b = inv(q[i].y, c, r); for (int j = 0; j < b; j++) probe(v, q[i], c, r[j]); } if (hits >= maxHits) break; }
                flush(); if (verbose) cerr << "  " << id << " t " << 64 - __builtin_clzll(t) << "b cone " << cs << " k4 " << h4 << " c2c2 " << h22 - h4 << " chain5 " << hits - h22 << " look " << look << " " << now() - tj << "s";
            }
            if (k6 && kmax >= 6) {
                // Hits spread evenly over the scales of z, while probes pile up at the largest ones: only z = |y - c| < 2^W is tried
                // (keeps ~W/log2(L) of the additive hits for ~1/1000 of the probes). Quotients z = y / c use exact-division tests.
                int h5 = hits; double ts = now(); const u64 win1 = 1ULL << W6, win2 = 1ULL << (W6 - 3); double tA, tB; auto up = [&] { return hits >= maxHits || now() - ts > secs; };
                auto near = [&](const vector<u64>& A, u64 win, u64 y, u64 c, const Inv& q1, auto&& f) {
                    for (auto it = lower_bound(A.begin(), A.end(), y > win ? y - win : 1); it != A.end() && *it < y + win; ++it) if (*it != y) f(c, q1, *it, y > *it ? Inv{y - *it, 0, true} : Inv{*it - y, 1, true}); };
                auto prods = [&](u64 y, u64 c, const Inv& q1) { for (u64 d : C1) { if (d > L / y) break; if (d > 1) probe(c, q1, d, Inv{y * d, 3, false}); } };
                auto quots = [&](u64 y, u64 c, const Inv& q1) {
                    size_t n = upper_bound(C1.begin(), C1.end(), y) - C1.begin(), i = 0;
#ifdef __AVX512DQ__
                    const __m512i Y = _mm512_set1_epi64(y);
                    for (; i + 8 <= n; i += 8) { __m512i z = _mm512_rorv_epi64(_mm512_mullo_epi64(Y, _mm512_loadu_si512(&dInv[i])), _mm512_loadu_si512(&dSh[i]));
                        __mmask8 k = _mm512_cmple_epu64_mask(z, _mm512_loadu_si512(&dLim[i])); if (!k) continue; u64 o[8]; _mm512_storeu_si512(o, z);
                        for (; k; k &= k - 1) { int b = __builtin_ctz(k); if (C1[i + b] > 1) probe(c, q1, C1[i + b], Inv{o[b], 2, true}); } }
#endif
                    for (; i < n; i++) { u64 z = y * dInv[i]; z = z >> dSh[i] | (dSh[i] ? z << (64 - dSh[i]) : 0); if (z <= dLim[i] && C1[i] > 1) probe(c, q1, C1[i], Inv{z, 2, true}); } };
                // (C2 op C1) op C1
                for (size_t x = 0; x < C1.size() && !up(); x++) { u64 c = C1[x]; int a = inv(t, c, q); for (int i = 0; i < a; i++) { u64 y = q[i].y; if (!y) continue; near(C1, win1, y, c, q[i], probe); prods(y, c, q[i]); quots(y, c, q[i]); } }
                flush(); int hA = hits; tA = now();
                // (C2 op C2) op V
                for (u64 v : W) { if (up()) break; int a = inv(t, v, q); for (int i = 0; i < a; i++) { u64 y = q[i].y; if (!y) continue; near(C2, win2, y, v, q[i], [&](u64 c, const Inv& q1, u64 x, const Inv& q2) { look++; if (!s2.maybe(q2.y) || !s2.exact(q2.y)) return; Tree tr; if (rec1(c, tr) && rec2(x, tr) && rec2(q2.y, tr)) { tr.push_back(mk(q2, x, q1.y)); tr.push_back(mk(q1, c, t)); out(tr); } }); } }
                int hB = hits; tB = now();
                // ((C2 op C1) op V) op V
                for (u64 v : W) { if (up()) break; int a = inv(t, v, q); for (int i = 0; i < a; i++) for (u64 w : W) { Inv r1[6]; int b = inv(q[i].y, w, r1); for (int j = 0; j < b; j++) { u64 y = r1[j].y; if (!y) continue; Inv q0 = q[i], q1 = r1[j];
                    near(C1, win1, y, w, q1, [&](u64, const Inv&, u64 d, const Inv& q2) { look++; if (!s2.maybe(q2.y) || !s2.exact(q2.y)) return; Tree tr; if (rec1(d, tr) && rec2(q2.y, tr)) { tr.push_back(mk(q2, d, y)); tr.push_back(mk(q1, w, q0.y)); tr.push_back(mk(q0, v, t)); out(tr); } }); } } }
                if (verbose) cerr << " | k6: c1c1 " << hA - h5 << " c2c2v " << hB - hA << " c1vv " << hits - hB << " look " << look << " tries " << tries << " in " << tA - ts << "+" << tB - tA << "+" << now() - tB << "s"; }
            if (verbose) cerr << "\n";
        }
    }
}
