"""Self-check for braille->Thai vowel reordering. Braille written the way real Thai braille does it."""
import sys, os, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tests'))
import run_studio_bench as B
CASES = {
 '⠎⠔⠻⠎⠗⠩⠍': 'ส่งเสริม', '⠚⠪⠻\n⠎⠝⠩⠊⠥⠗⠻⠛⠡⠗': 'จึง\nเสนอโครงการ', '⠾⠑⠔⠯⠗⠁⠋⠾⠠⠎': 'ทั่วประเทศ',
 '⠥⠗⠕⠧⠥⠗⠑': 'ครอบครัว', '⠯⠗⠁⠎⠻⠥⠴⠅⠕⠻': 'ประสงค์ของ', '⠠⠼⠁⠲⠀⠹⠟⠔': '๑. เพื่อ', '⠼⠉⠲⠁⠙': '3.14',
 '⠝⠜⠛⠗⠷⠝': 'นักเรียน', '⠊⠗⠻⠗⠷⠝': 'โรงเรียน', '⠇⠣⠁': 'และ', '⠗⠟⠔⠻': 'เรื่อง', '⠅⠖⠲': 'เข้า',
 '⠯⠇⠷⠔⠝': 'เปลี่ยน', '⠥⠗⠟⠔⠻': 'เครื่อง', '⠓⠍⠟⠝': 'เหมือน', '⠹⠗⠕⠁': 'เพราะ', '⠙⠩⠝': 'เดิน',
 'ธ⠩': 'เธอ', '⠹⠩⠔⠍': 'เพิ่ม', '⠳⠊⠁⠶': 'โต๊ะ', '⠱⠳⠳⠩⠇': 'ไตเติล', '⠱⠍⠔⠯⠇⠷⠔⠝': 'ไม่เปลี่ยน',
 '⠾⠉⠛⠗⠟⠔⠻': 'ทุกเรื่อง', '⠕⠽⠡⠛⠗⠷⠝': 'อยากเรียน', '⠥⠝⠛⠇⠷⠙': 'คนเกลียด', '⠚⠗⠩ญ': 'เจริญ',
 '⠙⠲⠡⠝': 'ด้าน', '⠥⠵⠧⠕⠛⠇⠖⠔': 'คำบอกเล่า', '⠹⠟⠔⠯⠇⠷⠔⠝': 'เพื่อเปลี่ยน', '⠥⠕⠇⠫⠆⠇⠙⠴': 'คอลฟีลด์',
 '⠼⠃⠚⠂⠚⠚⠚⠀⠥⠝': '20,000 คน', '⠠⠼⠁⠂⠃⠉⠙': '๑,๒๓๔',
 '⠼⠁⠂⠃⠉⠙⠂⠑⠋⠛⠲⠓⠊': '1,234,567.89',
 '⠙⠆⠂': 'ดีๆ', '⠼⠁⠚⠂⠀⠥⠝': '10ๆ คน', '⠼⠁⠚⠂⠚⠚': '10ๆจจ',
 '⠯⠗⠁⠊⠽⠬⠝⠴⠾⠡⠻⠕⠲⠕⠍': 'ประโยชน์ทางอ้อม',
 '⠕⠡⠚⠡⠗⠽⠴⠾⠆⠔': 'อาจารย์ที่',
 '⠴⠾⠝⠡⠥⠡⠗': 'ธนาคาร', '⠹⠉⠴⠾': 'พุธ',
}
WRAPS = {
 '⠼⠁⠚⠚⠂⠚⠚⠚\n⠙⠆': '100,000 ดี',
 '⠼⠁⠚⠚⠂⠚⠚⠚\n⠛⠁': '100,000 กะ',
}
proc, cdp = B.open_studio(os.environ.get('HTML', os.path.join(ROOT, 'thai_braille_studio.html')))
try:
    got = json.loads(cdp.eval("JSON.stringify(%s.map(b => translateBrailleToThai(b.replace(/[ก-ฮ]/g, c => translateThaiToBraille(c).braille)).thai))" % json.dumps(list(CASES), ensure_ascii=False)))
    wrapped = json.loads(cdp.eval("JSON.stringify(%s.map(b => readPhotoTranslation(b, 'th', 'th').text))" % json.dumps(list(WRAPS), ensure_ascii=False)))
finally:
    proc.terminate()
bad = 0
for (b, want), g in zip(CASES.items(), got):
    if g != want: bad += 1; print('FAIL', b, 'want', repr(want), 'got', repr(g))
for (b, want), g in zip(WRAPS.items(), wrapped):
    if g != want: bad += 1; print('FAIL wrap', b, 'want', repr(want), 'got', repr(g))
total = len(CASES) + len(WRAPS)
print(f'{total - bad}/{total} pass')
sys.exit(1 if bad else 0)
