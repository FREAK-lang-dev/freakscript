xs=[]
for i in range(200000): xs.append(i*2)
s=0
for v in xs: s+=v
m={}
for i in range(50000): m[f"k{i}"]=i
t=0
for i in range(50000): t+=m[f"k{i}"]
print(s); print(t)
