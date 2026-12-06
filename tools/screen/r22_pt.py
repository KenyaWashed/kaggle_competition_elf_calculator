# R22: parallel tempering (replica exchange) over triwalk states.
# K replicas at temperatures T_k walk from their own current program; after each short leg a replica moves to its
# most recent dumped state (cost <= its start + slack_k), then neighbours swap with the Metropolis replica-exchange
# rule. Unlike restarts/kicks (R18), hot replicas keep their position and hand good regions down to cold ones.
import sys, math, random, subprocess; sys.path.insert(0, 'tools/screen')
from common import *
TS = [0.25, 0.35, 0.5, 0.7, 1.0, 1.4]; SL = [0, 1, 2, 3, 5, 8]
def leg(p, prog, T, sl, secs, seed):
    o = subprocess.run(['bin/triwalk_dump', '--time', str(secs), '--seed', str(seed), '--T', str(T), '--reset', '1000000',
                        '--dump', str(sl), '400'], input=encode(p['id'], p, prog), capture_output=True, text=True).stdout
    st = [[int(x) for x in l.split()[3:]] for l in o.splitlines() if l.startswith('S ')]
    return parseR(o), st
def main(k, rounds, secs):
    from concurrent.futures import ThreadPoolExecutor
    p = P[k]; best = S[k]; rep = [S[k]] * len(TS); rnd = random.Random(1); n0 = len(best)
    with ThreadPoolExecutor(len(TS)) as ex:
        for r in range(rounds):
            res = list(ex.map(lambda i: leg(p, rep[i], TS[i], SL[i], secs, rnd.randrange(1, 10**9)), range(len(TS))))
            for i, (pr, st) in enumerate(res):
                if pr and check(p, pr)[0] and len(pr) < len(best):
                    best = pr; write_submission(f'work/r22_{k}.csv', {k: pr}, [k]); print('  GAIN', k, n0, '->', len(pr), flush=True)
                for vals in reversed(st[-5:]):
                    d = derive(p, vals); q = fit(p, d) if d else None
                    if q: rep[i] = q; break
            for i in range(len(TS) - 1):
                a, b = len(rep[i]), len(rep[i + 1]); x = (1 / TS[i] - 1 / TS[i + 1]) * (a - b)
                if x >= 0 or rnd.random() < math.exp(x): rep[i], rep[i + 1] = rep[i + 1], rep[i]
            print(k, 'round', r, 'best', len(best), 'replicas', [len(q) for q in rep], flush=True)
    return len(best)
if __name__ == '__main__':
    rounds, secs = int(sys.argv[1]), float(sys.argv[2])
    for k in sys.argv[3:]: print(k, n := len(S[k]), '->', main(k, rounds, secs), flush=True)
