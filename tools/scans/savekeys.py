import re, sys, pathlib
root = pathlib.Path(sys.argv[1])
W = re.compile(r'\b(?:output|out|tag|valueOutput|compound)\.(?:put\w*|store\w*|child|childrenList|list)\(\s*"([^"]+)"')
R = re.compile(r'\b(?:input|in|tag|valueInput|compound)\.(?:get\w*|read\w*|child\w*|list\w*|contains\w*)\(\s*"([^"]+)"')
def bodies(text, names):
    out = {}
    for n in names:
        for m in re.finditer(r'(?:void|boolean)\s+' + n + r'\s*\([^)]*\)\s*\{', text):
            i = m.end(); depth = 1
            while depth and i < len(text):
                depth += {'{':1,'}':-1}.get(text[i],0); i += 1
            out.setdefault(n, []).append((text[m.start():i], text[:m.start()].count('\n')+1))
    return out
for p in sorted(root.rglob('*.java')):
    s = str(p)
    if '/client/' in s or '/datafix/' in s: continue
    t = p.read_text(errors='ignore')
    if 'ValueOutput' not in t: continue
    b = bodies(t, ['addAdditionalSaveData','readAdditionalSaveData','saveAdditional','loadAdditional'])
    for wn, rn in (('addAdditionalSaveData','readAdditionalSaveData'),('saveAdditional','loadAdditional')):
        if wn not in b or rn not in b: continue
        w = {k:ln for body,ln in b[wn] for k in W.findall(body)}
        r = {k:ln for body,ln in b[rn] for k in R.findall(body)}
        only_w = set(w)-set(r); only_r = set(r)-set(w)
        if only_w or only_r:
            print(f"{p.relative_to(root)}  write@{b[wn][0][1]} read@{b[rn][0][1]}  written-not-read={sorted(only_w)} read-not-written={sorted(only_r)}")
