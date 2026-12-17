#!/usr/bin/env python3
"""Factor batches of up to 128 integers below 2^62 into primes.

Input : /input/<id>.in   (or $MAKEFUN_INPUT_DIR, else stdin)
Output: /output/<id>.out (or $MAKEFUN_OUTPUT_DIR, else stdout)
Format: line 1 is N, then N integers X; one line per X listing its
prime factors in non-decreasing order, with multiplicity.

Method, per number:
  * small factors are stripped in bulk: one gcd against the primorial
    (the product of the primes below 1000) reveals every small prime
    divisor at once, instead of a Python trial-division loop over
    168 primes; only the primes actually dividing the gcd are then
    divided out with multiplicity;
  * a remainder of at most 1000^2 is prime, a perfect square or cube
    is recognised directly (isqrt / a verified float cube root), so
    prime powers never reach the rho search;
  * primality is decided by deterministic Miller-Rabin: bases
    2, 7, 61 below 2^32, and the seven bases 2, 325, 9375, 28178,
    450775, 9780504, 1795265022 below 2^64;
  * any remaining composite is split by Pollard's rho with Brent's
    cycle search: the gcd is batched over 96 steps, the inner loop
    is unrolled four steps at a time so the product of differences
    is only reduced modulo n every fourth step, and if a polynomial
    ever fails (the batched gcd comes back as n itself, or the phase
    length grows past 2^18) the search retries with the next
    constant instead of looping.
Duplicate inputs are factored once.  Standard library only.
"""

import os
import sys
from math import gcd, isqrt


def _primes_below(limit):
    sieve = bytearray(b"\x01") * limit
    sieve[0:2] = b"\x00\x00"
    for i in range(2, int(limit ** 0.5) + 1):
        if sieve[i]:
            sieve[i * i::i] = b"\x00" * len(sieve[i * i::i])
    return [i for i in range(limit) if sieve[i]]


_SMALL_PRIMES = _primes_below(1000)
_PRIMORIAL = 1
for _p in _SMALL_PRIMES:
    _PRIMORIAL *= _p
_MR_BASES = (2, 325, 9375, 28178, 450775, 9780504, 1795265022)


def is_prime(n):
    """Deterministic Miller-Rabin for odd n > 2, n < 2^64."""
    d = n - 1
    s = (d & -d).bit_length() - 1
    d >>= s
    bases = (2, 7, 61) if n < 4294967296 else _MR_BASES
    for a in bases:
        if a % n == 0:
            continue
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(s - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def pollard_brent(n):
    """Return a nontrivial factor of the odd composite n."""
    c = 1
    while True:
        y = 2
        r = 1
        g = 1
        x = ys = lim = 0
        while g == 1 and r <= 1 << 18:
            x = y
            for _ in range(r // 4):
                y = (y * y + c) % n
                y = (y * y + c) % n
                y = (y * y + c) % n
                y = (y * y + c) % n
            for _ in range(r % 4):
                y = (y * y + c) % n
            k = 0
            while k < r and g == 1:
                ys = y
                q = 1
                lim = 96 if 96 < r - k else r - k
                for _ in range(lim // 4):
                    y = (y * y + c) % n
                    q *= x - y
                    y = (y * y + c) % n
                    q *= x - y
                    y = (y * y + c) % n
                    q *= x - y
                    y = (y * y + c) % n
                    q *= x - y
                    q %= n
                for _ in range(lim % 4):
                    y = (y * y + c) % n
                    q = q * (x - y) % n
                g = gcd(q, n)
                k += 96
            r *= 2
        if g == n:
            # The batch covered every prime factor; walk it again
            # step by step to isolate one of them.
            for _ in range(lim):
                ys = (ys * ys + c) % n
                g = gcd(x - ys, n)
                if g > 1:
                    break
        if 1 < g < n:
            return g
        c += 1  # unlucky polynomial: retry with the next constant


def factor_into(n, out):
    """Append the prime factors of n (> 1) to out, unsorted."""
    stack = [n]
    while stack:
        m = stack.pop()
        g = gcd(m, _PRIMORIAL)
        if g > 1:
            for p in _SMALL_PRIMES:
                if g % p == 0:
                    while m % p == 0:
                        out.append(p)
                        m //= p
                    while g % p == 0:
                        g //= p
                    if g == 1:
                        break
        if m == 1:
            continue
        if m <= 1000000:
            out.append(m)  # no factor <= 1000 left, so m is prime
            continue
        root = isqrt(m)
        if root * root == m:
            stack.append(root)
            stack.append(root)
            continue
        if m > 1000000000:
            approx = round(m ** (1.0 / 3.0))
            cube_root = 0
            for cand in (approx - 1, approx, approx + 1):
                if cand > 1 and cand * cand * cand == m:
                    cube_root = cand
                    break
            if cube_root:
                stack.append(cube_root)
                stack.append(cube_root)
                stack.append(cube_root)
                continue
        if is_prime(m):
            out.append(m)
        else:
            d = pollard_brent(m)
            stack.append(d)
            stack.append(m // d)


def solve_batch(data):
    nums = list(map(int, data.split()))
    if not nums:
        return []
    count = nums[0]
    answers = []
    cache = {}
    for x in nums[1:1 + count]:
        line = cache.get(x)
        if line is None:
            factors = []
            factor_into(x, factors)
            factors.sort()
            line = " ".join(map(str, factors))
            cache[x] = line
        answers.append(line)
    return answers


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    names = []
    if os.path.isdir(in_dir):
        names = sorted(f for f in os.listdir(in_dir) if f.endswith(".in"))
    if names:
        os.makedirs(out_dir, exist_ok=True)
        for name in names:
            with open(os.path.join(in_dir, name), "rb") as fh:
                answers = solve_batch(fh.read())
            out_path = os.path.join(out_dir, name[:-3] + ".out")
            with open(out_path, "w") as fh:
                fh.write("".join("%s\n" % a for a in answers))
            os.chmod(out_path, 0o644)
    else:
        answers = solve_batch(sys.stdin.buffer.read())
        sys.stdout.write("".join("%s\n" % a for a in answers))


if __name__ == "__main__":
    main()
