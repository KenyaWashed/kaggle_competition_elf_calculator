def one(y, W, Ws, lim):
    for a in Ws:
        if y - a in W and y - a > 0: return ('+', a, y - a)
        if y + a in W: return ('-', y + a, a)
        if a > 1 and y % a == 0 and y // a in W: return ('*', a, y // a)
        if a * y <= lim:
            for r in range(min(a, 64)):
                if a * y + r in W: return ('/', a * y + r, a)
    return None
