#!/usr/bin/env python3
"""Live scan: move ~30 entity kinds with varied state to the Nether and diff their saved data before and after.

Usage: python3 tools/scans/teleport_roundtrip.py --server ../server-26.4.1
Boots a temporary server with tests/harness.py (accepts the EULA, see tests/README.md). Each entity is summoned in
the overworld with NoAI, read with /data get, moved with execute in the_nether run tp (the same Entity.teleport path
as portals) and read again. Keys that change on any move (position, motion, UUID, portal cooldown and similar) are
ignored. Prints OK or the changed keys per case; a change is a candidate, not a bug: a normal save and reload may do
the same. Cases are in CASES below; add the state you want to check.
"""
import argparse, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests"))
from harness import Server

class P:
    def __init__(s,t): s.t=t; s.i=0
    def ws(s):
        while s.i<len(s.t) and s.t[s.i] in ' \n\t': s.i+=1
    def val(s):
        s.ws(); c=s.t[s.i]
        if c=='{':
            s.i+=1; d={}
            while True:
                s.ws()
                if s.t[s.i]=='}': s.i+=1; return d
                k=s.key(); s.ws(); assert s.t[s.i]==':',(s.t[s.i-20:s.i+20]); s.i+=1
                d[k]=s.val(); s.ws()
                if s.t[s.i]==',': s.i+=1
        if c=='[':
            s.i+=1; s.ws()
            if re.match(r'[BIL];',s.t[s.i:s.i+2]): s.i+=2
            l=[]
            while True:
                s.ws()
                if s.t[s.i]==']': s.i+=1; return l
                l.append(s.val()); s.ws()
                if s.t[s.i]==',': s.i+=1
        if c in '"\'':
            q=c; s.i+=1; o=''
            while s.t[s.i]!=q:
                if s.t[s.i]=='\\': s.i+=1
                o+=s.t[s.i]; s.i+=1
            s.i+=1; return o
        m=re.compile(r'[^,\]\}]+').match(s.t,s.i); s.i=m.end(); return m.group(0).strip()
    def key(s):
        s.ws()
        if s.t[s.i] in '"\'': return s.val()
        m=re.compile(r'[A-Za-z0-9_.+\-]+').match(s.t,s.i); s.i=m.end(); return m.group(0)
def parse(t): return P(t).val()
def flat(v,pre=''):
    out={}
    if isinstance(v,dict):
        for k,x in v.items(): out.update(flat(x,f'{pre}.{k}' if pre else k))
    elif isinstance(v,list):
        for i,x in enumerate(v): out.update(flat(x,f'{pre}[{i}]'))
    else: out[pre]=v
    return out

CASES = [
 ("wolf_angry_tame", "minecraft:wolf", "{Owner:[I;1,2,3,4],AngerEndTime:999999L,angry_at:[I;5,6,7,8],CollarColor:3b,equipment:{body:{id:\"minecraft:wolf_armor\",count:1}}}"),
 ("zombie_items", "minecraft:zombie", "{equipment:{mainhand:{id:\"minecraft:iron_sword\",count:1},head:{id:\"minecraft:diamond_helmet\",count:1}},drop_chances:{mainhand:1.0f},CanPickUpLoot:1b,PersistenceRequired:1b}"),
 ("horse_saddled", "minecraft:horse", "{Tame:1b,Temper:50,equipment:{saddle:{id:\"minecraft:saddle\",count:1},body:{id:\"minecraft:iron_horse_armor\",count:1}}}"),
 ("donkey_chest", "minecraft:donkey", "{Tame:1b,ChestedHorse:1b,Items:[{Slot:2b,id:\"minecraft:diamond\",count:5}]}"),
 ("villager", "minecraft:villager", "{VillagerData:{profession:\"minecraft:farmer\",level:3,type:\"minecraft:plains\"},Xp:20,Inventory:[{id:\"minecraft:wheat\",count:7}]}"),
 ("sulfur_cube_block", "minecraft:sulfur_cube", "{equipment:{body:{id:\"minecraft:slime_block\",count:1}}}"),
 ("allay_item", "minecraft:allay", "{equipment:{mainhand:{id:\"minecraft:emerald\",count:1}},Inventory:[{id:\"minecraft:emerald\",count:12}]}"),
 ("fox_item", "minecraft:fox", "{equipment:{mainhand:{id:\"minecraft:sweet_berries\",count:3}}}"),
 ("piglin_barter", "minecraft:piglin", "{Inventory:[{id:\"minecraft:gold_ingot\",count:4}],IsImmuneToZombification:1b}"),
 ("item_frame", "minecraft:item_frame", "{Item:{id:\"minecraft:diamond\",count:1},Facing:1b}"),
 ("chest_minecart", "minecraft:chest_minecart", "{Items:[{Slot:0b,id:\"minecraft:diamond\",count:9}]}"),
 ("armor_stand", "minecraft:armor_stand", "{equipment:{head:{id:\"minecraft:diamond_helmet\",count:1}},ShowArms:1b,Pose:{Head:[10f,0f,0f]}}"),
 ("bee_angry", "minecraft:bee", "{AngerEndTime:999999L,angry_at:[I;5,6,7,8],HasNectar:1b,CannotEnterHiveTicks:500}"),
 ("zombie_villager_curing", "minecraft:zombie_villager", "{ConversionTime:2000,ConversionPlayer:[I;1,2,3,4]}"),
 ("creeper_charged", "minecraft:creeper", "{powered:1b,Fuse:40s,ExplosionRadius:5b}"),
 ("slime_big", "minecraft:slime", "{Size:3}"),
 ("snow_golem_no_pumpkin", "minecraft:snow_golem", "{Pumpkin:0b}"),
 ("axolotl_variant", "minecraft:axolotl", "{Variant:3,FromBucket:1b}"),
 ("frog_variant", "minecraft:frog", "{variant:\"minecraft:cold\"}"),
 ("goat_horns", "minecraft:goat", "{HasLeftHorn:0b,IsScreamingGoat:1b}"),
 ("panda_genes", "minecraft:panda", "{MainGene:\"brown\",HiddenGene:\"lazy\"}"),
 ("parrot_sitting", "minecraft:parrot", "{Owner:[I;1,2,3,4],Sitting:1b,Variant:2}"),
 ("cat_tame", "minecraft:cat", "{Owner:[I;1,2,3,4],CollarColor:5b,variant:\"minecraft:black\"}"),
 ("happy_ghast", "minecraft:happy_ghast", "{equipment:{body:{id:\"minecraft:red_harness\",count:1}}}"),
 ("copper_golem", "minecraft:copper_golem", "{weather_state:\"oxidized\",equipment:{mainhand:{id:\"minecraft:cobblestone\",count:16}}}"),
 ("end_crystal", "minecraft:end_crystal", "{ShowBottom:0b,beam_target:[I;1,2,3]}"),
 ("item", "minecraft:item", "{Item:{id:\"minecraft:diamond\",count:3},PickupDelay:100s,Age:10s,Owner:[I;1,2,3,4],Thrower:[I;1,2,3,4]}"),
 ("tnt", "minecraft:tnt", "{fuse:500s,explosion_power:2.0f}"),
 ("arrow", "minecraft:arrow", "{pickup:2b,crit:1b,PierceLevel:3b,damage:5.0d,NoGravity:1b}"),
 ("area_cloud", "minecraft:area_effect_cloud", "{Radius:3f,Duration:600,potion_contents:{potion:\"minecraft:poison\"},NoGravity:1b}"),
]
IGN = re.compile(r'^(Pos|Motion|Rotation|UUID|PortalCooldown|OnGround|fall_distance|Brain\.memories|FallFlying|HurtTime|DeathTime|Air|Fire|last_hurt|Tags)')

ap = argparse.ArgumentParser()
ap.add_argument("--server"); ap.add_argument("--port", type=int, default=25720)
a = ap.parse_args()
with Server(port=a.port, cache=a.server) as s:
    s.forceload(0, 0); s.cmd("execute in minecraft:the_nether run forceload add 0 0"); time.sleep(3)
    s.cmd("fill -2 98 -2 2 98 2 minecraft:stone")
    s.cmd("execute in minecraft:the_nether run fill -2 98 -2 2 104 2 minecraft:air")
    s.cmd("execute in minecraft:the_nether run fill -2 98 -2 2 98 2 minecraft:stone")
    s.cmd("tick freeze")
    for name, typ, nbt in CASES:
        s.cmd("kill @e[type=!minecraft:player]")
        s.cmd(f"summon {typ} 0.5 99 0.5 {nbt[:-1]},NoAI:1b,Tags:[\"t\"]}}")
        before = " ".join(s.cmd("data get entity @e[tag=t,limit=1]"))
        s.cmd("execute as @e[tag=t] in minecraft:the_nether run tp @s 0.5 99 0.5")
        after = " ".join(s.cmd("data get entity @e[tag=t,limit=1]"))
        try:
            fa = flat(parse(before[before.index("{"):])); fb = flat(parse(after[after.index("{"):]))
        except (ValueError, AssertionError, AttributeError, IndexError):
            print(name, "could not read data:", before[:100], "|", after[:100]); continue
        diff = sorted(k for k in set(fa) | set(fb) if fa.get(k) != fb.get(k) and not IGN.match(k))
        print(name, "OK" if not diff else "CHANGED " + "; ".join(f"{k}: {fa.get(k)} -> {fb.get(k)}" for k in diff[:12]))
