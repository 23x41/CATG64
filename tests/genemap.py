"""The levels helix makes of a gene, as examples/apps/games/genemap.inc does, once more in Python."""


def reading(s, level):
    if level == 2: return s[::-1].translate(str.maketrans("ACGT", "TGCA"))
    return s[len(s) // 2:] + s[:len(s) // 2] if level == 3 else s


def build(s, level):
    """DNA -> the rows of the map"""
    s = reading(s, level); L = len(s); n = 3 + sum(L > k for k in (500, 1500, 5000, 20000)); at = lambda i: s[i % L]
    part = lambda i, k: "".join(at(i + j) for j in range(k)); gc = lambda t: sum(c in "GC" for c in t); room = lambda r: r * L // (n * n)
    def step(r, d):
        x, y = r % n + (0, 1, 0, -1)[d], r // n + (-1, 0, 1, 0)[d]
        return y * n + x if 0 <= x < n and 0 <= y < n else None
    deep, dug, order, cur, i = {0: 1}, {}, [0], 0, 0
    while True:
        d = "TCAG".index(at(i)); i += 1
        new = next((q for k in range(4) if (q := step(cur, (d + k) % 4)) is not None and q not in deep), None)
        if new is not None: dug[new] = cur; deep[new] = deep[cur] + 1; order.append(new); cur = new
        elif cur == 0: break
        else: cur = dug[cur]
    end = max(range(n * n), key=lambda r: (deep[r], -r)); w = 4 * n + 1
    look = ["#%&"[(g > 26) + (g > 35)] for g in (gc(part(room(r), 64)) for r in range(n * n))]
    m = [[look[min(y // 4, n - 1) * n + min(x // 4, n - 1)] for x in range(w)] for y in range(w)]
    mid = lambda r: (r % n * 4 + 2, r // n * 4 + 2)
    for r in range(n * n):
        cx, cy = mid(r)
        for y in range(-1, 2):
            for x in range(-1, 2): m[cy + y][cx + x] = "."
        for d in (1, 2):
            q = step(r, d)
            if q is None: continue
            t = part((r * 2 + d - 1) * L // (2 * n * n), 24)
            if dug.get(r) != q and dug.get(q) != r and (end in (r, q) or gc(t) >= 8): continue
            c = "N" if end in (r, q) else "D" if any(t[k:k + 3] in ("TAA", "TAG", "TGA") for k in range(22)) else "."
            m[cy + 2 * (d == 2)][cx + 2 * (d == 1)] = c
    things = 5
    def put(x, y, c, count=True):
        nonlocal things
        if count:
            if things >= 64: return
            things += 1
        m[y][x] = c
    put(*mid(0), ">" if order[1] == 1 else "v", False); put(*mid(end), "X", False)
    for j, r in enumerate(q for q in order[1:] if q != end):
        cx, cy = mid(r); i = room(r); a, b, c = ("TCAG".index(at(i + k)) for k in range(3))
        for k in range(4):
            if (k + 1) * (len(order) - 2) // 5 == j: put(cx, cy, "ACGT"[k], False); break
        dx, dy = b % 2 * 2 - 1, b // 2 * 2 - 1
        if a: put(cx + dx, cy + dy, str(a))
        if j % 3 == 2: put(cx - dx, cy - dy, "a")
        elif j % 3 == 0 and j and c % 2: put(cx - dx, cy - dy, "h")
    return ["".join(r) for r in m]
