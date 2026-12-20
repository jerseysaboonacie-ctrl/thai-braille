"""Run with a temporary Chrome profile. All narration is stubbed, never billed."""
import sys
import json
import threading
import time
from pathlib import Path

from run_studio_bench import open_studio

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from serve_classroom import ClassroomServer, ClassroomHandler

assert (ROOT / 'thai_braille_studio.html').read_bytes() == (ROOT / 'release/index.html').read_bytes()
server = ClassroomServer(('127.0.0.1', 0), ClassroomHandler)
threading.Thread(target=server.serve_forever, daemon=True).start()
url = f'http://127.0.0.1:{server.server_port}/'
proc, cd = open_studio(str(ROOT / 'release/index.html'))
js = cd.eval


def check(label, script):
    result = js('(async()=>{' + script + '})()')
    assert result is True, (label, result)
    print('PASS', label)


def wait_for(script):
    for _ in range(100):
        time.sleep(.1)
        try:
            if js(script):
                return
        except RuntimeError:
            pass
    raise AssertionError(script)


try:
    check('standalone HTML and ordinary Thai', """
      const input = translateThaiToBraille('โรงเรียน').braille;
      applyImportedBraille(input);
      return location.protocol === 'file:' && readingText === 'โรงเรียน' && !toolEl('mathMode').value || readingText;
    """)
    cd.call('Page.navigate', url=url)
    wait_for('location.protocol === "http:" && offlineReady && !!navigator.serviceWorker.controller')
    check('only static shell in Cache Storage', """
      const cache = await caches.open((await caches.keys())[0]);
      const paths = (await cache.keys()).map(r=>new URL(r.url).pathname).sort();
      return paths.join(' ') === '/icon-192.png /icon-512.png /icon.svg /index.html /manifest.webmanifest' || paths;
    """)
    def check_brf(label, mode, brf, expected, photo=False):
        check(label, r"""
          const brf = %s;
          openDroppedBrf(new File([brf], 'test.brf'));
          for(let n=0;n<50 && toolEl('brfApply').disabled;n++) await new Promise(r=>setTimeout(r,10));
          toolEl('brfReadingMode').value=%s; toolEl('brfApply').click();
          // Photo drafts join wrapped lines. Always check the BRF layout byte for byte.
          const text = %s ? readingText.replace(/\s/g, '') : readingText.trim();
          return text === %s &&
            unicodeBrailleToBrfAscii(toolEl('mainInputTextarea').value) === brf || readingText;
        """ % (json.dumps(brf), json.dumps(mode), json.dumps(photo), json.dumps(expected)))

    check_brf('short Thai phrases', 'thai', 'SW>SD2\r\nIR]FR2YN\r\nKOVUC,N\r\n', 'สวัสดี\nโรงเรียน\nขอบคุณ')
    examples = ROOT / 'examples'
    for name in ('thai', 'thai-page-4'):
        brf = (examples / (name + '.brf')).read_bytes().decode('ascii')
        draft = (examples / (name + '.txt')).read_text(encoding='utf-8')
        check_brf('photo export ' + name, 'thai', brf, ''.join(draft.split()), photo=True)
    for name, mode in [('nemeth', 'math'), ('ueb', 'ueb')]:
        brf = (examples / (name + '.brf')).read_bytes().decode('ascii')
        check_brf('example file ' + name, mode, brf, '1+2 = 3\n15×4 = 60\n8÷2 = 4\n8 > 2\n2 < 3\n7−4 = 3\n1⁄2\nx²+1')
    check('Nemeth numbers, signs, fractions, powers, grouping and review markers', r"""
      const pairs = [['#1+2 .K #3','1+2 = 3'],['#15@*4 .K #60','15×4 = 60'],
        ['#8./2 .K #4','8÷2 = 4'],['?1/2#','1⁄2'],['?1_/2#','1/2'],['?A+B/C#','(a+b)⁄c'],
        ['#1,000','1,000'],['#3.14','3.14'],['#.25','.25'],['#8 .1 #2','8 > 2'],
        ['#2 "K #3','2 < 3'],['#2 "K: #3','2 ≤ 3'],['#10@0','10%'],['>X^2"+1]','√(x²+1)'],
        ['X^2"+1','x²+1'],['(1+2)@*3','(1+2)×3'],['#1+','[?]'],['?1/2','[?]'],['>2','[?]'],
        ['#1+2\f#3+4','1+2\n\n3+4'],['_% #1+2 _:','1+2']];
      for (const [ascii,want] of pairs) {
        const cells = decodeBrf(ascii, true);
        const read = readClassMath(cells,'nemeth','th');
        if (read.text !== want || read.breakdown.map(e=>e.braille).join('') !== cells) return [ascii, read.text, want];
      }
      return true;
    """)
    check('UEB arithmetic, numeric fraction, exponent, decimal, root, invalid code and dropped file', r"""
      const pairs = [['#A/B','1⁄2'], ['#C4AD','3.14'],[';X;9#B','x²'],['#EJ.0','50%'],
        [';%#I+ "7 #C','√(9) = 3'], ['#A"6','[?]'], ['#1+2 .K #3','[?]']];
      for (const [ascii,expected] of pairs) {
        const result=readClassMath(decodeBrf(ascii,true),'ueb','th');
        if (result.text !== expected) return [ascii,result.text];
      }
      openDroppedBrf(new File(['#A"6#B "7 #C'],'example.brf'));
      for(let n=0;n<50 && toolEl('brfApply').disabled;n++) await new Promise(r=>setTimeout(r,10));
      toolEl('brfReadingMode').value='ueb'; toolEl('brfApply').click();
      return readingText === '1+2 = 3' && toolEl('mathMode').value === 'ueb' || readingText;
    """)
    check('two clean raster worksheets through the real dot reader, with no sample tags', r"""
      const rows = {
        nemeth:['#1+2 .K #3','#15@*4 .K #60','#8./2 .K #4','#8 .1 #2','#2 "K #3','#7-4 .K #3'],
        ueb:['#A"6#B "7 #C','#AE"8#D "7 #FJ','#H"/#B "7 #D','#H @> #B','#B @< #C','#G"-#D "7 #C']
      };
      for(const [code,lines] of Object.entries(rows)){
        toolEl('mathMode').value=code;
        const cells = decodeBrf(lines.join('\n'),true);
        const cv=document.createElement('canvas');cv.width=640;cv.height=456;
        const ctx=cv.getContext('2d');ctx.fillStyle='white';ctx.fillRect(0,0,640,456);
        ctx.fillStyle='#111';
        cells.split('\n').forEach((line,y)=>[...line].forEach((ch,x)=>{
          for(let k=0;k<6;k++)if(ch.charCodeAt() & 1<<k){
            ctx.beginPath();ctx.arc(60+39*x+16*Math.floor(k/3),50+64*y+16*(k%3),5,0,2*Math.PI);ctx.fill();
          }
        }));
        const result=runCanvasObr(cv);
        if(result.detectedBraille!==cells || !result.lowConfidence ||
          result.thaiResult!=='1+2 = 3\n15×4 = 60\n8÷2 = 4\n8 > 2\n2 < 3\n7−4 = 3')return [code,result.thaiResult];
      }
      return true;
    """)
    check('Studio formulas and Thai in marked Nemeth passages', """
      for (const expected of ['1 + 2 = 3','15 × 4 = 60','1/2 + 1/4 = 3/4','x² + y² = z²','H₂O และ CO₂','E = mc²']) {
        const cells = translateThaiToBraille(expected).braille;
        if (readClassMath(cells,'studio','th').text !== expected) return expected;
      }
      const a = translateThaiToBraille('ไทย').braille;
      const cells = a+'⠀'+decodeBrf('_% #1+2 _: ',true)+a;
      const t = readClassMath(cells,'nemeth','th').text;
      return t === 'ไทย 1+2 ไทย' || t;
    """)
    check('BRF dialog through actual math selection, copy with labels and mode reset', """
      openBrfImport();
      toolEl('brfPaste').value = '#1+2 .K #3';
      toolEl('brfPasteAscii').checked = true; previewBrfPaste();
      toolEl('brfReadingMode').value = 'math'; toolEl('brfApply').click();
      if (readingText !== '1+2 = 3') return readingText;
      let copied; writeClipboard = async s => {copied=s;return true};
      toggleInterlinearDisplay(); await copyMainOutput(); toggleInterlinearDisplay();
      applyImportedBraille(translateThaiToBraille('ไทย').braille);
      return copied === '1+2 = 3' && readingText === 'ไทย' && !toolEl('mathMode').value;
    """)
    check('speech consent, dictionary, simulated Azure success/failure, stop', """
      window.deviceLines=[];window.requests=[];window.plays=0;
      Object.defineProperty(window, 'speechSynthesis', {configurable:true,value:{
        getVoices:()=>[{localService:true,lang:'th-TH'}], cancel(){}, speak(u){deviceLines.push(u.text)}
      }});
      window.SpeechSynthesisUtterance = class {constructor(t){this.text=t}};
      window.Audio=class {pause(){} async play(){plays++; this.onended()}};
      window.realFetch=window.fetch;
      window.fetch=async (path,opt)=>{
        requests.push([path,opt.body]);
        return path.endsWith('status') ? Response.json({configured:true})
          : new Response(new Blob(['stub']),{headers:{'Content-Type':'audio/mpeg'}});
      };
      setTranslationDirection('thaiToBraille');
      toolEl('thaiInputTextarea').value = 'ทดสอบ พ.ศ. 2569'; handleThaiInputChange(true);
      toolEl('pronunciationRules').value='ทดสอบ = ทด สอบ'; saveVoiceRules();
      await speakMainOutput();
      if (requests.length || deviceLines[0] !== 'ทด สอบ พุทธศักราช 2569') return [requests,deviceLines];
      toolEl('usePremwadee').checked = true; await speakMainOutput();
      if (requests.length !== 2 || plays !== 1 || JSON.parse(requests[1][1]).text !== deviceLines[0]) return [requests,plays];
      window.fetch=async path=>path.endsWith('status') ? Response.json({configured:true}) : new Response('',{status:503});
      await speakMainOutput(); stopNarration();
      if (deviceLines.length !== 2 || !toolEl('stopVoice').hidden) return deviceLines;
      window.fetch=realFetch;
      return toolEl('thaiInputTextarea').value === 'ทดสอบ พ.ศ. 2569' &&
        pronunciation('x² + 1 = 2',true) === 'x ยกกำลัง 2 บวก 1 เท่ากับ 2';
    """)
    check('typing debounce, anonymous CSV, private text confirmation and deletion', """
      flushTyping(); appStorage.removeItem(eventKey);
      const ta = toolEl('thaiInputTextarea');
      for(const word of ['ข้อมูล', 'ข้อมูลลับ']) { ta.value = word; ta.dispatchEvent(new Event('input')); }
      await new Promise(r=>setTimeout(r,1100));
      const rows = eventHistory();
      if (rows.length !== 1 || rows[0].kind !== 'thai') return rows;
      window.saved={};classDownload=(name,type,data)=>saved[name]=data;
      exportActivity();
      if (saved['diamond-activity.csv'].includes(ta.value)) return false;
      openClassTools('sample');
      await manageSamples('save'); await manageSamples('count');
      if (toolEl('sampleTotals').textContent !== '0 / 20') return false;
      toolEl('sampleText').value='ตัวอย่าง'; toolEl('consentSample').checked=true;
      await manageSamples('save'); await manageSamples('export');
      const sample=JSON.parse(saved['reviewed-samples.json'])[0];
      window.confirm=()=>true;await manageSamples('clear');
      toolEl('classTools').close();
      return sample.text === 'ตัวอย่าง' && sample.elapsedMs === rows[0].elapsedMs &&
        toolEl('sampleTotals').textContent === '0 / 20' && ta.value === 'ข้อมูลลับ';
    """)
    check('upload, second photo, camera and modal file logged once each, masked photo consent, opt-out', """
      const cv=document.createElement('canvas'); cv.width=150; cv.height=100;
      const ctx=cv.getContext('2d');ctx.fillStyle='white';ctx.fillRect(0,0,150,100);
      const file=new File([await new Promise(r=>cv.toBlob(r))],'private-name.png',{type:'image/png'});
      appStorage.removeItem(eventKey);
      const wait=async n=>{for(let i=0;i<100 && eventHistory().length<n;i++)await new Promise(r=>setTimeout(r,20))};
      processIncomingImageFile(file); await wait(1);
      if (eventHistory()[0]?.status !== 'unreadable') return eventHistory();
      const original=runCanvasObr;
      runCanvasObr=()=>({detectedBraille:'⠛',detectedLang:'th',thaiResult:'ก',unrecoverable:false});
      processIncomingImageFile(file); await wait(2);
      processIncomingImageFile(file,readingText); await wait(3);
      scanModalPhoto(cv);
      loadModalImageFile(file); await wait(5);
      applyModalResultToStudio();
      const rows=eventHistory();
      if(rows.map(e=>e.kind).join()!=='upload,upload,compare,camera,camera-file' ||
         rows.some(e=>Object.keys(e).length!==3 || e.elapsedMs<0))return rows;
      openClassTools('sample');
      const canvas=toolEl('sampleCanvas');
      const bounds=canvas.getBoundingClientRect();
      canvas.setPointerCapture=()=>{};
      canvas.onpointerdown({clientX:bounds.x,clientY:bounds.y});
      canvas.onpointerup({clientX:bounds.right,clientY:bounds.bottom});
      if(canvas.getContext('2d').getImageData(1,1,1,1).data[0]!==0)return false;
      toolEl('consentSample').checked=true;await manageSamples('save');await manageSamples('export');
      toolEl('classTools').close();
      const photo=JSON.parse(saved['reviewed-samples.json'])[0];
      await manageSamples('clear');
      setRecording(false); scanModalPhoto(cv); setRecording(true);
      runCanvasObr=original;
      return eventHistory().length===5 && !localStorage.getItem(eventKey).includes('private-name')
        && photo.photoJpeg.startsWith('data:image/jpeg;base64,') && Object.keys(photo).length===4;
    """)
    cd.call('Network.enable')
    cd.call('Network.emulateNetworkConditions', offline=True, latency=0, downloadThroughput=0, uploadThroughput=0)
    cd.call('Network.setCacheDisabled', cacheDisabled=True)
    cd.call('Page.navigate',url=url+'index.html?offline-test=1')
    wait_for("location.search === '?offline-test=1' && typeof applyImportedBraille === 'function' && !navigator.onLine")
    check('offline navigation, BRF decoding, device speech, event retention', """
      window.fetch=()=>{throw Error('unexpected network')};
      applyImportedBraille(decodeBrf('?1/2#',true),true);
      let utterance='';
      Object.defineProperty(window,'speechSynthesis',{value:{cancel(){},speak(u){utterance=u.text},getVoices:()=>[]}});
      toolEl('usePremwadee').checked=true; await speakMainOutput();
      return readingText==='1⁄2' && utterance==='1 ส่วน 2' && eventHistory().length===6 || [readingText,utterance,eventHistory()];
    """)
finally:
    proc.terminate()
    proc.wait()
    server.shutdown()
    server.server_close()
