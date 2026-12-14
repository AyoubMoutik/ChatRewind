<img src="docs/logo.svg" alt="" width="88">

# ChatRewind

[![Tests](https://github.com/AyoubMoutik/ChatRewind/actions/workflows/tests.yml/badge.svg)](https://github.com/AyoubMoutik/ChatRewind/actions/workflows/tests.yml)
[![MIT](https://img.shields.io/badge/license-MIT-159e65)](LICENSE)
![Android](https://img.shields.io/badge/Android-WhatsApp-141521)
![Python](https://img.shields.io/badge/Python-3.9%2B-3776ab)

Turn your WhatsApp history into a year in review. See who you text most,
find your busiest hour, and save a friendship card to share.

**[Try the live demo](https://ayoubmoutik.github.io/ChatRewind/)** or download [demo.html](demo.html) and open it in your
browser. It uses fictional chats, so you can explore without a phone or backup.

![ChatRewind demo showing 279 messages sent and 171 received in 2025](docs/screenshots/overview.png)

Choose **Play Wrapped** for a recap of your year, or open a contact and choose
**Friendship card & download** to see your shared streak and reply times.

<p align="center">
  <img src="docs/screenshots/wrapped.png" width="34%" alt="Year in chats with 450 messages across 108 active days">
  <img src="docs/screenshots/friendship.png" width="34%" alt="Friendship card with Amina showing 324 messages and a nine-day streak">
</p>

## Make your own report

ChatRewind supports **WhatsApp and WhatsApp Business on Android**. It processes
your backup locally and generates an offline HTML report. The report contains
names and statistics, so review any images you share and keep the HTML private.

### With an AI coding assistant

1. Clone or download this repository and open the folder containing `report.py`
   in your preferred assistant, such as Codex, Claude Code, Cursor, or GitHub Copilot.
2. Connect your Android phone to your computer by USB. Start a local session
   so the assistant can run commands on the computer connected to your phone.
3. Paste this prompt. If your assistant cannot read project files, attach
   [AGENTS.md](AGENTS.md) and run the suggested commands yourself.

   > Read AGENTS.md and help me make my WhatsApp report. Check the tools,
   > guide me through the phone settings, and pause while I decrypt the backup
   > in my own terminal. Ask which years to include before building the report.

4. When prompted, run the decryption command in a separate terminal outside
   the assistant. Enter your 64-digit key there and tell the assistant when
   decryption finishes. **Never paste the key into chat or upload your backup,
   contacts, or generated report.**

Prefer to work without an assistant? Follow the [manual setup](#manual-setup).

## Manual setup

### 1. Install what you need
- **Python 3.9+**: <https://www.python.org/downloads/>
- **The decryption tool**: `python -m pip install -r requirements.txt`
- **adb** (to talk to your phone): download *SDK Platform-Tools* from
  <https://developer.android.com/tools/releases/platform-tools> and unzip it into this
  folder, so you have `platform-tools/adb` (or `adb.exe` on Windows).

### 2. Make a backup you can unlock (on your phone)
WhatsApp → **Settings → Chats → Chat backup → End-to-end encrypted backup** → turn on →
**Use 64-digit encryption key instead**. Save the key somewhere safe, because without it
your backup can never be restored. Then tap **Back up**.

You don't have to wait for the upload to finish: the message file is saved on the phone
first. If you're asked, you can untick "Include videos" to make it quicker.

### 3. Turn on USB debugging (on your phone)
Settings → About phone → Software information → tap **Build number** 7 times. Then
Settings → **Developer options** → turn on **USB debugging**. Plug the phone in and tap
**Allow** (tick "Always allow from this computer").

### 4. Run it
```
python report.py
```
It copies your backup off the phone, asks for your key, saves your contacts (for names),
asks which years you want, and writes `report.html`. Open that in your browser.

Useful options:
```
python report.py --years 2024 2025   # just these years
python report.py --name Sam          # your name in the title
python report.py --to-phone          # also copy the report to your phone's Downloads
python report.py --refresh           # start over with a fresh backup
```

## On your phone
With `--to-phone`, the report lands in **Downloads → WhatsApp report.html**. Open it with
Chrome. Tap any person or group to see their calendar, and use **Share** to send the
calendar picture to WhatsApp.

## Privacy
- `data/msgstore.db` is your **whole WhatsApp history, unlocked**, and
  `data/contacts.json` is your address book. Don't share the `data/` folder. Delete it
  when you're done.
- `report.html` contains names and message counts, so only share it with people you'd
  show that to.
- To give this tool to someone else, share the folder **without** `data/` and `report.html`.

## Notes
- People rankings count one-to-one chats. Groups have their own section.
- Calls and system notices ("X joined") aren't counted.
- Times use your phone's time zone (saved when the phone is plugged in), otherwise this computer's.
- If a contact shows as a number, they aren't saved in your phone's contacts.

## Exploring Wrapped

Choose **Play Wrapped**, swipe or use the arrow keys, then choose **Save PNG** for a
1080 × 1920 image. Open a person for a friendship card, or a group for its
monthly activity, leading posters, conversation starters and sticker counts.
Use **Explore all chats** to find someone outside the top ten.

Select multiple years in one run for year-over-year totals. In the friendship
timeline, choose up to three people to compare, then play the monthly rankings.
Rise and drop compare equal numbers of months at the beginning and end of the
period. An odd middle month is omitted. Missing history, skipped years and
partial months can distort changes, gaps and streaks. First contact means the
earliest direct message in this backup.

**Hide names** applies to the display and newly exported images. Aliases follow
rank within each view. The HTML still embeds real names, daily counts for all
direct chats, group statistics and some member names. Keep it private.

### How to read the estimates

- Headline statistics, silence, awards and personality use direct messages.
  Reply times measure sender changes within six hours. The longest conversation
  counts consecutive messages in one chat with gaps of at most 30 minutes.
  Gaps measure recorded messages and cannot establish when the app was open.
- Audio totals include voice notes and other audio with available durations.
  Group summaries cover the eight busiest groups. Quiet members are shown only
  with a supported roster and may have joined later.
- Word counts and language estimates use sent text. A small fixed dictionary,
  script and spelling rules estimate Darija, Arabic, French and English.
  Only built-in words can appear in the favourites. Personality labels are
  playful guesses. The Ramadan chart uses the browser's Islamic civil calendar
  and a fixed 03:00–06:00 window for suhoor.
- Keep insights.py and wrapped.js alongside report.py, backup.py and template.html.
  The generated HTML runs offline. Run `python3 -m unittest` for synthetic tests.

## Project information

See the [contributing guide](CONTRIBUTING.md), [security policy](SECURITY.md)
and [MIT license](LICENSE).

ChatRewind is an independent project. WhatsApp and Meta do not sponsor,
endorse or maintain it.
