# ThaiBraille classroom guide

## Read a student's file

1. Choose **เปิดไฟล์เบรลล์ .brf** or drag a BRF file onto the reader. For clipboard text, paste into the dialog. Tick ASCII BRF only if the typing tool exported Braille ASCII.
2. Check the preview. Select **เบรลล์ไทย** for Thai text, **Nemeth** or **UEB** for a math sheet, or **Studio** for the app's own formula presets. Ask which code the notetaker used if uncertain.
3. Confirm and check the result with the student before marking. The selector beside the offline indicator lets you change the reading without changing any dots. Select **ข้อความทั่วไป** for the next ordinary page.

Try [page 2](examples/thai.brf) or [page 4](examples/thai-page-4.brf) in Thai mode. Both files contain cells detected in [these real photos](examples/README.md). The BRF files keep the photographed line breaks and blank cells. The photo reader joins wrapped lines into paragraphs. The separate [Nemeth](examples/nemeth.brf) and [UEB](examples/ueb.brf) practice files both start with 1+2 = 3.

The reader accepts six-dot [Braille ASCII](https://github.com/liblouis/liblouis/blob/master/tables/en-us-brf.dis) in .brf files and UTF-8 Unicode Braille in .brf, .brl or .txt files, up to 64 KiB. It preserves padding, line breaks and form feeds in the source. Export uses uppercase Braille ASCII and CRLF. Eight-dot cells cannot be exported as six-dot BRF. Use a notetaker's BRF export for proprietary file types.

## Math

For a photo, select the code **before scanning**. For a file, choose it in the import dialog. Use one complete expression per line. Choose plain text for normal Thai work. Some Thai letters and math signs share the same dots.

The supported subset covers arithmetic, comparisons, decimals, simple fractions, percent, parentheses, variables, numeric powers and square roots. The readers use [Nemeth 2022](https://www.brailleauthority.org/sites/default/files/2025-01/Nemeth_2022-2.pdf) and [UEB 2024, section 11](https://iceb.org/wp-content/uploads/2025/10/Rules-of-Unified-English-Braille-2024.pdf#page=209). For mixed Thai and Nemeth text in a file or manual entry, surround formulas with ⠸⠩ and ⠸⠱. The original Thai-to-Braille presets use Studio shorthand. In that shorthand / can mean either a fraction or division.

A [?] marks an expression the parser could not read. Check every formula, including ones without that marker. A missed dot can change one valid number into another. Advanced notation, stacked layouts across multiple lines and general mixed worksheets are outside this subset. For embossed math, prefer a direct BRF export. Two clean computer-rendered worksheets passed in testing, but all three simulated embossed worksheets were rejected. Real embossed math sheets and physical notetakers still need classroom testing.

## Use offline

Open **http://127.0.0.1:8000/** in the same browser you will use later. Wait for **✓ พร้อมใช้ออฟไลน์**. The service worker saves only the app, manifest and icons. Test a reload without internet before class. Browser storage can be cleared. Keep a copy of [the standalone HTML](thai_braille_studio.html) as a backup. Direct file opening supports local reading. Camera access, storage, clipboard and available voices depend on the browser. Use the photo picker if needed.

To restart the local app from this folder, run the following command in Terminal. Leave that terminal open. The server listens only on this Mac.

```sh
../.venv/bin/python -B serve_classroom.py --port 8000
```

## Listen in Thai

For offline narration install a Thai system voice on the device and test **ฟังเสียง**. In **เสียงอ่าน**, enter one pronunciation per line, such as `พ.ศ. = พุทธศักราช`, then choose **บันทึกคำอ่าน**. These literal replacements apply only to narration. They are saved in this browser. Avoid names and private material. The voice can still mispronounce words.

For optional [Microsoft Premwadee](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/language-support?tabs=tts), a teacher or administrator needs a Speech resource and its region and key. Azure usage may incur charges. The local Python server calls [Azure Speech REST](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/rest-text-to-speech) with escaped text, the th-TH-PremwadeeNeural voice and a slightly slower speaking rate. Keep the key out of HTML, Git, shared terminals and messages.

To try speech while the original server is running, use this additional command in macOS Terminal from the same folder. It reads the key without displaying it. Open **http://127.0.0.1:8001/**. Use port 8000 instead once that port is free. Different ports have separate browser storage.

```zsh
(
  read "AZURE_SPEECH_REGION?Azure Speech region, for example southeastasia: "
  read -s "AZURE_SPEECH_KEY?Azure Speech key (hidden): "
  echo
  export AZURE_SPEECH_REGION AZURE_SPEECH_KEY
  ../.venv/bin/python -B serve_classroom.py --port 8001
)
```

Enable Premwadee in **เสียงอ่าน** only with permission. Press **ฟังเสียง**. The words to speak go to Microsoft through the local server. Photos, logs and saved samples are excluded. The switch resets on reload. The device voice is used offline or if the service fails. Live pronunciation was not tested without Azure credentials.

## Diamond Challenge

**สถิติในเครื่อง** shows this browser's latest 2,000 events. Turn recording off, clear statistics or download the CSV there. It contains only input type, status and elapsed milliseconds. No filenames, dates, names, text, pictures or device identifiers are included. Nothing is sent to an analytics service.

- Photo time starts at accepted file selection or camera capture and ends when the result is populated, before browser paint. It includes image decoding. A comparison is a second attempt. Applying a camera result does not count twice.
- A draft is a reading for review. Draft rate does not measure correctness. The average uses only photo attempts that produced drafts. Failed, unreadable and cancelled attempts stay separate.
- Typing is grouped after a one-second pause. Timing measures the last translation in the group. BRF timing covers confirmed translation. Presets and demo cards are excluded.

**เก็บตัวอย่าง** is separate. Only save permitted, de-identified work. Edit a text copy or drag over private areas on the photo copy before confirming each sample. A new JPEG is created without the original file metadata. The page itself may still identify someone. Up to 20 selected samples are kept in this browser's IndexedDB and may be visible to other people using the same computer. Download or delete them separately in **สถิติในเครื่อง**. Clear the input after use. Deleting browser records does not delete files already downloaded.

## Verification

Run these from the project folder. The browser tests use temporary Chrome profiles and simulated speech. No live Azure credentials are required.

```sh
../.venv/bin/python -B tests/test_speech_server.py
CDP_PORT=9721 ../.venv/bin/python -B tests/test_brf.py
CDP_PORT=9721 ../.venv/bin/python -B tests/test_classroom_tools.py
CDP_PORT=9721 ../.venv/bin/python -B tests/test_thai_vowel_order.py
CDP_PORT=9721 ../.venv/bin/python -B tests/test_grid_choice.py
```

The broader Gentle Learning test passed 16 of 22 checks before and after this update. The same issues remain with four uncommon Thai marks, two formulas passed through the ordinary Thai decoder, repeated grading of a correctly answered quiz question and expectations for paragraph breaks in manually entered text. The new math readers are tested separately.
