"""Exercise BRF import/export in the real Studio page."""
import sys
from pathlib import Path

from run_studio_bench import open_studio

ROOT = Path(__file__).resolve().parents[1]
HTML = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'thai_braille_studio.html'
proc, cdp = open_studio(str(HTML))


def run(js):
    return cdp.eval(js)


try:
    assert run(r"""(() => {
      // In Unicode cell-mask order. The 45 cell (^) used to export as ~.
      const ascii = " A1B'K2L@CIF/MSP\"E3H9O6R^DJG>NTQ,*5<-U8V.%[$+X!&;:4\\0Z7(_?W]#Y)=";
      const braille = Array.from({length:64}, (_, i) => String.fromCharCode(0x2800 + i)).join('');
      return decodeBrf(ascii.toLowerCase(), true) === braille &&
        unicodeBrailleToBrfAscii(braille) === ascii &&
        unicodeBrailleToBrfAscii(decodeBrf(' a \r\nb\rc\n\fd ', true)) === ' A \r\nB\r\nC\r\n\fD ' &&
        decodeBrf('\uFEFF⢿ ⠁\r\n\f⠂') === '⢿⠀⠁\n\f⠂';
    })()"""), 'Standard mapping, case, line/page breaks, or Unicode roundtrip'

    assert run(r"""(() => {
      const throws = f => { try { f(); return false; } catch { return true; } };
      return throws(() => decodeBrf('HELLO')) &&
        throws(() => decodeBrf('⠁plain text', true)) &&
        throws(() => decodeBrf('ภาษาไทย', true)) &&
        throws(() => decodeBrf('X\0Y', true)) &&
        throws(() => decodeBrf(' \n\r\f⠀', true)) &&
        throws(() => unicodeBrailleToBrfAscii('⢿'));
    })()"""), 'Strict rejection of ordinary paste, unsupported characters, empty and binary data'

    assert run(r"""(async () => {
      const g = id => document.getElementById(id);
      openBrfImport();
      const input = g('brfFileInput');
      const file = async (name, contents) => {
        const transfer = new DataTransfer();
        transfer.items.add(new File([contents], name));
        input.files = transfer.files;
        await loadBrfFile(input);
      };
      await file('empty.brf', '');
      if (!g('brfApply').disabled || !g('brfStatus').textContent.includes('ไม่พบ')) return false;
      await file('binary.brf', new Uint8Array([255, 0, 254]));
      if (!g('brfApply').disabled || !g('brfStatus').textContent.includes('เปิดไฟล์ไม่ได้')) return false;
      await file('large.brf', 'A'.repeat(65537));
      if (!g('brfApply').disabled || !g('brfStatus').textContent.includes('64 KB')) return false;
      await file('ordinary.txt', 'Hello');
      if (!g('brfApply').disabled) return false;
      await file('student.BRF', ' s>SMF2  \r\n\fS>SMF2');
      if (g('brfApply').disabled || !g('brfPreview').textContent.startsWith('⠀⠎⠜⠎⠍⠋⠆⠀⠀')) return false;
      const expected = '⠀⠎⠜⠎⠍⠋⠆⠀⠀\n\f⠎⠜⠎⠍⠋⠆';
      g('brfApply').click();
      if (g('brfImportDialog').open || currentDirection !== 'brailleToThai' ||
          g('mainInputTextarea').value !== expected) return false;
      const create = URL.createObjectURL;
      const click = HTMLAnchorElement.prototype.click;
      let download;
      try {
        URL.createObjectURL = blob => { download = blob; return 'blob:brf-test'; };
        HTMLAnchorElement.prototype.click = () => {};
        exportToBrfFile();
        return await download?.text() === ' S>SMF2  \r\n\fS>SMF2';
      } finally {
        URL.createObjectURL = create;
        HTMLAnchorElement.prototype.click = click;
      }
    })()"""), 'File validation and transfer to the Braille-to-Thai input'

    assert run(r"""(() => {
      const g = id => document.getElementById(id);
      openBrfImport();
      g('brfPaste').value = 'A';
      previewBrfPaste();
      if (!g('brfApply').disabled) return false;
      g('brfPasteAscii').checked = true;
      previewBrfPaste();
      if (g('brfApply').disabled) return false;
      g('brfReadingMode').value = 'math';
      const original = applyImportedBraille;
      let applied;
      try {
        applyImportedBraille = (...args) => applied = args;
        g('brfApply').click();
        if (applied[0] !== '⠁' || applied[1] !== true) return false;
        openBrfImport();
        g('brfPaste').value = '⠃';
        previewBrfPaste();
        g('brfReadingMode').value = 'studio';
        g('brfApply').click();
        return applied[0] === '⠃' && applied[1] === 'studio';
      } finally {
        applyImportedBraille = original;
      }
    })()"""), 'Explicit ASCII paste and math selection'

    assert run(r"""(async () => {
      const g = id => document.getElementById(id);
      openBrfImport();
      let finish;
      const stale = loadBrfFile({value:'chosen', files:[{
        name:'slow.brf', size:1, arrayBuffer:() => new Promise(resolve => finish = resolve)
      }]});
      g('brfImportDialog').close();
      openBrfImport();
      g('brfPaste').value = '⠃';
      previewBrfPaste();
      finish(new TextEncoder().encode('A').buffer);
      await stale;
      g('brfImportDialog').close();
      return brfImportCells === '⠃';
    })()"""), 'A file that finishes late cannot overwrite a newer import preview'

    print('Passed BRF mapping, validation, file transfer, and math selection checks')
finally:
    proc.terminate()
    proc.wait()
