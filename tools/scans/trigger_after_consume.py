import re, sys, pathlib
root = pathlib.Path(sys.argv[1])
for p in root.rglob('*.java'):
    if '/client/' in str(p) or '/data/' in str(p): continue
    L = p.read_text(errors='ignore').split('\n')
    for i, l in enumerate(L):
        m = re.search(r'CriteriaTriggers\.\w+\.trigger\(([^;]*)', l)
        if not m: continue
        args = re.findall(r'\b([a-z]\w*)\b', m.group(1))
        for j in range(i-1, max(i-25, 0), -1):
            if re.search(r'^\s*(public|private|protected)\s.*\(', L[j]): break
            c = re.search(r'\b(\w+)\.(consume|shrink|hurtAndBreak)\(', L[j])
            if c and c.group(1) in args and not re.search(r'\bcopy\(\)', ''.join(L[j:i])):
                print(f"{p.relative_to(root)}:{j+1}->{i+1}: {L[j].strip()[:60]} || {l.strip()[:100]}")
                break
