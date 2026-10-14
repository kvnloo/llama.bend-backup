# Downstream CPU experiment driver. The released Model/forward/cache laws stay
# unchanged; only row-band grain and attention scheduling are selected here.
# Usage: phone-gen dir prompt tokens layer-depth embedding-depth min-rows attention-depth
# Depths 0..6 are experimental; min-rows=0 disables shape-adaptive coalescing.
import Base
import ./gen.bend as G
import ./tok.bend as K
import ../llama/main.bend as M
import bend-ml-tensor-array@0.1.7.0/main.bend as TA

# A smaller matrix gets fewer bands; this never changes any row's dot-product
# order. Shape safety still comes from Bands<r,c> and the existing loader.
def grain_sel(small: Bool, d: Nat) -> Nat:
  match small:
    case True{}:
      0n
    case False{}:
      d

def grain_depth(d: Nat, +rows: Nat, +grain: Nat) -> Nat:
  match d:
    case 0n:
      0n
    case 1n+p:
      grain_sel(Nat.is_lt(rows, Nat.mul(2n, grain)), 1n+grain_depth(p, TA.half(rows), grain))

def lw(+c: M.Cfg, +dir: String, +i: Nat, +d: Nat, +grain: Nat) -> IO(M.LW<c>):
  do IO<M.LW<c>>:
    ln1 : List<&2, F32> <- M.get_list(dir, M.nm(i, "ln1"), M.Cfg.dim(c))
    q : TA.Bands<M.Cfg.dim(c), M.Cfg.dim(c)> <- M.get_bands(dir, M.nm(i, "q"), grain_depth(d, M.Cfg.dim(c), grain), M.Cfg.dim(c), M.Cfg.dim(c))
    k : TA.Bands<M.Cfg.kvw(c), M.Cfg.dim(c)> <- M.get_bands(dir, M.nm(i, "k"), grain_depth(d, M.Cfg.kvw(c), grain), M.Cfg.kvw(c), M.Cfg.dim(c))
    v : TA.Bands<M.Cfg.kvw(c), M.Cfg.dim(c)> <- M.get_bands(dir, M.nm(i, "v"), grain_depth(d, M.Cfg.kvw(c), grain), M.Cfg.kvw(c), M.Cfg.dim(c))
    o : TA.Bands<M.Cfg.dim(c), M.Cfg.dim(c)> <- M.get_bands(dir, M.nm(i, "o"), grain_depth(d, M.Cfg.dim(c), grain), M.Cfg.dim(c), M.Cfg.dim(c))
    ln2 : List<&2, F32> <- M.get_list(dir, M.nm(i, "ln2"), M.Cfg.dim(c))
    gate : TA.Bands<M.Cfg.ffn(c), M.Cfg.dim(c)> <- M.get_bands(dir, M.nm(i, "gate"), grain_depth(d, M.Cfg.ffn(c), grain), M.Cfg.ffn(c), M.Cfg.dim(c))
    up : TA.Bands<M.Cfg.ffn(c), M.Cfg.dim(c)> <- M.get_bands(dir, M.nm(i, "up"), grain_depth(d, M.Cfg.ffn(c), grain), M.Cfg.ffn(c), M.Cfg.dim(c))
    down : TA.Bands<M.Cfg.dim(c), M.Cfg.ffn(c)> <- M.get_bands(dir, M.nm(i, "down"), grain_depth(d, M.Cfg.dim(c), grain), M.Cfg.dim(c), M.Cfg.ffn(c))
    return M.LW{ln1, q, k, v, o, ln2, gate, up, down}

def layers(n: Nat, +c: M.Cfg, +dir: String, +d: Nat, +grain: Nat, +i: Nat, acc: List<&1, M.LW<c>>) -> IO(List<&1, M.LW<c>>):
  match n:
    case 0n:
      IO.pure(List<&1, M.LW<c>>, List.reverse(&1, M.LW<c>, acc))
    case 1n+p:
      do IO<List<&1, M.LW<c>>>:
        layer : M.LW<c> <- lw(c, dir, i, d, grain)
        layers(p, c, dir, d, grain, 1n+i, layer <> acc)

def model(+c: M.Cfg, +dir: String, +d: Nat, +e: Nat, +grain: Nat, a: Nat) -> IO(M.Model<c>):
  do IO<M.Model<c>>:
    emb : TA.Bands<M.Cfg.vocab(c), M.Cfg.dim(c)> <- M.get_bands(dir, "emb", grain_depth(e, M.Cfg.vocab(c), grain), M.Cfg.vocab(c), M.Cfg.dim(c))
    ls : List<&1, M.LW<c>> <- layers(M.Cfg.layers(c), c, dir, d, grain, 0n, Nil{})
    lnf : List<&2, F32> <- M.get_list(dir, "lnf", M.Cfg.dim(c))
    return M.Model{a, emb, ls, lnf}

def run_ready(ok: Bool, +dir: String, +mb: List<&2, U32>, +pb: List<&2, U32>, prompt: String, n: Nat, d: Nat, e: Nat, grain: Nat, a: Nat) -> IO(Unit):
  match ok:
    case True{}:
      do IO<Unit>:
        t0 : Nat <- IO.now()
        +c : M.Cfg <- M.read_cfg(dir)
        m : M.Model<c> <- model(c, dir, d, e, grain, a)
        t1 : Nat <- IO.now()
        IO.print("weights loaded in " ++ G.tsec(t1, t0))
        G.generate(c, m, mb, pb, prompt, n)
    case False{}:
      IO.die(Unit, 1, "invalid merges or experiment depth")

def run_bytes(+dir: String, +mb: List<&2, U32>, pb: List<&2, U32>, prompt: String, n: Nat, +d: Nat, +e: Nat, grain: Nat, +a: Nat) -> IO(Unit):
  run_ready(K.ids_ok(K.nums(mb), 0n) && Nat.is_le(d, 6n) && Nat.is_le(e, 6n) && Nat.is_le(a, 1n), dir, mb, pb, prompt, n, d, e, grain, a)

def run(+dir: String, prompt: String, n: Nat, +d: Nat, +e: Nat, grain: Nat, +a: Nat) -> IO(Unit):
  do IO<Unit>:
    mb : List<&2, U32> <- K.read_bytes(dir ++ "/merges_num.txt")
    pb : List<&2, U32> <- K.read_bytes(dir ++ "/perm.txt")
    run_bytes(dir, mb, pb, prompt, n, d, e, grain, a)

def parsed(dir: String, prompt: String, mn: Maybe<&2, Nat>, md: Maybe<&2, Nat>, me: Maybe<&2, Nat>, mg: Maybe<&2, Nat>, ma: Maybe<&2, Nat>) -> IO(Unit):
  match mn md me mg ma:
    case Some{n} Some{d} Some{e} Some{g} Some{a}:
      run(dir, prompt, n, d, e, g, a)
    case _ _ _ _ _:
      IO.die(Unit, 1, "experiment arguments must be natural numbers")

def dispatch(args: List<String>) -> IO(Unit):
  match args:
    case Con{prog, Con{dir, Con{prompt, Con{n, Con{d, Con{e, Con{g, Con{a, Nil{}}}}}}}}}:
      parsed(dir, prompt, Nat.read(n), Nat.read(d), Nat.read(e), Nat.read(g), Nat.read(a))
    case _:
      IO.die(Unit, 1, "usage: phone-gen dir prompt tokens layer-depth embedding-depth min-rows attention-depth")

def main() -> IO(Unit):
  do IO<Unit>:
    args : List<String> <- IO.args()
    dispatch(args)
