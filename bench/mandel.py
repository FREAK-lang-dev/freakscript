def mandel(size, depth):
    inside = 0
    for py in range(size):
        for px in range(size):
            cr = 3.0 * px / size - 2.0
            ci = 2.0 * py / size - 1.0
            zr = 0.0
            zi = 0.0
            k = 0
            while k < depth and zr * zr + zi * zi < 4.0:
                t = zr * zr - zi * zi + cr
                zi = 2.0 * zr * zi + ci
                zr = t
                k += 1
            if k == depth: inside += 1
    return inside
print(mandel(100, 50))
