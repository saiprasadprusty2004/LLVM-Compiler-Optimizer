import subprocess,json,time,random,statistics
from pathlib import Path
folder=Path('out/diffusion-512')
names=['baseline','optimized','o2','combined','clang-direct']
rng=random.Random(723)
expected=(folder/'baseline.stdout').read_bytes()
def run(name):
    start=time.perf_counter_ns()
    p=subprocess.run([str(folder/(name+'.exe')),'512','7'],capture_output=True,stdin=subprocess.DEVNULL,timeout=60,check=True)
    ms=(time.perf_counter_ns()-start)/1e6
    assert p.stdout==expected and not p.stderr
    return ms
for n in names: run(n)
rounds=[]
for batch in range(4):
    order=rng.sample(names,len(names))
    for i in rng.sample(range(5),5):
        seq=order[i:]+order[:i]
        rounds.append({n:run(n) for n in seq})
report={'method':'20 measured rounds following one warm-up per binary. Four randomized blocks with all five starting positions. Wall clock includes process startup and output capture.','arguments':[512,7],'command':'clang++ -O2 -std=c++20 benchmarks/diffusion.cpp','output':expected.decode().strip(),'rounds_ms':rounds}
(folder/'repeat.json').write_text(json.dumps(report,indent=2))
for n in names:
    s=[r[n] for r in rounds]
    print(n,statistics.median(s),statistics.quantiles(s,n=4,method='inclusive'))
