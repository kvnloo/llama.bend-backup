# Real checkpoint matvecs, not a replacement dense-C benchmark. Timed loops
# retain the exact released four-accumulator arithmetic and affine ownership.
# Usage: phone-matvec dir weight rows cols depth min-rows repetitions scalar|blocks
import Base
import ../llama/main.bend as M
import ./phone_gen.bend as P
import ./gen.bend as G
import ./phone_blocks.bend as Blocks
import bend-ml-tensor-array@0.1.7.0/main.bend as TA

def ones(n: Nat) -> List<&2, F32>:
  match n:
    case 0n:
      Nil{}
    case 1n+p:
      1.0 <> ones(p)

def float_bits(x: F32) -> U32:
  match x:
    case F32{w}:
      U32{w}

def hash_values(xs: List<&2, F32>, acc: U32) -> U32:
  match xs:
    case Nil{}:
      acc
    case Con{h, t}:
      hash_values(t, (U32.mul(acc, 16777619) .^. float_bits(h) : U32))

type Trial<-r: Nat, -c: Nat> is Type:
  Trial{w: TA.Bands<r, c>, hash: U32, y: List<&2, F32>}

def product(-R: Type, +r: Nat, +c: Nat, blocked: Bool, w: TA.Bands<r, c>, +x: List<&2, F32>, then: TA.Bands<r, c> -> List<&2, F32> -> R) -> R:
  match blocked:
    case False{}:
      M.mv(R, r, c, w, x, then)
    case True{}:
      Blocks.with_result(R, r, c, Blocks.matvec(r, c, w, x), then)

# The checksum consumes every result, preventing unused repeated products from
# disappearing. Last-vector bits are also printed and compared across variants.
def loops(n: Nat, +r: Nat, +c: Nat, +blocked: Bool, w: TA.Bands<r, c>, +x: List<&2, F32>, hash: U32, last: List<&2, F32>) -> Trial<r, c>:
  match n:
    case 0n:
      Trial{w, hash, last}
    case 1n+p:
      product(Trial<r, c>, r, c, blocked, w, x, w2 => +y => loops(p, r, c, blocked, w2, x, hash_values(y, hash), y))

def show_bits(xs: List<&2, F32>) -> String:
  match xs:
    case Nil{}:
      ""
    case Con{h, t}:
      U32.show(float_bits(h)) ++ " " ++ show_bits(t)

def measured(-r: Nat, -c: Nat, trial: Trial<r, c>, +t0: Nat, load0: Nat, +n: Nat) -> IO(Unit):
  match trial:
    case Trial{w, +hash, +y}:
      do IO<Unit>:
        t1 : Nat <- IO.now()
        IO.print("matvec_ms=" ++ Nat.show(Nat.sub(t1, t0)) ++ " repetitions=" ++ Nat.show(n) ++ " load_ms=" ++ Nat.show(Nat.sub(t0, load0)) ++ " checksum=" ++ U32.show(hash))
        IO.print("bits: " ++ show_bits(y))

def loaded(+r: Nat, +c: Nat, blocked: Bool, w: TA.Bands<r, c>, +x: List<&2, F32>, load0: Nat, +n: Nat) -> IO(Unit):
  do IO<Unit>:
    t0 : Nat <- IO.now()
    measured(r, c, loops(n, r, c, blocked, w, x, 2166136261, Nil{}), t0, load0, n)

def run(+dir: String, name: String, +r: Nat, +c: Nat, d: Nat, grain: Nat, +n: Nat, blocked: Bool) -> IO(Unit):
  do IO<Unit>:
    load0 : Nat <- IO.now()
    w : TA.Bands<r, c> <- M.get_bands(dir, name, P.grain_depth(d, r, grain), r, c)
    loaded(r, c, blocked, w, ones(c), load0, n)

def checked(valid: Bool, dir: String, name: String, r: Nat, c: Nat, d: Nat, grain: Nat, n: Nat, blocked: Bool) -> IO(Unit):
  match valid:
    case True{}:
      run(dir, name, r, c, d, grain, n, blocked)
    case False{}:
      IO.die(Unit, 1, "blocks requires a four-aligned width; mode is scalar or blocks")

def parsed(dir: String, name: String, mr: Maybe<&2, Nat>, mc: Maybe<&2, Nat>, md: Maybe<&2, Nat>, mg: Maybe<&2, Nat>, mn: Maybe<&2, Nat>, +mode: String) -> IO(Unit):
  match mr mc md mg mn:
    case Some{r} Some{+c} Some{d} Some{g} Some{n}:
      checked(String.eq(mode, "scalar") || (String.eq(mode, "blocks") && Nat.is_eq(Nat.mod(c, 4n), 0n)), dir, name, r, c, d, g, n, String.eq(mode, "blocks"))
    case _ _ _ _ _:
      IO.die(Unit, 1, "matvec arguments must be natural numbers")

def dispatch(args: List<String>) -> IO(Unit):
  match args:
    case Con{prog, Con{dir, Con{name, Con{r, Con{c, Con{d, Con{g, Con{n, Con{mode, Nil{}}}}}}}}}}:
      parsed(dir, name, Nat.read(r), Nat.read(c), Nat.read(d), Nat.read(g), Nat.read(n), mode)
    case _:
      IO.die(Unit, 1, "usage: phone-matvec dir weight rows cols depth min-rows repetitions scalar|blocks")

def main() -> IO(Unit):
  do IO<Unit>:
    args : List<String> <- IO.args()
    dispatch(args)
