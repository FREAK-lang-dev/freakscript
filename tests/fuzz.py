#!/usr/bin/env python3
"""Differential fuzzer: runs random scripts under two fks binaries and
compares output, error text and exit code.

usage: tests/fuzz.py REFERENCE_FKS NEW_FKS [count] [first_seed] [keep_dir]

Use it when changing the VM or the compiler: the reference is a build from
before the change. The scripts are mostly well typed, with a small share of
wrong types, bad indexes, overflows and unknown names, so that the error
paths and their line numbers are compared too. `--gen SEED` prints one script.
"""
import os
import random
import resource
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

PRELUDE = '''shape P { x: int, y: int }
impl P {
    task sum(self) => self.x + self.y
    task bump(self, d) { self.x += d
        give back self.x }
    task make(a, b) => P { x: a, y: b }
}
shape Q { y: int, x: int, tag }
impl Q {
    task sum(self) => self.x * 2 - self.y
    task bump(self, d) { self.y = self.y - d
        give back self }
}
shape V { a: num, b: num }
impl Add for V { task add(self, o) => V { a: self.a + o.a, b: self.b + o.b } }
impl Eq for V { task equals(self, o) => self.a == o.a }
impl Ord for V { task compare(self, o) => if self.a < o.a { 0 - 1 } else if self.a == o.a { 0 } else { 1 } }
impl Neg for V { task neg(self) => V { a: 0.0 - self.a, b: self.b } }
impl Index for V { task index(self, i) => if i == 0 { self.a } else { self.b } }
variant K {
    One { n: int }
    Two
}
'''
INTS = [0, 1, 2, 3, 5, 7, -1, -4, 10, 100, 16383, 16384, -16384, -16385, 65535, 1 << 31, (1 << 62), 9223372036854775807]


class Gen:
    def __init__(self, seed):
        self.r = random.Random(seed)
        self.out = []
        self.ind = 0
        self.n = 0
        self.scopes = [[]]   # (name, type, mutable)
        self.tasks = []      # (name, param types, result type)
        self.loop = 0
        self.intask = None
        self.bad = self.r.choice([0.0, 0.0, 0.01, 0.04])

    def emit(self, s):
        self.out.append('    ' * self.ind + s)

    def fresh(self, p='v'):
        self.n += 1
        return p + str(self.n)

    def vars(self, t, mut=False):
        return [n for s in self.scopes for (n, ty, m) in s if ty == t and (m or not mut)]

    def ty(self):
        return self.r.choice(['int'] * 6 + ['num'] * 3 + ['bool', 'word', 'word', 'list', 'list', 'map', 'P', 'Q', 'V', 'P', 'words', 'fn', 'tuple'])

    def lit(self, t):
        r = self.r
        if t == 'int':
            v = r.choice(INTS if self.bad else INTS[:-3]) if r.random() < 0.1 else r.randint(-9, 20)
            return str(v) if v >= 0 else '(0 - %d)' % -v
        if t == 'num':
            return '%s' % r.choice(['0.0', '1.5', '2.0', '0.25', '3.75', '10.0', '1000000.5', '0.1'])
        if t == 'bool':
            return r.choice(['true', 'false'])
        if t == 'word':
            return '"%s"' % r.choice(['', 'a', 'b', 'zz', 'hé', 'key', 'x y'])
        if t == 'fn':
            p = self.fresh('p')
            self.scopes.append([(p, 'int', False)])
            e = self.expr('int', 1)
            self.scopes.pop()
            return '|%s| %s' % (p, e)
        return None

    def expr(self, t, d=2):
        r = self.r
        if r.random() < self.bad:
            t = self.ty()
            if r.random() < 0.05:
                return 'ghost%d' % r.randint(0, 3)
        vs = self.vars(t)
        if vs and r.random() < (0.45 if d > 0 else 0.75):
            return r.choice(vs)
        if d <= 0:
            if self.lit(t) is not None and t != 'fn':
                return self.lit(t)
        e = lambda ty: self.expr(ty, d - 1)
        c = r.random()
        fns = [f for f in self.tasks if f[2] == t]
        if fns and d > 0 and c < 0.12:
            f = r.choice(fns)
            return '%s(%s)' % (f[0], ', '.join(e(p) for p in f[1]))
        if t == 'int':
            if c < 0.2:
                return self.lit('int')
            return r.choice([
                lambda: '(%s + %s)' % (e('int'), e('int')),
                lambda: '(%s - %s)' % (e('int'), e('int')),
                lambda: '(%s * %s %% 997)' % (e('int'), e('int')),
                lambda: '(%s %% %s)' % (e('int'), self.lit('int') if self.bad else r.randint(1, 9)),
                lambda: '(%s + %s)' % (e('int'), self.lit('int')),
                lambda: self.index(e('int')),
                lambda: self.index(str(r.randint(0, 2))),
                lambda: '%s.length()' % e(r.choice(['list', 'word', 'map', 'words'])),
                lambda: '%s.%s' % (e(r.choice(['P', 'Q'])), r.choice('xy')),
                lambda: '%s.sum()' % e(r.choice(['P', 'Q', 'list'])),
                lambda: '%s.bump(%s)' % (e('P'), e('int')),
                lambda: '(-%s)' % e('int'),
                lambda: '(if %s { %s } else { %s })' % (e('bool'), e('int'), e('int')),
                lambda: '(%s.get(%s) or else %s)' % (e('map'), e('word'), e('int')),
                lambda: '%s(%s)' % (r.choice(self.vars('fn') or ['P::make(1, 2).bump']), e('int')),
                lambda: '%s.%d' % (e('tuple'), r.randint(0, 1)),
                lambda: '%s.reduce(%s, |a, b| a + b)' % (e('list'), e('int')),
            ])()
        if t == 'num':
            return r.choice([
                lambda: self.lit('num'),
                lambda: '(%s %s %s)' % (e('num'), r.choice('+-*/'), e('num')),
                lambda: '(%s %s %s)' % (e('num'), r.choice('+-*/'), e('int')),
                lambda: '(%s %s %s)' % (e('int'), r.choice('+-*'), e('num')),
                lambda: '%s.%s' % (e('V'), r.choice('ab')),
                lambda: '%s[%s]' % (e('V'), e('int')),
                lambda: '(%s * %s).abs()' % (e('num'), e('num')),
                lambda: '(-%s)' % e('num'),
            ])()
        if t == 'bool':
            k = r.choice(['int', 'int', 'int', 'num', 'word', 'list', 'P', 'V'])
            op = r.choice(['==', '!=', '<', '<=', '>', '>='] if k in ('int', 'num', 'word', 'V') else ['==', '!='])
            return r.choice([
                lambda: self.lit('bool'),
                lambda: '(%s %s %s)' % (e(k), op, e(k)),
                lambda: '(%s %s %s)' % (e(k), op, e(k)),
                lambda: '(%s %s %s)' % (e('int'), op if k != 'list' else '<', e('num')),
                lambda: '(%s and %s)' % (e('bool'), e('bool')),
                lambda: '(%s or %s)' % (e('bool'), e('bool')),
                lambda: '(not %s)' % e('bool'),
                lambda: '%s.contains(%s)' % (e('list'), e('int')),
                lambda: '%s.has(%s)' % (e('map'), e('word')),
            ])()
        if t == 'word':
            return r.choice([
                lambda: self.lit('word'),
                lambda: '(%s + %s)' % (e('word'), e('word')),
                lambda: self.interp(d),
                lambda: self.interp(d),
                lambda: '%s.to_upper()' % e('word'),
                lambda: '%s[%s]' % (e('words'), e('int') if self.bad else 0),
                lambda: '%s.join(%s)' % (e(r.choice(['words', 'list'])), e('word')),
                lambda: 'type_of(%s)' % e(self.ty()),
            ])()
        if t == 'list':
            return r.choice([
                lambda: '[%s]' % ', '.join(e('int') for _ in range(r.randint(0, 4))),
                lambda: '[%s, %s, %s]' % (e('int'), e('int'), e('int')),
                lambda: '%s.map(%s)' % (e('list'), self.lit('fn')),
                lambda: '%s.reversed()' % e('list'),
                lambda: '%s.slice(0, %d)' % (e('list'), r.randint(0, 2)),
                lambda: '%s.filter(|q| q %s %s)' % (e('list'), r.choice(['<', '>', '==']), self.lit('int')),
            ])()
        if t == 'words':
            return '[%s]' % ', '.join(e('word') for _ in range(r.randint(1, 3)))
        if t == 'map':
            return '({%s})' % ', '.join('"%s": %s' % (k, e('int')) for k in r.sample(['a', 'b', 'key', 'zz'], r.randint(1, 3)))
        if t == 'tuple':
            return '(%s, %s)' % (e('int'), e('int'))
        if t == 'P':
            return r.choice([
                lambda: '(P { x: %s, y: %s })' % (e('int'), e('int')),
                lambda: '(P { y: %s, x: %s })' % (e('int'), e('int')),
                lambda: 'P::make(%s, %s)' % (e('int'), e('int')),
            ])()
        if t == 'Q':
            return r.choice([
                lambda: '(Q { tag: %s, x: %s, y: %s })' % (e(self.ty()), e('int'), e('int')),
                lambda: '%s.bump(%s)' % (e('Q'), e('int')),
            ])() if d > 0 else '(Q { y: 1, x: 2, tag: nobody })'
        if t == 'V':
            return r.choice([
                lambda: '(V { a: %s, b: %s })' % (e('num'), e('num')),
                lambda: '(%s + %s)' % (e('V'), e('V')),
                lambda: '(-%s)' % e('V'),
            ])() if d > 0 else '(V { a: 1.0, b: 2.0 })'
        return self.lit(t)

    def index(self, i):
        vs = self.vars('list')
        if self.bad or not vs:
            return '%s[%s]' % (self.expr('list', 1) if self.bad else '[4, 5, 6]', i if self.bad else self.r.randint(0, 2))
        v = self.r.choice(vs)
        n = self.r.randint(0, 2)
        ints = self.vars('int')
        if ints and self.r.random() < .5:
            i = self.r.choice(ints)
            return '(if %s >= 0 and %s < %s.length() { %s[%s] } else { %d })' % (i, i, v, v, i, n)
        return '(if %s.length() > %d { %s[%d] } else { 0 })' % (v, n, v, n)

    def interp(self, d):
        names = [n for s in self.scopes for (n, ty, m) in s if ty != 'fn'] or ['1']
        return '"<%s>"' % ' '.join('{%s}' % self.r.choice(names) for _ in range(self.r.randint(1, 3)))

    def block(self, n, extra=()):
        self.ind += 1
        self.scopes.append(list(extra))
        for _ in range(n):
            self.stmt()
        self.scopes.pop()
        self.ind -= 1

    def stmt(self):
        r = self.r
        deep = self.ind >= 4
        k = r.choice(['pilot'] * 4 + ['set'] * 6 + ['say'] * 3 + ['mut'] * 3 + (['if'] * 3 + ['for'] * 3 + ['while', 'when', 'repeat', 'task', 'until', 'cfor'] if not deep else []) + (['ctl'] if self.loop else []) + (['ret'] if self.intask else []))
        if k == 'pilot':
            t = self.ty()
            e = self.expr(t)
            n = self.fresh()
            ann = ': %s' % t if t in ('int', 'num', 'P', 'V', 'word') and r.random() < 0.3 else ''
            self.emit('pilot %s%s%s = %s' % ('mut ' if r.random() < .5 else '', n, ann, e))
            self.scopes[-1].append((n, t, True))
        elif k == 'set':
            t = self.r.choice(['int', 'int', 'int', 'num', 'word', 'bool', 'list', 'P', 'V'])
            vs = self.vars(t, True)
            if not vs:
                return self.emit('say %s' % self.expr(t))
            v = r.choice(vs)
            if t in ('int', 'num') and r.random() < 0.6:
                self.emit('%s %s %s' % (v, r.choice(['+=', '-=', '*='] if t == 'int' else ['+=', '-=', '*=', '/=']), self.expr(t)))
            else:
                self.emit('%s = %s' % (v, self.expr(t)))
        elif k == 'mut':
            t = r.choice(['list', 'P', 'Q', 'map', 'list'])
            vs = self.vars(t)
            if not vs:
                return self.emit('say %s' % self.expr('bool'))
            v = r.choice(vs)
            op = r.choice(['=', '=', '+=', '-='])
            if t == 'list':
                self.emit(r.choice([
                    lambda: '%s.push(%s)' % (v, self.expr('int')),
                    lambda: ('' if self.bad else 'if %s.length() > 1 ' % v + '{ ') + '%s[%s] %s %s' % (v, r.choice(['0', '1', self.expr('int', 1)]) if self.bad else r.randint(0, 1), op, self.expr('int')) + ('' if self.bad else ' }'),
                    lambda: '%s.pop()' % v,
                    lambda: '%s.sort()' % v,
                ])())
            elif t == 'map':
                self.emit('%s[%s] %s %s' % (v, self.expr('word', 1), r.choice(['=', '=', '+='] if self.bad else ['=']), self.expr('int')))
            else:
                self.emit(r.choice([
                    lambda: '%s.%s %s %s' % (v, r.choice('xy'), op, self.expr('int')),
                    lambda: '%s.bump(%s)' % (v, self.expr('int')),
                ])())
        elif k == 'say':
            self.emit('say %s' % self.expr(self.ty() if r.random() < .8 else 'word'))
            if self.out[-1].lstrip().startswith('say |'):
                self.out[-1] = self.out[-1][:len(self.out[-1]) - len(self.out[-1].lstrip())] + 'say 0'
        elif k == 'if':
            self.emit('if %s {' % self.expr('bool', 3))
            self.block(r.randint(1, 3))
            if r.random() < 0.3:
                self.emit('} else if %s {' % self.expr('bool'))
                self.block(r.randint(1, 2))
            if r.random() < 0.5:
                self.emit('} else {')
                self.block(r.randint(1, 3))
            self.emit('}')
        elif k == 'for':
            n = self.fresh('i')
            c = r.random()
            hi = str(r.randint(0, 6)) if r.random() < .7 else '%s %% 5' % self.expr('int', 1)
            ex = [(n, 'int', False)]
            if c < 0.35:
                self.emit('for each %s in %s..%s%s {' % (n, r.choice(['0', '0', '1', '-2']), hi, ''))
            elif c < 0.55:
                self.emit('for each %s in %d..=%s {' % (n, r.randint(-1, 2), hi))
            elif c < 0.65:
                self.emit('for each %s in 0..%s step %d {' % (n, hi, r.randint(1, 3)))
            elif c < 0.85:
                self.emit('for each %s in %s.slice(0, 3) {' % (n, self.expr('list', 1)))
            elif c < 0.93:
                self.emit('for each %s in %s {' % (n, self.expr('words', 1)))
                ex = [(n, 'word', False)]
            else:
                k2 = self.fresh('k')
                self.emit('for each (%s, %s) in %s {' % (k2, n, self.expr('map', 1)))
                ex = [(k2, 'word', False), (n, 'int', False)]
            self.loop += 1
            self.block(r.randint(1, 4), ex)
            self.loop -= 1
            self.emit('}')
        elif k == 'while':
            n = self.fresh('w')
            self.emit('pilot mut %s = 0' % n)
            self.emit('while %s < %d%s {' % (n, r.randint(1, 5), r.choice(['', ' and %s' % self.expr('bool', 1), ' or false'])))
            self.ind += 1
            self.emit('%s += 1' % n)
            self.ind -= 1
            self.loop += 1
            self.block(r.randint(1, 4), [(n, 'int', False)])
            self.loop -= 1
            self.emit('}')
        elif k == 'until':
            n = self.fresh('u')
            self.emit('pilot mut %s = 0' % n)
            self.emit('repeat until %s >= %d {' % (n, r.randint(0, 4)))
            self.ind += 1
            self.emit('%s += 1' % n)
            self.ind -= 1
            self.loop += 1
            self.block(r.randint(1, 3), [(n, 'int', False)])
            self.loop -= 1
            self.emit('}')
        elif k == 'cfor':
            n = self.fresh('c')
            self.emit('for (pilot %s = %d; %s < %d; %s += %d) {' % (n, r.randint(-2, 2), n, r.randint(0, 6), n, r.randint(1, 2)))
            self.loop += 1
            self.block(r.randint(1, 3), [(n, 'int', False)])
            self.loop -= 1
            self.emit('}')
        elif k == 'repeat':
            self.emit('repeat %d times {' % r.randint(0, 3))
            self.loop += 1
            self.block(r.randint(1, 3))
            self.loop -= 1
            self.emit('}')
        elif k == 'when':
            self.emit('when %s {' % self.expr('int'))
            self.ind += 1
            for a in r.sample([0, 1, 2, 3, 5, 7], 2):
                self.emit('%d -> {' % a)
                self.block(1)
                self.emit('}')
            self.emit('_ -> {')
            self.block(1)
            self.emit('}')
            self.ind -= 1
            self.emit('}')
        elif k == 'task':
            name = self.fresh('t')
            ps = [self.r.choice(['int', 'int', 'num', 'list', 'P', 'word']) for _ in range(r.randint(0, 3))]
            res = self.r.choice(['int', 'int', 'num', 'bool', 'word', 'P', 'list'])
            names = [self.fresh('a') for _ in ps]
            sig = ', '.join(n + (': ' + p if p != 'list' and r.random() < .3 else '') for n, p in zip(names, ps))
            self.emit('task %s(%s)%s {' % (name, sig, ' -> ' + res if res != 'list' and r.random() < .3 else ''))
            old, oldl = self.intask, self.loop
            self.intask, self.loop = res, 0
            hidden = self.scopes
            if r.random() < 0.5:
                self.scopes = self.scopes[:1]
            self.block(r.randint(1, 4), [(n, p, True) for n, p in zip(names, ps)])
            self.scopes.append([(n, p, True) for n, p in zip(names, ps)])
            self.ind += 1
            self.emit('give back %s' % self.expr(res))
            self.ind -= 1
            self.scopes = hidden
            if self.scopes[-1] and self.scopes[-1][-1][0] in names:
                self.scopes.pop()
            self.intask, self.loop = old, oldl
            self.emit('}')
            if self.ind == 0:
                self.tasks.append((name, ps, res))
            else:
                self.emit('say %s(%s)' % (name, ', '.join(self.expr(p, 1) for p in ps)))
        elif k == 'ctl':
            self.emit('if %s { %s }' % (self.expr('bool', 1), r.choice(['break', 'continue'])))
        elif k == 'ret':
            self.emit('if %s { give back %s }' % (self.expr('bool', 1), self.expr(self.intask, 1)))

    def program(self):
        for _ in range(self.r.randint(6, 30)):
            self.stmt()
        for (n, t, m) in self.scopes[0]:
            if t != 'fn':
                self.emit('say "%s={%s}"' % (n, n))
        return PRELUDE + '\n'.join(self.out) + '\n'


def limit_memory():
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))


def run(exe, path):
    env = dict(os.environ, FREAKSCRIPT_PLAIN='1')
    try:
        p = subprocess.run([exe, path], capture_output=True, timeout=20, env=env, stdin=subprocess.DEVNULL, preexec_fn=limit_memory)
        return p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired:
        return 'timeout', b'', b''


def main():
    if len(sys.argv) > 2 and sys.argv[1] == '--gen':
        print(Gen(int(sys.argv[2])).program(), end='')
        return 0
    ref, new = sys.argv[1], sys.argv[2]
    count = int(sys.argv[3]) if len(sys.argv) > 3 else 500
    first = int(sys.argv[4]) if len(sys.argv) > 4 else 1
    keep = sys.argv[5] if len(sys.argv) > 5 else tempfile.mkdtemp(prefix='fksfuzz')
    os.makedirs(keep, exist_ok=True)

    def one(seed):
        path = os.path.join(keep, '%d.fks' % seed)
        with open(path, 'w') as f:
            f.write(Gen(seed).program())
        a, b = run(ref, path), run(new, path)
        if a == b:
            os.unlink(path)
            return seed, 'same', a, b
        # a reference that ran out of time or memory says nothing about the new
        # build: counted apart, and the script is kept
        if a[0] == 'timeout' or a[0] < 0:
            return seed, 'inconclusive', a, b
        return seed, 'differs', a, b

    bad = clean = inconclusive = 0
    with ThreadPoolExecutor(os.cpu_count() or 2) as pool:
        for seed, verdict, a, b in pool.map(one, range(first, first + count)):
            clean += a[0] == 0
            if verdict == 'inconclusive':
                inconclusive += 1
                print('seed %d is inconclusive: the reference ended with %s, the new build with %s' % (seed, a[0], b[0]))
            if verdict == 'differs':
                bad += 1
                if bad <= 10:
                    print('seed %d differs: exit %s vs %s' % (seed, a[0], b[0]))
                    la, lb = (a[1] + a[2]).splitlines(), (b[1] + b[2]).splitlines()
                    for x, y in zip(la + [b'<end>'], lb + [b'<end>']):
                        if x != y:
                            print('   ref: %s\n   new: %s' % (x[:150].decode(errors='replace'), y[:150].decode(errors='replace')))
                            break
    print('%d scripts, %d ran to the end, %d differ, %d inconclusive%s' % (
        count, clean, bad, inconclusive, (' (kept in %s)' % keep) if bad or inconclusive else ''))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
