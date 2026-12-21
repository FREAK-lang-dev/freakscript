class Acc:
    __slots__ = ("total",)
    def __init__(s, t): s.total = t
    def add(s, n): s.total += n
    def get(s): return s.total
a = Acc(0)
step = lambda x: x + 1
k = 0
for i in range(150000):
    a.add(i)
    k = step(k)
print(a.get())
print(k)
