# Thai Braille

Thai Braille helps teachers and volunteers read embossed Thai braille alongside their students. Take a photo of a page or open a BRF file to get a Thai draft. You can also type Thai to see the braille, look up individual characters, and practise decoding words.

**Check the draft with the student before grading.** Shadows can hide dots, and a single missed dot can change a word or a number. The comparison tool lets you check a second photo taken with the light from another angle.

## Run locally

From the repository folder, run this command with Python 3.

```sh
python3 serve_classroom.py --port 8000
```

Open [Thai Braille on this computer](http://127.0.0.1:8000/). Keep the terminal open while using the server. For offline use, wait for the offline indicator and test a reload without internet. You can also open [the standalone page](thai_braille_studio.html) directly.

## Try a real braille page

Download a photo and choose **เลือกรูปภาพ** in the reader. You can also import the dots detected in the same photo with **เปิดไฟล์เบรลล์ .brf**. Choose **เบรลล์ไทย** for both pages.

| Page | Photograph | Detected braille | Thai draft |
|---|---|---|---|
| 2 · Education and inclusion | [20261216_154908.jpg](examples/20261216_154908.jpg) | [thai.brf](examples/thai.brf) | [Read in Thai](examples/thai.txt) |
| 4 · Project activities | [20261216_163352.jpg](examples/20261216_163352.jpg) | [thai-page-4.brf](examples/thai-page-4.brf) | [Read in Thai](examples/thai-page-4.txt) |

[See the photos and sample readings side by side](examples/README.md). The drafts show what the reader produced and may contain mistakes.

For maths, try the [Nemeth](examples/nemeth.brf) and [UEB](examples/ueb.brf) practice files. Select the matching code when importing each one.

## Student privacy

Photo recognition and translation run on the device. The optional online voice sends the words you choose to play to Microsoft. Saved samples can contain identifying details. Only save material you have permission to keep.

See the [classroom guide](CLASSROOM_TOOLS.md) for supported formats, speech, offline use, local storage and testing. Its example commands use a virtual environment in the parent directory. You can use your own Python interpreter instead.

## Repository layout

- `release/` contains the browser app and offline files.
- `thai_braille_studio.html` is the same app as `release/index.html` in a standalone file.
- `serve_classroom.py` serves the app on this computer and handles optional speech requests.
- `tests/` includes checks for BRF, classroom features, Thai vowels, grid selection and the speech server. The browser checks use Google Chrome on macOS and the Python package `websocket-client`.

The Thai braille rules refer to the [Liblouis Thai table](https://github.com/liblouis/liblouis/blob/master/tables/th-g0.utb). Project credits are in **About & Technology**.
