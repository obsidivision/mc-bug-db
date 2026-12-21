# Scans

Small static scans over the decompiled tree that mc-workbench builds (`versions/26.4.1/src/net/minecraft`).
They print candidates, not bugs: read each hit with `mc def` / `mc show` before writing an entry.

| script | looks for |
|---|---|
| `use_after_consume.py SRC` | an item stack read (`getItem()`, `.is(`, stats, criteria) within a few lines after it was consumed, shrunk or broken; an emptied stack reads as air |
| `trigger_after_consume.py SRC` | an advancement trigger fed a stack that was consumed earlier in the same method |
| `savekeys.py SRC` | save keys written in `addAdditionalSaveData`/`saveAdditional` but never read back, or read but never written (state lost on reload) |

Run with `python3 -I tools/scans/<script> <mc-workbench>/versions/26.4.1/src/net/minecraft`.

`teleport_roundtrip.py --server ../server-26.4.1` is a live scan: it boots a test server, moves about 30 entity kinds
with varied state to the Nether and prints the saved-data keys that changed. In 26.4.1 only a zombie villager's
`VillagerDataFinalized` changes, which a normal reload does too.

Cross-dimension candidates come from the call graph instead:

```sql
-- methods that resolve an owner/attacker (any dimension) and then use coordinates, with no level() check
mc sql "SELECT DISTINCT m.owner||'#'||m.name, m.file||':'||m.line FROM members m JOIN calls c ON c.caller=m.id
 WHERE c.name IN ('getOwner','getLastHurtByMob','getLoveCause','getEntityInAnyDimension','getEntity','getLivingEntity')
 AND EXISTS(SELECT 1 FROM calls d WHERE d.caller=m.id AND d.name IN ('distanceToSqr','distanceTo','closerThan','position','getX'))
 AND NOT EXISTS(SELECT 1 FROM calls d WHERE d.caller=m.id AND d.name IN ('level','dimension'))"
```

## missing_lang_keys.py
`python3 tools/scans/missing_lang_keys.py ../mc-workbench/versions/26.4.1` lists literal translation keys used in code
that en_us.json does not define, after applying deprecated.json's renames as the game does. In 26.4.1 it finds the
test-instance fallback (entry `test-instance-invalid-name-key`) and the warden spawn tracker keys, which belong to a
dev-only command.
