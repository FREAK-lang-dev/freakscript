class Point:
    __slots__=("x","y")
    def __init__(s,x,y): s.x=x; s.y=y
acc=0
for i in range(200000):
    p=Point(i,i+1); acc+=p.x+p.y
print(acc)
