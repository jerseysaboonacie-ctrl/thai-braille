"""Self-check for obrGridBeats: which of two grids fitted to one photo the reader keeps.
Each case is (dots explained, dots the filter believes) for two grids recorded on practice photos; the first must win."""
import sys, os, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tests'))
import run_studio_bench as B
CASES = [
    ((356, 242), (1035, 225), 'true grid against a table pattern with three times the dots'),
    ((200, 103), (530, 109), 'true grid against a finer wrong grid'),
    ((885, 433), (1116, 435), 'true grid against one that runs on into a shadow edge'),
    ((357, 270), (357, 168), 'same dots, cells half the true size'),
    ((906, 748), (630, 507), 'bigger grid whose extra dots are real'),
    ((583, 514), (579, 514), 'near tie: more dots wins as before'),
]
proc, cdp = B.open_studio(os.environ.get('HTML', os.path.join(ROOT, 'thai_braille_studio.html')))
try:
    got = json.loads(cdp.eval("JSON.stringify(%s.map(([a, b]) => [obrGridBeats({good: a[0], nb: a[1]}, {good: b[0], nb: b[1]}), obrGridBeats({good: b[0], nb: b[1]}, {good: a[0], nb: a[1]})]))" % json.dumps([[a, b] for a, b, _ in CASES])))
finally:
    proc.terminate()
bad = 0
for (a, b, why), g in zip(CASES, got):
    if g != [True, False]: bad += 1; print('FAIL', a, 'should beat', b, '-', why, g)
print(f'{len(CASES) - bad}/{len(CASES)} pass')
sys.exit(1 if bad else 0)
