# ChatRewind agent guide

Follow this workflow when the user asks to generate a personal report.
For code or documentation work, use the fictional `demo.html` and synthetic
tests (`python3 -m unittest`). Leave personal files and connected phones alone.

Run commands locally on the computer connected to the phone. If you lack local
terminal access, give the user one command at a time and wait for confirmation.
Never ask them to upload private files or paste sensitive output.

The person running you wants their WhatsApp report: `report.html`, built from their own
Android WhatsApp backup by `report.py`. Their phone should be plugged in. Your job is to
walk them through the whole thing in short, friendly steps, running available local commands, and telling them exactly what to tap on the phone.

## Ground rules
- **Never ask for, read, or handle the 64-digit key.** The person types it into
  `python report.py --decrypt` in **their own terminal window** (not a `!` command in this
  chat: the key prompt needs a real terminal, and the key must not enter the
  conversation). If they paste a key into the chat anyway, tell them not to, and don't
  repeat it or put it in any file.
- `data/` holds their whole message history, unlocked, and their address book. Never print
  message text, never send any of it anywhere, and don't open it except through
  `report.py` and `backup.py`. Never open the personal `report.html` in the agent,
  upload it, or commit it or `data/`.
- Only Android is supported. On an iPhone, say so and stop.
- Run Python commands from this folder.

## Steps

### 1. Tools
- Python 3.9+ (`python3 --version`, or `python --version` on Windows).
- The decryption tool: `python3 -m pip install -r requirements.txt`. If pip refuses
  ("externally managed environment"), make a virtual environment in this folder
  (`python3 -m venv .venv`) and use `.venv/bin/python` (Windows: `.venv\Scripts\python`)
  for every command after this.
- adb: if `adb` isn't on PATH and `platform-tools/` isn't here, download Google's
  platform-tools for their OS and unzip it here:
  - Linux: https://dl.google.com/android/repository/platform-tools-latest-linux.zip
  - macOS: https://dl.google.com/android/repository/platform-tools-latest-darwin.zip
  - Windows: https://dl.google.com/android/repository/platform-tools-latest-windows.zip
  `backup.py` finds `platform-tools/adb` by itself.

### 2. Phone connection
Run `platform-tools/adb devices` (or `adb devices`).
- **Nothing listed:** USB debugging is off. Tell them: Settings → About phone → Software
  information → tap Build number 7 times. Then Settings → Developer options → USB
  debugging on. Then replug.
- **`unauthorized`:** tell them to unlock the phone and tap **Allow**, ticking "Always
  allow from this computer".
- **`device`:** good, go on.

Phones often drop off USB when they lock or the cable moves. If a step says the phone
isn't connected, ask them to unlock it and replug, then retry.

### 3. A backup they can unlock (on the phone)
Check whether one exists:
`adb shell ls -la /sdcard/Android/media/com.whatsapp/WhatsApp/Databases/`
(WhatsApp Business: `/sdcard/Android/media/com.whatsapp.w4b/WhatsApp Business/Databases/`).

- **Only `.crypt14` files:** their key is locked inside WhatsApp. Tell them: WhatsApp →
  Settings → Chats → Chat backup → **End-to-end encrypted backup** → turn on → **Use
  64-digit encryption key instead**. Save the key somewhere safe (without it the backup
  can't be restored). Then **Back up**. Explain that the Google Drive upload can take
  hours, but `msgstore.db.crypt15` appears on the phone within minutes, and that's all
  you need. Re-check the folder until it's there and its size stops changing.
- **`msgstore.db.crypt15` is there:** go on. If it's old, ask them to tap **Back up**
  again first, so the report is up to date.

### 4. Copy and decrypt
1. `python3 report.py --pull` copies the backup into `data/`.
2. Ask them to open **their own terminal** in this folder and run
   `python3 report.py --decrypt` (with the venv's python if you made one). Give them the
   exact command, including `cd` to this folder. It asks for the key without showing it.
   Wait until they say it's done, then check that `data/msgstore.db` exists. If it
   failed, it's almost always a wrong key or a backup made before the key was set.
   Repeat step 3's **Back up**, then step 4.

### 5. Build the report
1. `python3 report.py --years-list` lists the years. Ask which years they want (all is
   fine) and what name to put in the title (optional). Ask whether to copy it to the phone.
2. Use the selected years and name. Omit `--to-phone` unless requested.
   For example, if they want a phone copy, run
   `python3 report.py --years 2024 2025 --name Sam --to-phone < /dev/null`
   (Windows PowerShell: drop `< /dev/null`, the flags already skip the questions.)
   It saves their contacts for names (phone needed), builds `report.html` and, with `--to-phone`,
   copies it to the phone's Downloads.
3. Tell them where to find it: on the computer, open `report.html` in a browser. On the
   phone: Files app → Downloads → WhatsApp report.html → open with Chrome. Mention that
   they can tap any person or group for a calendar, and use Share / Copy image to send it.

### 6. Wrap up
Remind them that `data/` holds their whole chat history unlocked, plus their contacts,
and offer to delete it. Wait for explicit confirmation before deleting anything.
For a fresh backup, repeat steps 3–5. Never run `--refresh` in the agent
because it can prompt for the key.

## If something looks wrong
- **Names show as numbers:** the phone wasn't connected when the report was built, or
  those numbers aren't in their contacts. Reconnect and rebuild.
- **Big gaps in a calendar:** that's real silence, or the phone was replaced without
  restoring history. The backup only holds what's on the phone.
- **A year missing:** years with fewer than 100 messages are skipped unless asked for
  with `--years`.
