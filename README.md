<div align="center">

<img src="he_en_fixer/assets/icon.png" width="128" height="128" alt="HE↔EN Fixer logo: the letters A and א joined by two arrows">

# HE↔EN Fixer

### Typed in the wrong language? It fixes the whole sentence.

**Hebrew typed on an English keyboard, or English typed on a Hebrew one, corrected in place.**<br>
A small tray app for Windows and Mac.

<br>

![100% local](https://img.shields.io/badge/100%25-local-E9B23C?style=flat-square)
![Languages: Hebrew and English](https://img.shields.io/badge/languages-Hebrew%20%2B%20English-2A2F7F?style=flat-square)
![Platforms: Windows and macOS](https://img.shields.io/badge/platforms-Windows%20%7C%20macOS-2446A8?style=flat-square)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-2446A8?style=flat-square&logo=python&logoColor=white)
![License: MIT](https://img.shields.io/badge/license-MIT-2A2F7F?style=flat-square)

[Install](#install-one-click) · [How to use it](#how-to-use-it) · [What it fixes](#what-it-fixes-and-what-it-leaves-alone) · [Settings](#settings) · [Safety](#safety)

<br>

<img src="docs/demo.gif" alt="Demo: text typed on the Hebrew layout by mistake is rewritten as hello team, and the keyboard switches to English">

<sub>An illustrated demo with an invented document.</sub>

</div>

You meant **English**, but the keyboard was still on **Hebrew**, or the other way around.

Example: the Hebrew layout is on, you type `hello`, and the screen shows `יקךךם`. A moment after you stop typing, the app rewrites it to `hello` and switches your keyboard to English, so you can keep going.

<table>
<tr>
<td width="33%" valign="top">

### ✍️ Fixes the whole string

It looks at everything you typed, not one word at a time. Names and tech words follow the rest of the sentence.

</td>
<td width="33%" valign="top">

### 🎯 Leaves real text alone

`שלום` and `אם` stay Hebrew. `hello` and `to` stay English. So do links, file names and mixed words like `הPR`.

</td>
<td width="33%" valign="top">

### 🔒 Stays on your computer

The app runs only on your computer. It does not send your typing to the internet.

</td>
</tr>
</table>

---

<details>
<summary><b>Contents</b></summary>

- [Install (one click)](#install-one-click)
- [How to use it](#how-to-use-it)
- [What it fixes, and what it leaves alone](#what-it-fixes-and-what-it-leaves-alone)
- [Settings](#settings)
- [Uninstall](#uninstall)
- [Safety](#safety)
- [Share it with other people](#share-it-with-other-people)
- [Run from source (developers)](#run-from-source-developers)
- [License](#license)

</details>

## Install (one click)

No administrator password. Installs only for the current user. The same window can uninstall it.

> [!TIP]
> Already have this folder on your computer? Double-click `Install.bat` (Windows) or `Install.command` (Mac). That copies the app into your user folder and can add a desktop shortcut.

<details open>
<summary><b>🍎 Mac</b></summary>

1. Open `HE-EN-Fixer-macOS.zip`
2. Double-click **Install.command**
3. Click **Install**
4. Allow **Accessibility** in **System Settings → Privacy & Security → Accessibility**
5. Click **Open app**

If macOS says the app is from an unidentified developer: right-click → **Open**.

If macOS also asks for **Input Monitoring**, allow it. That is what lets the app see what was typed.

</details>

<details>
<summary><b>🪟 Windows</b></summary>

1. Open `HE-EN-Fixer-Windows.zip`
2. Double-click **Install.bat**
3. Click **Install**
4. Click **Open app**

Windows may show a SmartScreen prompt because this is not from the Microsoft Store. If you trust this copy: **More info → Run anyway**.

</details>

<table>
<tr>
<td width="50%" valign="top">

<img src="docs/assets/screenshot-install.png" alt="Install window with Install, Uninstall and Open app buttons and shortcut options" width="100%">

<sub>The install window. Uninstall is in the same place.</sub>

</td>
<td width="50%" valign="top">

<img src="docs/assets/screenshot-settings.png" alt="Settings window with the on switch, the wait slider, the keyboard switch and the allowed corrections" width="100%">

<sub>The Settings window, with the default values.</sub>

</td>
</tr>
</table>

---

## How to use it

After install, the app's icon appears in the system tray. Leave it running while you type.

On a Mac the icon sits in the menu bar as **Aא**: solid while the fixer is on, crossed out while it is off. If the icon is missing, the app is not running, or the menu bar is too full to show it.

**Auto-fix waits until you stop typing.** Nothing changes while your fingers are moving. About a second after your last keystroke, everything you just typed is corrected at once, and your keyboard switches to the language you meant to be typing in.

Three things to know:

- Press **Enter before pausing and nothing is fixed**. In chat apps Enter has already sent the message, so there is no text left to correct. Pause for a moment first, or use the force-convert shortcut below.
- The language switch only happens when something was actually corrected.
- **Don't want a fix?** Delete it and type the original again. The app leaves it alone the second time.

**Force convert** if auto-fix misses a name or a rare word, or if you don't want to wait:

| | Windows | Mac |
|---|---|---|
| Convert what you just typed | **Ctrl+Space**, **Pause**, or **F9** | **Ctrl+Shift+Space** or **F9** |
| Convert selected text | Same shortcut, with text selected | Same |

On a Mac, Ctrl+Space is not used, so it does not steal the language-switch shortcut.

Right-click the tray icon to:

- Turn the fixer on or off
- Turn auto-fix on or off
- Turn the keyboard-language switch on or off
- Allow only Hebrew → English, only English → Hebrew, or both
- Start when you log in
- Open **Settings…** or the install / uninstall window
- Quit

Turn it off from the tray before passwords, games, or mixed-language typing you want left as-is.

---

## What it fixes, and what it leaves alone

| You typed | You get | Why |
|---|---|---|
| `בשמ טםו ביקבל איק לונקבאך ךםעד` | `can you check the kubectl logs` | `kubectl` is not in the dictionary, but the sentence is clearly English |
| `cut brtv to zv gucs` | `בוא נראה אם זה עובד` | `cut` and `to` are real English words, but the sentence is clearly Hebrew |
| `we need to fix zv` | `we need to fix זה` | Only the wrong part changes |
| `אני עובד עם sdk` | No change | You switched the keyboard to type `sdk`, so it was on purpose |

Links, email addresses, file names, code names like `useState`, and words in ALL CAPS are never auto-fixed.

> [!CAUTION]
> Some short words cannot be told apart without context. `nv` typed on its own becomes `מה`, and a word that is real in both languages can land on the wrong side when you change language mid-sentence.

---

## Settings

Tray icon → **Settings…** opens a small window for everything you can tune:

| Setting | What it does |
|---|---|
| Fixer is on | Master switch |
| Fix what I typed when I stop typing | Turns auto-fix off without stopping the app |
| How long to wait | Pause length before a fix runs, from 0.3 to 3 seconds (default 1.2). **Calibrate from my typing…** times the gaps between your letters and words and sets this for you. |
| Switch my keyboard… | Change the input language after a correction |
| Allowed corrections | Hebrew → English, English → Hebrew, or both |
| Start when I log in | Launch the app at login |

Saving applies immediately. The running app picks the change up, so there is no need to restart it.

Settings are stored as plain JSON, if you prefer editing by hand:

- Windows: `%APPDATA%\he-en-fixer\settings.json`
- Mac: `~/Library/Application Support/he-en-fixer/settings.json`

The direction toggles are `other_to_en` (Hebrew → English) and `en_to_other` (English → Hebrew). Older installs may still have `he_to_en` / `en_to_he`.

---

## Uninstall

Double-click **Install.bat** (Windows) or **Install.command** (Mac), then click **Uninstall**.

Or: tray icon → **Install / Uninstall…** → **Uninstall**.

---

## Safety

> [!IMPORTANT]
> The app does not send keystrokes over the network.

- Installs only under your user folder
  - Windows: `%LOCALAPPDATA%\HE-EN Fixer`
  - Mac: `~/Library/Application Support/he-en-fixer`
- Does not need administrator rights
- Source is MIT licensed, so you can read what it does

---

## Share it with other people

Send the zip, not the whole source tree.

**Windows zip** (build on a Windows PC):

```powershell
packaging\build_windows.ps1
```

The file to send is `release\HE-EN-Fixer-Windows.zip`.

**Mac zip** must be built on a Mac, or with the **Build installers** GitHub Action in this repo. Then send `release/HE-EN-Fixer-macOS.zip`.

---

## Run from source (developers)

Python 3.10+ is required.

<details open>
<summary><b>🍎 Mac</b></summary>

Run the app:

```bash
.venv/bin/python main.py
```

Open a window on its own, without the tray running:

```bash
.venv/bin/python main.py --settings
```

```bash
.venv/bin/python main.py --setup
```

Preview a conversion without installing the keyboard hook:

```bash
.venv/bin/python -m he_en_fixer יקךךם
```

```bash
.venv/bin/python -m he_en_fixer --force hello
```

Tests:

```bash
.venv/bin/python -m unittest discover -s tests -v
```

</details>

<details>
<summary><b>🪟 Windows</b></summary>

Run the app:

```powershell
.\run.bat
```

Or with a console window:

```powershell
.\run-debug.bat
```

Preview a conversion without installing the keyboard hook:

```powershell
.venv\Scripts\python.exe -m he_en_fixer יקךךם
```

```powershell
.venv\Scripts\python.exe -m he_en_fixer --force hello
```

Tests:

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

</details>

---

## License

MIT. See [LICENSE](LICENSE).

---

<div align="center">

<img src="he_en_fixer/assets/icon.png" width="36" alt="HE↔EN Fixer logo">

<sub>HE↔EN Fixer · Hebrew and English, fixed as you type.</sub>

</div>
