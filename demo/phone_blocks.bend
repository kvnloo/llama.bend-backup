# Experimental four-value owned Array read. No foreign primitive, Array.fork,
# shared borrowed weights, reordered F32 additions, or unsafe proof escape.
# All supported model widths are divisible by four; callers validate that.
import Base
import bend-ml-tensor-array@0.1.7.0/main.bend as TA

type R4 is Type:
  R4{a: Array<F32>, x0: F32, x1: F32, x2: F32, x3: F32}

def low(hi: Array<F32>, r: R4) -> R4:
  match r:
    case R4{lo, x0, x1, x2, x3}:
      R4{ANode{lo, hi}, x0, x1, x2, x3}

def high(lo: Array<F32>, r: R4) -> R4:
  match r:
    case R4{hi, x0, x1, x2, x3}:
      R4{ANode{lo, hi}, x0, x1, x2, x3}

# i is four-aligned. Descend once to the four adjacent leaves, then restore
# ownership of the same tree. Small capacities follow Array's wrap behavior.
def read4(a: Array<F32>, +i: U32, +n: U32, lo: Bool) -> R4:
  match a lo:
    case ALeaf{+x} _:
      R4{ALeaf{x}, x, x, x, x}
    case ANode{ALeaf{+x}, ALeaf{+y}} _:
      R4{ANode{ALeaf{x}, ALeaf{y}}, x, y, x, y}
    case ANode{ANode{ALeaf{+x0}, ALeaf{+x1}}, ANode{ALeaf{+x2}, ALeaf{+x3}}} _:
      R4{ANode{ANode{ALeaf{x0}, ALeaf{x1}}, ANode{ALeaf{x2}, ALeaf{x3}}}, x0, x1, x2, x3}
    case ANode{xs, ys} True{}:
      low(ys, read4(xs, i, U32.shr(n), U32.is_lt(i, U32.shr(U32.shr(n)))))
    case ANode{xs, ys} False{}:
      +j = U32.sub(i, U32.shr(n))
      high(xs, read4(ys, j, U32.shr(n), U32.is_lt(j, U32.shr(U32.shr(n)))))

def at4(i: U32, an: Array<F32> & U32) -> R4:
  match an:
    case Tuple{a, +n}:
      +j = U32.and(i, U32.sub(n, 1))
      read4(a, j, n, U32.is_lt(j, U32.shr(n)))

def get4(a: Array<F32>, i: U32) -> R4:
  at4(i, Array.size(F32, a))

def then4(-R: Type, r: R4, then: Array<F32> -> F32 -> F32 -> F32 -> F32 -> R) -> R:
  match r:
    case R4{a, x0, x1, x2, x3}:
      then(a, x0, x1, x2, x3)

type Dot is Type:
  Dot{x: Array<F32>, w: Array<F32>, y: F32}

# Four products in their original lanes; exactly dotr's order for a whole
# number of groups of four. This is a memory-access experiment, not a new sum.
def dot(n: Nat, +ix: U32, +iw: U32, a0: F32, a1: F32, a2: F32, a3: F32, x: Array<F32>, w: Array<F32>) -> Dot:
  match n:
    case 0n:
      Dot{x, w, ((a0 + a1 : F32) + (a2 + a3 : F32) : F32)}
    case 1n+p:
      then4(Dot, get4(x, ix), x2 => x0 => x1 => x2v => x3 =>
        then4(Dot, get4(w, iw), w2 => w0 => w1 => w2v => w3 =>
          dot(p, (ix + 4 : U32), (iw + 4 : U32),
              (a0 + (x0 * w0 : F32) : F32), (a1 + (x1 * w1 : F32) : F32),
              (a2 + (x2v * w2v : F32) : F32), (a3 + (x3 * w3 : F32) : F32), x2, w2)))

def then_dot(-R: Type, d: Dot, then: Array<F32> -> Array<F32> -> F32 -> R) -> R:
  match d:
    case Dot{x, w, y}:
      then(x, w, y)

def rows(n: Nat, +c: Nat, +i: U32, +iw: U32, x: Array<F32>, w: Array<F32>, y: Array<F32>) -> TA.G:
  match n:
    case 0n:
      TA.G{x, w, y}
    case 1n+p:
      then_dot(TA.G, dot(Nat.div(c, 4n), 0, iw, 0.0, 0.0, 0.0, 0.0, x, w), x2 => w2 => value =>
        rows(p, c, (i + 1 : U32), (iw + U32.from_nat(c) : U32), x2, w2, Array.set(F32, y, i, value)))

def leaf(-r: Nat, +c: Nat, +rr: Nat, x: Array<F32>, m: TA.Mat<r, c>) -> TA.BL<r, c>:
  match m:
    case TA.Mat{w}:
      TA.bv_g(r, c, Nat.sub(rr, 1n), rows(rr, c, 0, 0, x, w, Array.new(F32, TA.cap_depth(rr), 0.0)))

def bands(+c: Nat, -r: Nat, b: TA.Bands<r, c>, +rr: Nat, -e: {rr == r : Nat}, xp: Array<F32> & Array<F32>) -> TA.BL<r, c>:
  match b xp:
    case TA.BLeaf{m} Tuple{x, unused}:
      leaf(r, c, rr, x, m)
    case TA.BNode{bx, by} Tuple{x1, x2}:
      p q = bands(c, TA.half(r), bx, TA.half(rr), TA.eq_half(rr, r, e), Array.clone(F32, x1)) bands(c, Nat.sub(r, TA.half(r)), by, Nat.sub(rr, TA.half(rr)), TA.eq_rest(rr, r, e), Array.clone(F32, x2))
      TA.bv_join(r, c, p, q)

def matvec(+r: Nat, +c: Nat, b: TA.Bands<r, c>, +x: List<&2, F32>) -> TA.BL<r, c>:
  bands(c, r, b, r, {==}, Array.clone(F32, TA.fill_list(x, 0, Array.new(F32, TA.cap_depth(c), 0.0))))

def with_result(-R: Type, -r: Nat, -c: Nat, bl: TA.BL<r, c>, then: TA.Bands<r, c> -> List<&2, F32> -> R) -> R:
  match bl:
    case TA.BL{w, y}:
      then(w, y)
