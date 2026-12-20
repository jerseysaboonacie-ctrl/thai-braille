"""
tests/run_studio_bench.py
Runs every benchmark photo through the REAL app (thai_braille_studio.html) in headless Chrome:
the same steps as dropping a photo in the Image tab -> runCanvasObr() -> the Braille is put in the
input box -> handleMainInputChange() -> we read the text the teacher actually sees on screen.

Usage: python tests/run_studio_bench.py [dataset_dir] [out_json] [html]
"""
import base64
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

import websocket

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
PORT = int(os.environ.get('CDP_PORT', 9333))

JS_RUN = r"""
(async (b64) => {
  const img = new Image();
  await new Promise((ok, bad) => { img.onload = ok; img.onerror = bad; img.src = 'data:image/jpeg;base64,' + b64; });
  const cv = document.createElement('canvas');
  if (typeof drawScanPhoto === 'function') {
    drawScanPhoto(cv, img);
  } else {
    cv.width = img.naturalWidth; cv.height = img.naturalHeight;
    cv.getContext('2d').drawImage(img, 0, 0);
  }
  const t0 = performance.now();
  const res = runCanvasObr(cv);
  const ms = performance.now() - t0;
  let shown = '';
  if (res && !res.unrecoverable && res.detectedBraille) {
    if (typeof applyObrBrailleToStudio === 'function') {
      applyObrBrailleToStudio(res.detectedBraille, res.detectedLang);
    } else {
      setTranslationDirection('brailleToThai');
      document.getElementById('mainInputTextarea').value = res.detectedBraille;
      handleMainInputChange();
    }
    shown = document.getElementById('mainResultDisplay').textContent;
  }
  return JSON.stringify({unrecoverable: !!(res && res.unrecoverable), confidence: res ? res.confidence : 0,
    lowConfidence: !!(res && res.lowConfidence), braille: res ? (res.detectedBraille || '') : '',
    lang: res ? res.detectedLang : null, orientation: res ? res.detectedOrientation : null,
    shown, ms: Math.round(ms)});
})
"""


class CDP:
    def __init__(self, ws_url):
        self.ws = websocket.create_connection(ws_url, timeout=300, suppress_origin=True)
        self.i = 0

    def call(self, method, **params):
        self.i += 1
        self.ws.send(json.dumps({'id': self.i, 'method': method, 'params': params}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get('id') == self.i:
                if 'error' in msg:
                    raise RuntimeError(msg['error'])
                return msg['result']

    def eval(self, expr):
        r = self.call('Runtime.evaluate', expression=expr, awaitPromise=True, returnByValue=True)
        if 'exceptionDetails' in r:
            raise RuntimeError(r['exceptionDetails'].get('exception', {}).get('description', r['exceptionDetails']))
        return r['result'].get('value')


def open_studio(html):
    prof = tempfile.mkdtemp(prefix='chrome-bench-')
    proc = subprocess.Popen([CHROME, '--headless=new', f'--remote-debugging-port={PORT}', f'--user-data-dir={prof}',
                             '--no-first-run', '--disable-gpu', '--allow-file-access-from-files', 'about:blank'],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            try:
                with urllib.request.urlopen(f'http://127.0.0.1:{PORT}/json', timeout=2) as response:
                    tabs = json.load(response)
                page = next(t for t in tabs if t['type'] == 'page')
                break
            except (OSError, ValueError, StopIteration) as exc:
                last_error = exc
                time.sleep(0.2)
        else:
            raise RuntimeError(f"Chrome CDP is unavailable on port {PORT}: {last_error}") from last_error
        cdp = CDP(page['webSocketDebuggerUrl'])
        cdp.call('Page.enable')
        cdp.call('Runtime.enable')
        cdp.call('Page.navigate', url='file://' + os.path.abspath(html))
        for _ in range(150):
            time.sleep(0.2)
            if cdp.eval("document.readyState === 'complete' && typeof runCanvasObr === 'function'"):
                return proc, cdp
        raise RuntimeError(f"Chrome did not finish opening {html}")
    except BaseException:
        proc.terminate()
        proc.wait()
        raise


def lev(a, b):
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


CONDITIONS = {  # same definitions as the round-2 report
    'faint': lambda l: l['emboss'] < 0.8, 'strong': lambda l: l['emboss'] >= 1.0,
    'overhead': lambda l: l['light_el'] > 55, 'side_light': lambda l: l['light_el'] < 45,
    'interpoint': lambda l: l['interpoint'], 'desk': lambda l: 'desk_border' in l,
    'hand_shadow': lambda l: 'shadow' in l, 'perspective': lambda l: l['perspective'] > 0.03,
    'tilt': lambda l: abs(l['rotation_deg']) > 2, 'blur': lambda l: 'blur_sigma' in l,
}



def conditions_of(lab):
    out = []
    for k, f in CONDITIONS.items():
        try:
            if f(lab): out.append(k)
        except KeyError:  # real photos carry no simulation metadata
            pass
    return out


def score(lab, r):
    gt_b = '\n'.join(lab['braille_lines'])
    det_b = '\n'.join(l.rstrip('⠀ ') for l in r['braille'].replace(' ', '⠀').strip('\n').split('\n'))
    gt_t = lab['thai_text']
    shown = r['shown']
    ns = lambda s: ''.join(s.split())
    gt_ns = ns(gt_t)
    cell_acc = max(0.0, 1 - lev(det_b, gt_b) / max(1, len(gt_b))) if det_b else 0.0
    thai_acc = max(0.0, 1 - lev(ns(shown), gt_ns) / max(1, len(gt_ns))) if shown else 0.0
    return dict(
        file=lab['file'], size=lab['size'], n_lines=len(lab['braille_lines']), n_cells=lab['n_cells'],
        rejected=r['unrecoverable'], low_conf=r['lowConfidence'], confidence=r['confidence'], lang=r.get('lang'),
        lines_detected=len(det_b.split('\n')) if det_b else 0,
        cell_acc=round(cell_acc, 4), thai_char_acc=round(thai_acc, 4),
        exact_letters=bool(shown) and ns(shown) == gt_ns,
        # paragraph formatting: letters exact AND shown as one paragraph (no stray Braille line breaks)
        exact_text=bool(shown) and ns(shown) == gt_ns and '\n' not in shown.strip(),
        has_line_breaks='\n' in shown.strip(), double_spaces='  ' in shown,
        conditions=conditions_of(lab),
        ms=r['ms'], gt_text=gt_t, shown=shown, crashed=bool(r.get('crashed')),
    )


def summarize(rows):
    n = len(rows)
    acc = [r for r in rows if not r['rejected']]
    mean = lambda xs: round(100 * sum(xs) / max(1, len(xs)), 2)
    by = {}
    for s in ('label', 'short', 'page'):
        g = [r for r in rows if r['size'] == s]
        by[s] = dict(n=len(g), thai_char_acc=mean([r['thai_char_acc'] for r in g]),
                     cell_acc=mean([r['cell_acc'] for r in g]),
                     exact_letters=mean([r['exact_letters'] for r in g]))
    return dict(
        images=n, cells=sum(r['n_cells'] for r in rows), lines=sum(r['n_lines'] for r in rows),
        rejected=sum(r['rejected'] for r in rows), low_confidence=sum(r['low_conf'] for r in rows),
        detected_as_english=sum(r['lang'] == 'en' for r in rows),
        mean_cell_acc_all=mean([r['cell_acc'] for r in rows]),
        mean_thai_char_acc_all=mean([r['thai_char_acc'] for r in rows]),
        mean_thai_char_acc_accepted=mean([r['thai_char_acc'] for r in acc]),
        exact_letters_pct=mean([r['exact_letters'] for r in rows]),
        exact_text_pct=mean([r['exact_text'] for r in rows]),
        thai_char_acc_ge_95_pct=mean([r['thai_char_acc'] >= 0.95 for r in rows]),
        line_count_correct_pct=mean([r['lines_detected'] == r['n_lines'] for r in rows]),
        output_with_line_breaks=sum(r['has_line_breaks'] for r in acc),
        median_ms=sorted(r['ms'] for r in rows)[n // 2], crashes=sum(r['crashed'] for r in rows),
        by_size=by,
        by_condition={k: dict(n=len(g), thai_char_acc=mean([r['thai_char_acc'] for r in g]))
                      for k in CONDITIONS for g in [[r for r in rows if k in r.get('conditions', ())]]},
    )


def main():
    ds = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'dev')
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, 'results', 'bench.json')
    html = sys.argv[3] if len(sys.argv) > 3 else os.path.join(ROOT, 'thai_braille_studio.html')
    labels = json.load(open(os.path.join(ds, 'labels.json'), encoding='utf-8'))[:int(os.environ.get('LIMIT', 10**9))]
    proc, cdp = open_studio(html)
    rows = []
    try:
        for k, lab in enumerate(labels):
            b64 = base64.b64encode(open(os.path.join(ds, lab['file']), 'rb').read()).decode()
            try:
                r = json.loads(cdp.eval(JS_RUN.strip() + f'("{b64}")'))
            except Exception as e:  # browser/tab crash: count as a failed read, restart, keep going
                print(f"CRASH on {lab['file']}: {e}", flush=True)
                proc.terminate(); proc.wait()
                proc, cdp = open_studio(html)
                r = dict(unrecoverable=True, confidence=0, lowConfidence=False, braille='', shown='', ms=0, crashed=True)
            rows.append(score(lab, r))
            if k % 20 == 0:
                print(f"[{k}/{len(labels)}] {lab['file']} cell={rows[-1]['cell_acc']} thai={rows[-1]['thai_char_acc']}", flush=True)
    finally:
        proc.terminate()
    summ = summarize(rows)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(dict(summary=summ, rows=rows), open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps(summ, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
