"""A model of the handlers of nested scopes, for design/handler-order.md,
section 6. It looks for a notification of a handler that has already run, for
each rule of the order: `python3 design/handler-order/model.py 20000`.

A scope is ("scope", id, handlers, items, defers); a handler has a body of items.
An item is ("step", [handler], hook items) or ("group", scope, hook items).
A handler is (scope id, index). A hook of a step or a group runs after it."""
import collections, itertools, random, sys

class Gen:
    def __init__(self, rnd, rule): self.r, self.n, self.rule = rnd, 0, rule
    def scope(self, depth, outer, inside, defers):
        """outer: visible handlers; inside: the handlers whose body this stands in"""
        self.n += 1; sid = self.n
        own = [(sid, i) for i in range(self.r.choice([0, 1, 2, 2, 3]))]
        seen = outer + own
        items = self.items(depth, seen, inside)
        bodies = {h: self.items(depth - 1, seen, inside + [h]) for h in own}
        return ("scope", sid, own, items, bodies, defers)
    def may(self, h, inside):
        """a notify inside the bodies `inside` can name h"""
        for x in inside:
            if x[0] == h[0]:
                if self.rule == "forward" and h[1] <= x[1]: return False
                if h == x: return False
        return True
    def items(self, depth, seen, inside):
        out = []
        for _ in range(self.r.choice([0, 1, 1, 2, 3])):
            names = [h for h in seen if self.may(h, inside) and self.r.random() < 0.4]
            self.r.shuffle(names)
            hook = self.items(depth - 1, seen, inside) if depth > 0 and self.r.random() < 0.25 else []
            if depth > 0 and self.r.random() < 0.45:
                out.append(("group", self.scope(depth - 1, seen, inside, self.r.random() < 0.5), hook))
            else: out.append(("step", names, hook, self.r.random() < 0.8))
        return out

def edges(scope, acc):
    """x -> y: something in the body of x notifies y, both of one scope"""
    def walk(items, inside):
        for it in items:
            if it[0] == "step":
                for h in it[1]:
                    for x in inside:
                        if x[0] == h[0]: acc[x].add(h)
                walk(it[2], inside)
            else:
                s = it[1]; walk(s[3], inside)
                for h, b in s[4].items(): walk(b, inside + [h])
                walk(it[2], inside)
    walk(scope[3], [])
    for h, b in scope[4].items(): walk(b, [h])
    return acc

def cyclic(e):
    state = {}
    def visit(x):
        state[x] = 1
        for y in e.get(x, ()):
            if state.get(y) == 1 or (y not in state and visit(y)): return True
        state[x] = 2; return False
    return any(x not in state and visit(x) for x in list(e))

def kahn(own, e):
    left, out = list(own), []
    while left:
        x = next(h for h in left if not any(h in e.get(y, ()) for y in left))
        out.append(x); left.remove(x)
    return out
def pulled(own, e):
    out = []
    def put(h):
        if h in out: return
        for y in own:
            if h in e.get(y, ()): put(y)
        out.append(h)
    for h in own: put(h)
    return out

def simulate(root, order, ranks):
    late, trace = [], []
    info = {}
    class S: pass
    def new(scope):
        s = S(); s.sid, s.own, s.bodies = scope[1], scope[2], scope[4]
        s.queue, s.notified, s.ran, s.home = [], set(), set(), None
        info[s.sid] = s; return s
    def insert(runner, h):
        """places h in the queue of the scope that runs it"""
        q = runner.queue
        if order == "first": q.append(h); return
        s = info[h[0]]
        if s is runner:
            at = next((i for i, x in enumerate(q) if info[x[0]] is runner and ranks[h[0]].index(x) > ranks[h[0]].index(h)), len(q)); q.insert(at, h); return
        near = [i for i, x in enumerate(q) if x[0] == h[0] or h[0] in given_through.get(x[0], ())]
        before = [i for i in near if q[i][0] != h[0] or ranks[h[0]].index(q[i]) < ranks[h[0]].index(h)]
        if before: q.insert(before[-1] + 1, h)
        elif near: q.insert(near[0], h)
        else: q.insert(next((i for i, x in enumerate(q) if info[x[0]] is runner), len(q)), h)
    given_through = collections.defaultdict(list)
    def notify(h):
        s = info[h[0]]
        if h in s.ran: late.append(h); return
        if h in s.notified: return
        s.notified.add(h); runner = s
        while runner.home is not None: runner = runner.home
        insert(runner, h)
    def items(list_, scope):
        for it in list_:
            if it[0] == "step":
                if it[3]:
                    for h in it[1]: notify(h)
                items(it[2], scope)
            else:
                run(it[1], scope); 
                hookscope(it[2])
    def hookscope(list_):
        s = S(); s.sid = object(); s.own, s.bodies, s.queue, s.notified, s.ran, s.home = [], {}, [], set(), set(), None
        items(list_, s); drain(s)
    def drain(s):
        done = set()
        while True:
            h = next((x for x in s.queue if x not in done), None)
            if h is None: return
            done.add(h); info[h[0]].ran.add(h); trace.append(h)
            body = S(); body.sid = object(); body.own, body.bodies, body.queue, body.notified, body.ran, body.home = [], {}, [], set(), set(), None
            items(info[h[0]].bodies[h], body); drain(body)
    def run(scope, around):
        s = new(scope); items(scope[3], s)
        if scope[5] and around is not None:
            s.home = around
            for h in s.queue:
                given_through[h[0]].append(s.sid)
                q = around.queue
                if order == "first": q.append(h)
                else: q.insert(next((i for i, x in enumerate(q) if x[0] == around.sid), len(q)), h)
        else: drain(s)
    run(root, None)
    assert len(trace) == len(set(trace)), "twice"
    return late, trace

if __name__ == "__main__":
    count = int(sys.argv[1]); c = collections.Counter(); example = {}
    for seed in range(count):
        for rule in ("free", "forward"):
            g = Gen(random.Random(seed), rule); root = g.scope(3, [], [], False)
            e = edges(root, collections.defaultdict(set))
            def visit(s):
                yield s
                for it in all_items(s):
                    if it[0] == "group": yield from visit(it[1])
            def all_items(s):
                todo = list(s[3]) + [i for b in s[4].values() for i in b]
                while todo:
                    it = todo.pop(); yield it; todo += it[2]
            if cyclic(e): c[rule, "cycle"] += 1; assert rule == "free"; continue
            c[rule, "programs"] += 1
            scopes = list(visit(root))
            if rule == "forward":
                l, t = simulate(root, "text", {s[1]: list(s[2]) for s in scopes})
                c["forward", "late"] += bool(l); c["forward", "handlers run"] += len(t); c["forward", "programs that run one"] += bool(t)
                if l: example.setdefault("forward", seed)
                continue
            text = {s[1]: list(s[2]) for s in scopes}; k = {s[1]: kahn(s[2], e) for s in scopes}; p = {s[1]: pulled(s[2], e) for s in scopes}
            l, _ = simulate(root, "first", text); c["today", "late"] += bool(l)
            l, _ = simulate(root, "text", text); c["text without the ban", "late"] += bool(l)
            for name, r in (("kahn", k), ("pulled", p)):
                l, _ = simulate(root, "text", r); c[name, "late"] += bool(l)
                if l: example.setdefault(name, seed)
            c["the two sorts differ"] += k != p; c["a sort differs from the text"] += p != text
    for x in sorted(c.items(), key=str): print(x)
    print(example)
