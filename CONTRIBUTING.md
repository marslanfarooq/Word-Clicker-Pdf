# Contributing to VerbaPage

Thanks for helping. Testers, designers, writers and developers are all welcome, including beginners.

## Run it locally
You need Git and Python 3.10, 3.11 or 3.12.

```bash
git clone https://github.com/marslanfarooq/Word-Clicker-Pdf.git
cd Word-Clicker-Pdf
python -m venv .venv
# Windows:      .venv\Scripts\activate
# Linux/macOS:  source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

Run the tests before you send a change:

```bash
python tests/smoke_test.py
python tests/test_updater.py
python tests/test_library.py
```

## Roadmap: where we need help

### Platforms
| Platform | Status | What is needed |
|---|---|---|
| Windows | Supported, with installer | Testing and bug reports |
| Linux | No package yet; try running from source | Testing, AppImage or .deb build |
| macOS | Untested | Testing, .app/.dmg build |

For Linux and macOS, also check where settings are saved (`verbapage/store.py`) and make the updater work (`verbapage/updater.py`), which currently installs updates on Windows only.

### File formats
Today the app opens PDF only.

| Format | Suggested approach |
|---|---|
| EPUB | PyMuPDF can open it; add it to the file dialog, drag and drop and command line, then test selection, highlights and saved positions |
| TXT, MOBI, FB2 | Same approach as EPUB |
| DOCX, PPTX | Convert to PDF first, for example with LibreOffice if the user has it installed; discuss the design in an issue before coding |

EPUB is a good first target.

## How to contribute
1. Check the open issues. For a new idea or a large change, open an issue first.
2. Fork the repository and create a branch such as `feature/epub-support`.
3. Keep each pull request to one change.
4. Describe what you changed, how you tested it and on which operating system. Add screenshots for visual changes.
5. Do not change the version number; it is set from the release tag.

## Reporting bugs
Include your operating system, app version, steps to reproduce, what you expected and what happened. Do not attach private documents.

## Rules
- Never commit API keys or personal data.
- Only add dependencies whose licenses are compatible with AGPL-3.0.
- Be kind and respectful.

By contributing, you agree that your work is licensed under the [AGPL-3.0](LICENSE).
