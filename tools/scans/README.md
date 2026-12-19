# Scans

Small static scans over the decompiled tree that mc-workbench builds (`versions/26.4.1/src/net/minecraft`).
They print candidates, not bugs: read each hit with `mc def` / `mc show` before writing an entry.

| script | looks for |
|---|---|
| `use_after_consume.py SRC` | an item stack read (`getItem()`, `.is(`, stats, criteria) within a few lines after it was consumed, shrunk or broken; an emptied stack reads as air |
| `trigger_after_consume.py SRC` | an advancement trigger fed a stack that was consumed earlier in the same method |
| `savekeys.py SRC` | save keys written in `addAdditionalSaveData`/`saveAdditional` but never read back, or read but never written (state lost on reload) |

Run with `python3 -I tools/scans/<script> <mc-workbench>/versions/26.4.1/src/net/minecraft`.

Cross-dimension candidates come from the call graph instead:

```sql
-- methods that resolve an owner/attacker (any dimension) and then use coordinates, with no level() check
mc sql "SELECT DISTINCT m.owner||'#'||m.name, m.file||':'||m.line FROM members m JOIN calls c ON c.caller=m.id
 WHERE c.name IN ('getOwner','getLastHurtByMob','getLoveCause','getEntityInAnyDimension','getEntity','getLivingEntity')
 AND EXISTS(SELECT 1 FROM calls d WHERE d.caller=m.id AND d.name IN ('distanceToSqr','distanceTo','closerThan','position','getX'))
 AND NOT EXISTS(SELECT 1 FROM calls d WHERE d.caller=m.id AND d.name IN ('level','dimension'))"
```
