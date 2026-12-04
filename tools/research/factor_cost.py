# Pilot: per-target cheapest form t = X*Y (+/-) c found by factoring t -/+ c, with exact costs of X, Y
# from the program's small-value pool B (cost 0), C1 = B op B (1), C2 = B op C1 (2), 3 via C1 op C1 / B op C2.
import sys, collections, time
sys.path.insert(0, '.'); sys.path.insert(0, 'tools/research')
from sympy import divisors
from elf.sim import load_puzzles, load_submission
from mcm_split import values
def ops(a, b, lim):
    out = [a + b, a * b]
    if a > b: out.append(a - b)
    if b > a: out.append(b - a)
    if b > 1 and a % b == 0: out.append(a // b)
    if a > 1 and b % a == 0: out.append(b // a)
    return [x for x in out if 0 < x <= lim]
def inv(t, x, lim):
    out = []
    if t > x: out.append(t - x)
    if x > t: out.append(x - t)
    if t + x <= lim: out.append(t + x)
    if x > 1 and t % x == 0: out.append(t // x)
    if t > 0 and x % t == 0: out.append(x // t)
    if t * x <= lim: out.append(t * x)
    return out
def main():
  P = load_puzzles('data/puzzles.csv'); S = load_submission('work/best.csv')
  for k in sys.argv[1:]:
      t0 = time.time(); p = P[k]; lim = p['limit']; V = values(p, S[k]); T = sorted(set(p['targets']) - set(p['start']))
      Bbits = 20
      B = sorted({v for *_, v in V if v < 2**Bbits} | set(p['start']))
      Bs = set(B)
      C1 = set()
      for a in B:
          for b in B: C1.update(ops(a, b, lim))
      C1 -= Bs
      C2 = set()
      for a in B:
          for b in C1: C2.update(ops(a, b, lim))
      C2 -= C1 | Bs
      C1l = list(C1)
      memo = {}
      def cost(v):
          if v in memo: return memo[v]
          c = 0 if v in Bs else 1 if v in C1 else 2 if v in C2 else None
          if c is None:
              c = 5
              for x in B:
                  if any(y in C2 for y in inv(v, x, lim)): c = 3; break
              if c > 3:
                  for x in C1l:
                      if any(y in C1 for y in inv(v, x, lim)): c = 3; break
              if c > 3:
                  for x in C1l:
                      if any(y in C2 for y in inv(v, x, lim)): c = 4; break
          memo[v] = c; return c
      nB = sum(1 for v in B if v not in p['start'])
      def fast(v):
          return 0 if v in Bs else 1 if v in C1 else 2 if v in C2 else 3
      best_forms = []; allforms = []
      for t in T:
          cands = []
          for c in [0] + B:
              for n, sgn in ((t - c, '+'), (t + c, '-')):
                  if n <= 1 or (c == 0 and sgn == '-'): continue
                  for x in divisors(n):
                      y = n // x
                      if x > y or x < 2: continue
                      lb = fast(x) + fast(y) + 1 + (1 if c else 0)
                      cands.append((lb, x, y, c, sgn))
          cands.sort()
          ex = [(cost(x), cost(y), x, y, c, sgn) for lb, x, y, c, sgn in cands[:300]]
          allforms.append(ex)
          best_forms.append((min(a + b + 1 + (1 if c else 0) for a, b, x, y, c, sgn in ex),))
      built = set(); left = set(range(len(T))); gtot = nB
      while left:
          bm = None
          for i in left:
              for a, b, x, y, c, sgn in allforms[i]:
                  m = (0 if x in built else a) + (0 if y in built else b) + 1 + (1 if c else 0)
                  if bm is None or m < bm[0]: bm = (m, i, x, y)
          gtot += bm[0]; left.discard(bm[1]); built.update((bm[2], bm[3]))
      print('greedy with sharing', gtot)
      tot = nB + sum(b[0] for b in best_forms)
      hist = collections.Counter(b[0] for b in best_forms)
      print(k, 'best', len(S[k]), '| pool B(<2^%d)' % Bbits, nB, 'ops, C1', len(C1), 'C2', len(C2), '| per-target min cost hist', sorted(hist.items()),
            '| estimate (no sharing)', tot, f'{time.time()-t0:.0f}s', flush=True)

if __name__ == '__main__':
    main()
