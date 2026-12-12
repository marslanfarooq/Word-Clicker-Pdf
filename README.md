# Word Clicker

A free PDF reader for Windows where **every word is a dictionary**. Double-click a word to see its meaning, select a sentence to get an AI explanation, highlight text, add sticky notes, and keep a list of the words you learned.

## For users
1. Download `WordClicker-Setup.exe` from the **Releases** page.
2. Double-click it and follow the steps (no admin rights needed, nothing else to install).
3. Open a PDF (`Ctrl+O`, drag a file into the window, or choose Word Clicker in "Open with").

Windows may say "Windows protected your PC" because the installer is not code-signed: click **More info → Run anyway**.

### What you can do
| Action | How |
|---|---|
| Meaning of a word | Double-click it |
| Highlight / Note / Copy | Drag over text, then use the small bar that appears (or right-click) |
| Explain a sentence or paragraph (AI) | Double-click a word, open the **Sentence** or **Paragraph** tab. Or select text and press **Explain** |
| Save a word | **Save word** in the Dictionary panel; see them in **My words** |
| Search | `Ctrl+F`, `F3` / `Shift+F3` for next / previous |
| Zoom | `Ctrl` + mouse wheel, or the zoom box |
| Night mode | **Night** button in the toolbar |

AI explanations are optional (default model: `gemini-3.5-flash-lite`, changeable in Settings). Get a free key at https://aistudio.google.com/apikey and paste it in **Settings**. Meanings work without any key (they need internet).

Your words, notes, highlights and settings are stored in `%APPDATA%\WordClicker\data.json` on your own computer (the API key is stored there as plain text).

## Updates
Click the **Update** button in the toolbar (or **Help → Check for updates**). If a newer release exists on GitHub, Word Clicker downloads the installer, checks it, closes, installs the update and opens again by itself. It also checks quietly once a day (turn this off in **Settings**).

**One-time setup for the developer:** open `wordclicker/updater.py` and change `GITHUB_REPO` to your own `username/repository`. Then to ship an update: make a new Release on GitHub with a higher tag (for example `v1.2.0`). The workflow builds `WordClicker-Setup.exe` and sets the app version from the tag automatically, so you don't have to edit any version number.

## For developers
```
pip install -r requirements.txt
python main.py            # run from source
python tests/smoke_test.py   # quick automatic check
python tests/test_updater.py # checks the update logic
```
Build the Windows app and installer: run `build_windows.bat` (needs Python and, for the installer, [Inno Setup 6](https://jrsoftware.org/isinfo.php)).
Or let GitHub do it: push a tag such as `v1.0.0` (or run **Actions → Build Windows installer**) and download `WordClicker-Setup.exe` from the Release / run artifacts.

### Project map
| File | What it does |
|---|---|
| `main.py` | Starts the app |
| `wordclicker/window.py` | Main window, toolbar, tabs, dictionary panel, settings, saved-words and notes lists |
| `wordclicker/pdfview.py` | Draws PDF pages; word selection, double-click, highlights, sticky notes, search |
| `wordclicker/lookup.py` | Dictionary lookup (dictionaryapi.dev) and AI calls (Gemini / Claude) |
| `wordclicker/updater.py` | Checks GitHub Releases, downloads and runs the new installer |
| `wordclicker/icons.py`, `theme.py` | Toolbar icons and the look of the app |
| `wordclicker/store.py` | Saves words, notes, highlights and settings to one JSON file |
| `installer.iss` | Inno Setup script that makes the Setup.exe |
| `build_windows.bat` | One-click local build |
| `.github/workflows/build.yml` | Builds the installer on GitHub |

## License note
PDF drawing uses [PyMuPDF](https://pymupdf.readthedocs.io/), which is licensed **AGPL-3.0**, and the UI uses PySide6 (LGPL). Because of PyMuPDF, publish this project under the **AGPL-3.0** license (on GitHub: Add file → Create new file → name it `LICENSE` → "Choose a license template").
