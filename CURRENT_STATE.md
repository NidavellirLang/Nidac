# Current State

## Active Work

New HIR passer architecture (HIR → MIR → LIR) with bound method lowering, class
lowering, callable reference support, and a fresh MIR layer. MIR is a
pass-transformed tree (see NEP-0000 / NEP-0002): HIR is converted to a
high-level MIR representation, passes resolve classes/bound methods/globals,
and a final check verifies no high-level constructs survive.

## Current IR

- `AssignIR.target` is either `IdentifierIR` or `FieldAccessIR`.
- `CallIR.target` follows the same contract. `CallIR.indirect` marks
  field-based function-pointer calls.
- `BoundMethodIR` / `BoundCallIR` represent callable values and their calls.
- `FunctionRefIR` carries a function pointer value.
- `GlobalDeclareIR` / `GlobalAssignIR` (and `DeclareIR`/`AssignIR`) keep the
  global-vs-local distinction in HIR; the `global` directive itself lives on
  `FunctionAST.globals`, not as an executable node.
- `CollectMain` gathers top-level statements into `main`.
- Default pipeline: `ClassLowering → BoundMethods → CollectMain`.
- `IRTransform.targets` allows a pass to visit only selected IR types.
- `PassManager` injects the per-run `ctx` into each transform.
- MIR (new): conversion from HIR, then `MIR/passer/` passes —
  class lowering, bound-call lowering, global resolution, module
  assembly, final whitelist check. Three line families: Expr, Stmt,
  and unavailable output (side-effect-only).
- Semantic phase 2 (effects) runs on the bound symbol tree:
  `FunctionSymbol.captures: list[int]` records captured definition
  ids in order; `DeclareSymbol.captured` marks escaping bindings.
  Scopes track `declared_globals` and `captured` name sets
  separately — global reads never cast the main object.

## Working Features

- Class declarations and instance field access through `self`.
- Constructor initialization and argument handling.
- Bound method references and aliases.
- Multiple references to the same method with different receivers.
- Instance mutations through original and aliased method references.
- Nested object references and mutations.
- Method access and bound method references on method-call results.
- Cross-instance method calls and object interactions.
- Method forwarding and reference preservation.
- Object composition and mutations across multiple instances.
- Receiver expressions materialized as intermediate values in HIR Passer and
  passed as implicit `self`.
- Bound method references returned from functions, both assigned to a local
  first and returned directly; the returned reference keeps its receiver and
  signature.
- Recursive function type inference (parameter seeding from literal call sites,
  provisional return types, cycle guards in Auto Type Def).
- Correct `if` block ordering in LIR (then → false → merge).
- Global read/write policy (NEP-0001): reads allowed without declaration,
  rebinding requires `global`, object mutation via field/index/method call does
  not require it. Nested captures are marked, not cast to globals.
- Traversal optimizations: per-type dispatch/scope caches, lazy collection,
  dead-code removal (traversal cumtime −~20% on a full pipeline).

## Known Limitations

- Index access (`s[i]`) is not implemented beyond the parser: no semantic
  `eval_IndexAccessAST`, no `IndexAccessIR`, no LIR/C lowering.
- `len` / `ord` are not registered intrinsics yet, although the runtime
  provides `Nida_str_len` / `Nida_str_ord` / `Nida_str_ord0`.
- Callable values in arbitrary expression positions (e.g. passed as arguments)
  are supported only where bound lowering reaches; indirect-call capture
  handling is still conservative.
- `FunctionSymbol.scope` is still `None` — traversal scopes are not bound
  back to symbols yet (prescopes carry the live records).
- Globals have no module-level storage yet: `ModuleMIR` carries no global
  slots, and LIR/CAST have no file-scope variable representation.
- Separate compilation/linking is unresolved: numeric ids restart per
  compile, so unlinked artifacts need symbolic renaming first.

## Runtime

- `Nida_Str` uses a PEP 393-style flexible representation:
  `{ void *data; size_t length; uint8_t kind; }` with 1/2/4-byte code units.
- Implementation is header-only in `runtime/Nida_str.h` (`static inline`), so no
  extra C translation unit is linked in. UTF-8 encode/decode, validation, concat,
  equality, indexing, `len`, `ord`, `ord0`, and emptiness are available.

## Next Steps

- Write the MIR passes (`MIR/passer/`):
  - class lowering (layout, field access ids, constructor synthesis),
  - bound-method lowering (box + unpack, hidden capture args),
  - global resolution (module slots, rebinding vs object mutation),
  - module assembly (`ModuleMIR` from the converted tree),
  - final whitelist check (no high-level constructs survive into LIR).
- Implement globals in the MIR layer end to end: module-level slots in
  `ModuleMIR`, `GlobalDeclare`/`GlobalAssign` lowering to slot writes,
  LIR file-scope representation, CAST `CVariableDecl` at file scope.
- Implement index access end to end.
- Wire `len` / `ord` intrinsics to the new string representation.
- Extend callable-value lowering to argument positions.
- Add scope/lifetime analysis to decide when bound-method structs and class
  instances can stay on the stack or be captured (escape analysis consumes
  `captures` + `captured` marks).
- Move object-model/runtime lowering out of the HIR passes into LIR:
  `ClassLowering` (class -> struct/init), `BoundMethods` (`{self, fn}`
  struct), `BinaryOpPasser` (string ops -> runtime calls), `IndexPasser`
  (string indexing), and `IntrinsicTransform` expansion (runtime calls,
  C headers). HIR keeps `ClassIR`, binary-op, index, and bound-method
  constructs abstract; representation decisions happen in LIR/backend.
