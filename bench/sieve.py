def sieve(n):
    marks = []
    for i in range(n + 1): marks.append(True)
    count = 0
    i = 2
    while i <= n:
        if marks[i]:
            count += 1
            j = i * i
            while j <= n:
                marks[j] = False
                j += i
        i += 1
    return count
print(sieve(200000))
