# Adopted input-reader constraints: draft scope

This additive checker remains read-only. It reports definite errors separately from unsupported expressions and incomplete validation. A clean error list is not proof that a product run succeeds.

| Family | Added static checks | Still outside this checker |
| --- | --- | --- |
| Scalars and arrays | Reader int32 values including integral JSON reals; adopted explicit-type guards; step counts and cycles; AC phase interval; release byte capacity | Full expression grammar, all legacy optional-type behavior |
| Materials | Independent 3D/2D ID namespaces; positive linear MU/EPS; signed complex permeability; packing; surface properties and anisotropy shape | Constitutive calculations, temperature coupling, all nonlinear branches |
| Time functions | Option-specific required values and paired arrays; zero time functions; dynamic mass presence, springs and dampers; time references | Live state and update allocation, interpolation policy at duplicate mass positions |
| Motion and periods | Nonnegative motion tags; incompatible motion combinations; accepted periodic modes and additional mesh selection; slide-line shape | Mesh assignment, complete sliding geometry and moving-region behavior |
| Sources and circuits | Source headers and data shapes; recognized coil geometry and INTEG shape; nonlinear magnet selectors; network references and matrices; unit-specific SWITCH keys | Mesh correspondence, external files, legacy inner magnet distribution, field integration and solver behavior |
| Output | Shared integration settings after normalization; material IDs; flux input shapes; FFT options | Actual mesh/field data and all postprocessing |

Compatibility exceptions:
- Preserve the earlier user-requested CYCLIC=0 placeholder warning. The product reader still rejects that value; omit the periodic section when unused.
- Duplicate positions in POSITION_DEPEND_MASS remain incomplete pending a product-policy decision. Do not infer approval from checker acceptance.
- Nonempty MATH_EQ is not parsed with the product expression engine and remains incomplete.
- Deprecated text-only IOP / INTEGRATED_MAT_ID and SUFCUR2.CAL_Je do not receive newly invented JSON keys.
- Simulation-state checks, numeric multipliers used internally by the product, text-to-JSON serialization and physics fixes are not reimplemented by a read-only JSON checker.

PHICOIL uses a nonempty MAT_IDS array plus SMAT_ID; no scalar MAT_ID requirement is invented. A coil type ending in '-' requires INTEG, including MESH-. The nonlinear magnet TYPE/INPUT_TYPE selectors follow their own reader domains; no blanket boolean restriction is added.
