import re, sys, pathlib
root = pathlib.Path(sys.argv[1])
pat_consume = re.compile(r'\b(\w+)\.(consume|shrink|hurtAndBreak|consumeAndReturn)\(')
for p in root.rglob('*.java'):
    if '/client/' in str(p): continue
    lines = p.read_text(errors='ignore').split('\n')
    for i, l in enumerate(lines):
        for m in pat_consume.finditer(l):
            v = m.group(1)
            if v in ('this','super','dispensed','stack') and m.group(2)!='consume': pass
            for j in range(i+1, min(i+8, len(lines))):
                lj = lines[j]
                if re.search(r'^\s*(public|private|protected)\s', lj): break
                if re.search(rf'\b{v}\s*=', lj): break
                hit = re.search(rf'(ITEM_USED\.get\({v}\.getItem\(\)\)|\.trigger\([^;]*\b{v}\b[^;]*\)|{v}\.getItem\(\)|{v}\.is\()', lj)
                if hit:
                    print(f"{p.relative_to(root)}:{i+1}->{j+1}: {l.strip()[:70]} || {lj.strip()[:110]}")
                    break
