# EGM Stage 5: Zoom-Out report (plan draft of Dec 8)

Reviewers: egm-zoom-out, egm-inventive-catalyst (fresh context, read plan + method_brief.md + literature.md).

## Consolidated findings
| # | Sev | Finding | Action taken |
|---|---|---|---|
| Z1 | Major | Primary comparison was KoS vs plain Reflexion, the weakest baseline (it already loses to keep-first). | Primary order now: KoS vs keep-first, then vs blind resampling; vs Reflexion descriptive. |
| Z2 | Major | Headroom: ~170 alarm tasks, ~15% truly wrong; a pass@1 gain is unlikely to be significant. | Plan states the expected claim is "fewer broken, no loss", with gain as secondary. |
| Z3 | Major | Five questions + audit is too much for a week; E3 and "stuck" are side ideas; title names a problem KoS doesn't target. | E3 folded into KoS as a zero-call footprint check; stuck count kept as a count only; title changed. |
| Z4 | Major | No slack or fallback; RP1 runs don't depend on the freeze. | RP1 runs start Dec 9 morning; fallback scope row added. |
| C1 | Major | Fixed 3-of-4 rule reported as one point; arms should share one pool. | All selection arms share the same 5 programs and inputs; threshold sweep on dev, frozen before held-out. |
| C2 | Major | Invalid inputs and exception matching can isolate correct code. | Inputs where most programs crash are dropped; exceptions never count as agreement; outputs normalised. |
| C3 | Major | Footprint unused by KoS. | Report offline whether a footprint cap would cut broken switches (exploratory). |
| C4 | Nit | Alarm-trigger ceiling (silently wrong first answers) unmeasured. | Reported as a table row. |
| Z5-Z10 | Nit | Duplicate ablation, shared-sample cost, which inputs, one test (McNemar), path detail, novelty claim overreach. | Merged ablation, one exact McNemar + Holm, narrower novelty claim. |
