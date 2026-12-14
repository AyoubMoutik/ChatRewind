"""Getting data out of a WhatsApp backup: copying it off the phone, decrypting
it, reading contacts, and reading messages from the decrypted database."""
from contextlib import closing
import collections, datetime as dt, getpass, json, os, pathlib, re, shutil, sqlite3, subprocess, sys

HERE = pathlib.Path(__file__).resolve().parent
DATA = HERE / "data"
ENCRYPTED = DATA / "msgstore.db.crypt15"
DB = DATA / "msgstore.db"
CONTACTS = DATA / "contacts.json"
TIMEZONE = DATA / "timezone.txt"

PHONE_DIRS = [  # where WhatsApp (and WhatsApp Business) keep the backup
    "/sdcard/Android/media/com.whatsapp/WhatsApp/Databases",
    "/sdcard/Android/media/com.whatsapp.w4b/WhatsApp Business/Databases",
]
SYSTEM, CALL = 7, 90  # message types that aren't messages
MEDIA = {1, 2, 3, 9, 13, 20, 42, 43}  # image, audio, video, document, gif, sticker, view-once


# ---------- phone (adb) ----------

def adb_path():
    for candidate in (shutil.which("adb"), HERE / "platform-tools" / "adb",
                      HERE / "platform-tools" / "adb.exe",
                      pathlib.Path.home() / ".local/platform-tools/adb"):
        if candidate and pathlib.Path(candidate).exists():
            return str(candidate)
    return None


def adb(*args, timeout=60):
    """Run adb; returns stdout, or None if adb or the phone isn't available."""
    exe = adb_path()
    if not exe:
        return None
    try:
        out = subprocess.run([exe, *args], capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.stdout if out.returncode == 0 else None


def phone_connected():
    out = adb("devices")
    if out and "\tunauthorized" in out:
        print("  Your phone is asking for permission: unlock it and tap Allow.")
    return bool(out and "\tdevice" in out)


def pull_backup():
    """Copy msgstore.db.crypt15 from the phone. True if it worked."""
    for folder in PHONE_DIRS:
        if adb("shell", f'ls "{folder}/msgstore.db.crypt15"') is not None:
            print(f"  Copying the backup from your phone (this can take a minute)...")
            DATA.mkdir(exist_ok=True)
            return adb("pull", f"{folder}/msgstore.db.crypt15", str(ENCRYPTED), timeout=1800) is not None
    print("  No msgstore.db.crypt15 on the phone. Did you turn on the end-to-end encrypted\n"
          "  backup with a 64-digit key and run a backup? (See README, step 2.)")
    return False


def sync_contacts():
    """Save the phone's contacts to data/contacts.json. True if it worked."""
    out = adb("shell", "content query --uri content://com.android.contacts/data/phones "
                       "--projection display_name:data1")
    if not out:
        return False
    found = {key(num): name for name, num in re.findall(r"display_name=(.*?), data1=(.*)", out) if key(num)}
    if not found:
        return False
    DATA.mkdir(exist_ok=True)
    CONTACTS.write_text(json.dumps(found, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    return True


def key(number):
    """Last 9 digits, so +212 6.., 06.. and 212 6.. all match the same contact."""
    return re.sub(r"\D", "", number)[-9:]


# ---------- decrypting ----------

def decrypt():
    """Ask for the 64-digit key and decrypt msgstore.db.crypt15. True if it worked."""
    try:
        import wa_crypt_tools  # noqa: F401
    except ImportError:
        print("  The decryption tool isn't installed. Run:  python -m pip install -r requirements.txt  (README, step 1)")
        return False
    print("  Type or paste your 64-digit key (it won't show on screen; spaces are fine).")
    secret = re.sub(r"\s", "", getpass.getpass("  Key: "))
    if not re.fullmatch(r"[0-9a-fA-F]{64}", secret):
        print("  That isn't a 64-digit key: it should be 64 characters of 0-9 and a-f.")
        return False
    print("  Decrypting (a minute or two for a big backup)...")
    tmp = DB.with_suffix(".db.part")
    # Pass the key through a private pipe, keeping it out of process arguments.
    runner = (
        "import runpy, sys; "
        "sys.argv.insert(1, sys.stdin.readline().strip()); "
        "runpy.run_module('wa_crypt_tools.wadecrypt', run_name='__main__')"
    )
    tmp.unlink(missing_ok=True)
    result = subprocess.run([sys.executable, "-c", runner, str(ENCRYPTED), str(tmp)],
                            input=secret, text=True, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)
    valid = False
    if not result.returncode and tmp.exists():
        with tmp.open("rb") as stream:
            valid = stream.read(16) == b"SQLite format 3\x00"
    if not valid:
        tmp.unlink(missing_ok=True)
        print("  Decryption failed. Check the key, and that the backup was made with that key.")
        return False
    tmp.replace(DB)
    return True


# ---------- reading the database ----------

def connect():
    return sqlite3.connect(f"file:{DB}?mode=ro", uri=True)


def sync_timezone():
    """Save the phone's time zone (e.g. Africa/Casablanca), so hours match the phone."""
    tz = (adb("shell", "getprop persist.sys.timezone") or "").strip()
    if tz:
        DATA.mkdir(exist_ok=True)
        TIMEZONE.write_text(tz)
    return tz


_tz = None


def zone():
    """The phone's time zone if we know it, else None (this computer's time zone)."""
    global _tz
    if _tz is None:
        _tz = False
        if TIMEZONE.exists():
            try:
                from zoneinfo import ZoneInfo
                _tz = ZoneInfo(TIMEZONE.read_text().strip())
            except Exception:  # unknown zone, or Windows without the tzdata package
                pass
    return _tz or None


def local(ts):
    """WhatsApp timestamps are UTC milliseconds; show them in the phone's time zone."""
    tz = zone()
    return dt.datetime.fromtimestamp(ts / 1000, tz).replace(tzinfo=None) if tz else dt.datetime.fromtimestamp(ts / 1000)


def years_available():
    """{year: message count} for every year in the backup."""
    counts = collections.Counter()
    with closing(connect()) as db:
        for (ts,) in db.execute("select timestamp from message where timestamp > 0"):
            counts[local(ts).year] += 1
        return dict(sorted(counts.items()))


def ranges(years):
    """SQL condition and parameters matching messages in any of these years."""
    parts, params = [], []
    for y in sorted(years):
        parts.append("(m.timestamp >= ? and m.timestamp < ?)")
        params += [int(dt.datetime(y, 1, 1, tzinfo=zone()).timestamp() * 1000),
                   int(dt.datetime(y + 1, 1, 1, tzinfo=zone()).timestamp() * 1000)]
    return "(" + " or ".join(parts) + ")", params


class Names:
    """Contact names for phone numbers: contacts.json, then WhatsApp's own name, then a masked number."""

    def __init__(self, db):
        self.contacts = json.loads(CONTACTS.read_text(encoding="utf-8")) if CONTACTS.exists() else {}
        self.lid_names = dict(db.execute("select lid_row_id, display_name from lid_display_name"))

    def __call__(self, jid_id, user, server):
        if server == "s.whatsapp.net" and key(user) in self.contacts:
            return self.contacts[key(user)]
        return self.lid_names.get(jid_id) or f"+{user[:3]}…{user[-2:]}"


def columns(db, table):
    return {row[1] for row in db.execute(f"pragma table_info({table})")}


def first_years():
    with closing(connect()) as db:
        mapping = dict(db.execute("select lid_row_id, jid_row_id from jid_map"))
        result = {}
        for jid, stamp in db.execute("""
            select ch.jid_row_id, min(m.timestamp) from message m join chat ch on ch._id=m.chat_row_id
            where m.timestamp>0 and m.message_type not in (?,?) group by 1""", (SYSTEM, CALL)):
            person = mapping.get(jid, jid)
            result[person] = min(result.get(person, 9999), local(stamp).year)
        return result


def chats(years):
    """One-to-one chats: [(name, messages, internal id)], busiest first."""
    with closing(connect()) as db:
        cond, params = ranges(years)
        # A person can have two chat rows (phone number and "lid"); fold both onto the phone number.
        phone_of = dict(db.execute("select lid_row_id, jid_row_id from jid_map"))
        jids = {r[0]: r[1:] for r in db.execute("select _id, user, server from jid")}
        people = collections.defaultdict(list)
        media = columns(db, "message_media")
        duration = "null"
        if {"message_row_id", "media_duration"} <= media:
            duration = """case when m.message_type=2 then
                (select media_duration from message_media where message_row_id=m._id limit 1) end"""
        rows = db.execute(f"""
            select ch.jid_row_id, m.from_me, m.timestamp, m.message_type, m.text_data, {duration}
            from message m join chat ch on ch._id = m.chat_row_id join jid j on j._id = ch.jid_row_id
            where j.server in ('s.whatsapp.net', 'lid') and {cond} and m.message_type not in (?, ?)
            order by m.timestamp""", (*params, SYSTEM, CALL))
        for jid, from_me, ts, kind, text, seconds in rows:
            text = "<media>" if kind in MEDIA else text or ""
            people[phone_of.get(jid, jid)].append((local(ts), bool(from_me), text, kind, seconds))
        name = Names(db)
        return [(name(person, *jids[person]), msgs, person)
                for person, msgs in sorted(people.items(), key=lambda kv: -len(kv[1]))]


def groups(years, limit=8):
    """Busiest groups, with your share, your rank among posters and messages per day."""
    with closing(connect()) as db:
        cond, params = ranges(years)
        phone_of = dict(db.execute("select lid_row_id, jid_row_id from jid_map"))
        by_group, subjects = collections.defaultdict(collections.Counter), {}
        rows = db.execute(f"""
            select ch._id, ch.subject, case when m.from_me then -1 else m.sender_jid_row_id end, count(*)
            from message m join chat ch on ch._id = m.chat_row_id join jid j on j._id = ch.jid_row_id
            where j.server = 'g.us' and {cond} and m.message_type not in (?, ?)
            group by 1, 3""", (*params, SYSTEM, CALL))
        for chat, subject, sender, n in rows:
            by_group[chat][phone_of.get(sender, sender)] += n  # one person, one entry
            subjects[chat] = (subject or "Unnamed group").strip()
        names = Names(db)
        jids = {r[0]: r[1:] for r in db.execute("select _id,user,server from jid")}
        def label(sender):
            if sender == -1:
                return "You"
            return names(sender, *jids[sender]) if sender in jids and jids[sender][0] else "Unknown"
        roster = {"group_jid_row_id", "user_jid_row_id"} <= columns(db, "group_participant_user")
        out = []
        for chat in sorted(by_group, key=lambda c: -sum(by_group[c].values()))[:limit]:
            senders, daily, mine_daily = by_group[chat], collections.Counter(), collections.Counter()
            starts, stickers, hourly = (collections.Counter() for _ in range(3))
            previous = None
            for ts, from_me, sender, kind in db.execute(
                    f"select m.timestamp, m.from_me, m.sender_jid_row_id, m.message_type from message m where m.chat_row_id = ? and {cond} "
                    "and m.message_type not in (?, ?) order by m.timestamp", (chat, *params, SYSTEM, CALL)):
                sender = -1 if from_me else phone_of.get(sender, sender)
                if previous is None or ts - previous > 21600000:
                    starts[sender] += 1
                if kind == 20:
                    stickers[sender] += 1
                previous = ts
                when = local(ts)
                hourly[when.strftime("%Y-%m-%d %H:00")] += 1
                d = when.date().isoformat()
                daily[d] += 1
                mine_daily[d] += from_me
            quiet = []
            if roster:
                for uid, in db.execute("""select user_jid_row_id from group_participant_user
                        where group_jid_row_id=(select jid_row_id from chat where _id=?)""", (chat,)):
                    uid = phone_of.get(uid, uid)
                    if uid and uid not in senders and uid in jids and jids[uid][0]:
                        quiet.append(label(uid))
            leaders = {title: [label(c.most_common(1)[0][0]), max(c.values())]
                       for title, c in [("Most messages", senders), ("Conversation starts", starts),
                                        ("Stickers", stickers)] if c}
            mine = senders.get(-1, 0)
            out.append(dict(
                name=subjects[chat], leaders=leaders, peak=hourly.most_common(1)[0], quiet=quiet, total=sum(senders.values()), sent=mine, members=len(senders),
                rank=1 + sum(n > mine for s, n in senders.items() if s != -1) if mine else None,
                since=min(daily), daily=dict(daily), my_daily={d: n for d, n in mine_daily.items() if n},
                days=len(daily), streak=longest_streak(dt.date.fromisoformat(d) for d in daily)))
        return out


def longest_streak(days):
    best = run = 0
    prev = None
    for d in sorted(days):
        run = run + 1 if prev and (d - prev).days == 1 else 1
        best, prev = max(best, run), d
    return best
