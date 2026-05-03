# 🤖 SUNDAY AI Assistant

### Smart Windows assistant with voice and text control

**SUNDAY** is a Windows desktop AI assistant that listens, speaks, and runs actions on your PC.
It works with voice commands or typed input, controls apps and files, answers questions, and automates tasks.
---
## ✨ What SUNDAY Can Do

### Voice + Text Interaction
* **Natural conversation** — speak normally and SUNDAY listens in real time.
* **Text entry** — type a command in the UI when voice is not convenient.
* **Mute controls** — click the MUTE button or press **F4** to silence the mic.
* **Live status** — the UI tells you when SUNDAY is **LISTENING**, **THINKING**, **SPEAKING**, or **MUTED**.

### Powerful PC Control
* **Open apps and websites** — "Open Chrome", "Launch Notepad", "Go to youtube.com".
* **Manage files and folders** — "Create folder Reports", "Rename summary.txt", "Delete temp files".
* **Run commands** — "Execute dir C:\\Users", "Run python --version".
* **Windows actions** — "Lock PC", "Restart computer", "Set volume to 30%".

### Smart Productivity
* **Reminders** — "Remind me at 8:00 PM to review the report".
* **Web search** — "Search for best headphones", "Compare MacBook and Surface".
* **YouTube control** — "Play a YouTube video", "Summarize this video", "Get video details".
* **Flight finder** — "Find flights from New York to London on May 20".
* **Game updater** — "Update Steam games", "Install Epic Games".

### Developer & Code Help
* **Code helper** — save code, inspect a bug, or generate a snippet.
* **Dev agent** — scaffold a project and automate dev tasks.
* **Terminal automation** — run build or git commands by voice.

### Vision & Context Awareness
* **Screen analysis** — "What do you see on my screen?", "Read this document".
* **Visual question answering** — "What is in this image?".
* **Auto memory** — remembers your name, preferences, projects, and plans.
* **Context-aware replies** — combines screen, voice, and memory for smarter responses.

---
## 🚀 Installation & Setup Guide

### Step 1: Open CMD Terminal in VS Code

1. Open VS Code
2. Drag the `SundayAI` folder into VS Code
3. Press **Ctrl + `** to open the Terminal
4. Choose **Command Prompt (cmd)** from the dropdown

---
### Step 2: Create Virtual Environment

In the CMD terminal, run:

```cmd
python -m venv .venv
```

This creates a `.venv` folder. Then activate it:

```cmd
.venv\Scripts\activate.bat
```

✅ You should see `(.venv)` at the start of your command prompt.

---
### Step 3: Install Dependencies

With the virtual environment activated, run:

```cmd
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python setup.py
```

This installs all required packages (google-genai, pyaudio, playwright, etc.).

---
### Step 4: Configure API Key

Before running SUNDAY, you must add your Gemini API key:

1. Get your free API key from: https://aistudio.google.com/apikey
2. Open `config/api_keys.json` in VS Code
3. Replace `PASTE_YOUR_GEMINI_API_KEY_HERE` with your actual key
4. Save the file

Example single key:
```json
{
  "gemini_api_key": "AIzaSyD1234567890abcdefghijklmnop"
}
```

Example multiple keys:
```json
{
  "gemini_api_keys": [
    "AIzaSyD1234567890abcdefghijklmnop",
    "AIzaSyAbcdefghijklmnopqrstuvwx"
  ]
}
```

If you add multiple keys, SUNDAY will use them in rotation so the next request can move to the next key if one is exhausted.

---
### Step 5: Run SUNDAY

With the virtual environment still activated, run:

```cmd
python main.py
```

SUNDAY will launch! Voice will start recording automatically.

---
### Running SUNDAY Again Later

Every time you want to run SUNDAY:

```cmd
.venv\Scripts\activate.bat
python main.py
```

---
## 📋 Requirements

* Windows 10 or Windows 11
* Python 3.11 or 3.12
* Microphone
* Gemini API key: https://aistudio.google.com/apikey

---
## 💡 Quick Tips

* Use **F4** or click MUTE to silence the microphone.
* Type commands in the bottom input field to avoid speaking.
* The status bar shows **LISTENING**, **THINKING**, **SPEAKING**, or **MUTED**.
* If venv doesn't activate, run: `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser`


