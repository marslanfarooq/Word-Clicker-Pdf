# VerbaPage
*Explain · Learn · Understand*

A free PDF reader for Windows where **every word is a dictionary**. Double-click a word for its meaning, select a sentence for a simple bullet-point explanation, highlight, add notes, and keep your books organized in a **Library** with your own collections ("Computer Science Books", "Biology Books" ...). Find any file with a smart search.

## For users
1. Download `VerbaPage-Setup.exe` from the **Releases** page.
2. Double-click it and follow the steps (no admin rights needed, nothing else to install).
3. Open a PDF (`Ctrl+O`, drag a file into the window, or choose VerbaPage in "Open with").

Windows may say "Windows protected your PC" because the installer is not code-signed: click **More info → Run anyway**.

### What you can do
| Action | How |
|---|---|
| Meaning of a word | Double-click it |
| Highlight / Note / Copy | Drag over text, then use the small bar that appears (or right-click) |
| Simple explanation (AI) | Select text and press **Explain**, or open the **Explanation** tab. You get a few short bullet points that explain the idea (difficult words are in the **Meaning** tab) |
| Organize your books | **Library** (`Ctrl+L`): **Add folder** lists every PDF by folder name; **New collection** makes your own groups; drag files onto a collection |
| Find any file | **Find files** (`Ctrl+K`): search by name, folder, collection, title or contents. Subjects work too: "computer science" finds related books even if the words are not in the name |
| Save a word | **Save word** in the Dictionary panel; see them in **My words** |
| Search | `Ctrl+F`, `F3` / `Shift+F3` for next / previous |
| Zoom | `Ctrl` + mouse wheel, or the zoom box |
| Night mode | **Night** button in the toolbar |

AI explanations are optional (default model: `gemini-3.5-flash-lite`, changeable in Settings). Get a free key at https://aistudio.google.com/apikey and paste it in **Settings**. Meanings work without any key (they need internet).

Your words, notes, highlights, collections and settings are stored in `%APPDATA%\VerbaPage\data.json` on your own computer (the API key is stored there as plain text).

## Updates (your data is never lost)
Your library, collections, notes, highlights and words live in `%APPDATA%\VerbaPage`, **outside** the program folder, so installing or updating cannot remove them. Before every update VerbaPage saves a dated copy in `%APPDATA%\VerbaPage\backups`, every save keeps a `data.json.bak`, and a damaged file is restored automatically. People coming from **Word Clicker** keep their data too: it is copied over on first start.

The update window shows the live percentage (download, check, backup, install). 

Click the **Update** button in the toolbar (or **Help → Check for updates**). If a newer release exists on GitHub, VerbaPage downloads the installer, checks it, closes, installs the update and opens again by itself. It also checks quietly once a day (turn this off in **Settings**).

**One-time setup for the developer:** open `verbapage/updater.py` and set `GITHUB_REPO` to your `username/repository` (the GitHub button in the app uses it too). Then to ship an update: make a new Release on GitHub with a higher tag (for example `v1.2.0`). The workflow builds `VerbaPage-Setup.exe` and sets the app version from the tag automatically, so you don't have to edit any version number.

## For developers
```
pip install -r requirements.txt
python main.py            # run from source
python tests/smoke_test.py   # quick automatic check
python tests/test_updater.py # checks the update logic
python tests/test_library.py # checks library, smart search and data safety
```
Build the Windows app and installer: run `build_windows.bat` (needs Python and, for the installer, [Inno Setup 6](https://jrsoftware.org/isinfo.php)).
Or let GitHub do it: push a tag such as `v1.0.0` (or run **Actions → Build Windows installer**) and download `VerbaPage-Setup.exe` from the Release / run artifacts.

### Project map
| File | What it does |
|---|---|
| `main.py` | Starts the app |
| `verbapage/window.py` | Main window, toolbar, tabs, dictionary panel, settings, saved-words and notes lists |
| `verbapage/pdfview.py` | Draws PDF pages; word selection, double-click, highlights, sticky notes, search |
| `verbapage/lookup.py` | Dictionary lookup (dictionaryapi.dev) and AI calls (Gemini / Claude) |
| `verbapage/librarypage.py`, `library.py` | Library page, collections, global search window and the offline smart-search engine |
| `verbapage/updater.py`, `updatedialog.py` | Checks GitHub Releases, downloads with a percentage window, runs the installer |
| `verbapage/icons.py`, `theme.py` | Toolbar icons and the look of the app |
| `verbapage/store.py` | Saves words, notes, highlights, library and settings to one JSON file, with backups and upgrades |
| `installer.iss` | Inno Setup script that makes the Setup.exe |
| `build_windows.bat` | One-click local build |
| `.github/workflows/main.yml` | Builds the installer on GitHub |

## License note
PDF drawing uses [PyMuPDF](https://pymupdf.readthedocs.io/), which is licensed **AGPL-3.0**, and the UI uses PySide6 (LGPL). Because of PyMuPDF, publish this project under the **AGPL-3.0** license.
