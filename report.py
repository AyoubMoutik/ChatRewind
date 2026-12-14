#!/usr/bin/env python3
"""WhatsApp report: turns your WhatsApp backup into report.html.

    python report.py                      # walks you through everything
    python report.py --years 2024 2025    # only these years
    python report.py --name Sam           # name shown in the title
    python report.py --refresh            # copy and decrypt a fresh backup first
    python report.py --pull               # only copy the backup off the phone
    python report.py --decrypt            # only decrypt (asks for your key)
    python report.py --years-list         # only list the years in the backup
    python report.py --to-phone           # also copy report.html to the phone's Downloads

Everything stays on this computer. See README.md.
"""
import argparse, collections, datetime as dt, json, re, sys

import backup
from insights import Insights

EMOJI_BASE = (r"[\U0001F300-\U0001F5FF\U0001F600-\U0001F64F\U0001F680-\U0001F6FF"
              r"\U0001F7E0-\U0001F7EB\U0001F900-\U0001F9FF\U0001FA70-\U0001FAFF"
              r"☀-➿⭐⭕❤⁉‼⌚⌛⏩-⏺]")
_ONE = EMOJI_BASE + r"️?[\U0001F3FB-\U0001F3FF]?"
EMOJI = re.compile(rf"[\U0001F1E6-\U0001F1FF]{{2}}|{_ONE}(?:‍{_ONE})*")
LAUGH = re.compile(r"h{4,}|(?:ha){3,}|\blol\b|\bmdr\b|\blmao\b|ه{4,}|ج{4,}|(?:ja){3,}|(?:ks){3,}", re.I)



def analyse(chats, years, first_years):
    """Stats for one period: chats is backup.chats(years)."""
    people = []
    days, hours, weekdays, months, per_year = (collections.Counter() for _ in range(5))
    my_emoji, their_emoji, tot = collections.Counter(), collections.Counter(), collections.Counter()
    first = last = None
    insights = Insights()
    reach = collections.Counter()
    for name, msgs, person in chats:
        p, chat_days, prev = collections.Counter(), set(), None
        for when, mine, text, kind, _ in msgs:
            p["sent" if mine else "received"] += 1
            chat_days.add(when.date())
            days[when.date()] += 1
            hours[when.hour] += 1
            weekdays[when.weekday()] += 1
            months[when.month - 1] += 1
            per_year[when.year] += 1
            (my_emoji if mine else their_emoji).update(EMOJI.findall(text))
            if mine:
                tot["laughs"] += bool(LAUGH.search(text))
                tot["media"] += kind in backup.MEDIA
            # a new conversation starts after 6 quiet hours
            if prev is None or when - prev[0] > dt.timedelta(hours=6):
                p["i_start" if mine else "they_start"] += 1
            prev = (when, mine)
        reach.update(chat_days)
        first = min(first or msgs[0][0], msgs[0][0])
        last = max(last or msgs[-1][0], msgs[-1][0])
        people.append(dict(
            name=name, sent=p["sent"], received=p["received"], total=len(msgs),
            streak=backup.longest_streak(chat_days), days=len(chat_days),
            i_start=p["i_start"], they_start=p["they_start"],
            new=first_years.get(person) in years,
            since=msgs[0][0].date().isoformat(),
            daily=dict(collections.Counter(m[0].date().isoformat() for m in msgs)),
            **insights.chat(msgs, EMOJI, LAUGH)))
        tot["sent"] += p["sent"]
        tot["received"] += p["received"]
    groups = backup.groups(years)
    if not days:
        if not groups:
            return None
        dates = [d for g in groups for d in g['daily']]
        return dict(year=years[0] if len(years)==1 else None, people=[], groups=groups,
                    first=min(dates), last=max(dates), sent=0, received=0, years=dict.fromkeys(years,0))
    stamps = sorted(m[0] for _, msgs, _ in chats for m in msgs)
    silence = max(((b-a).total_seconds() for a,b in zip(stamps, stamps[1:])), default=0)
    best_day, best_n = days.most_common(1)[0]
    return dict(
        year=next(iter(years)) if len(years) == 1 else None,
        people=people, people_count=len(chats), sent=tot["sent"], received=tot["received"],
        first=first.date().isoformat(), last=last.date().isoformat(),
        active_days=len(days), streak=backup.longest_streak(days),
        best_day=best_day.isoformat(), best_day_n=best_n,
        hours=[hours[h] for h in range(24)], weekdays=[weekdays[d] for d in range(7)],
        months=[months[m] for m in range(12)], years={y: per_year[y] for y in sorted(per_year)},
        emoji=my_emoji.most_common(8), their_emoji=their_emoji.most_common(5),
        emoji_total=sum(my_emoji.values()), laughs=tot["laughs"], media=tot["media"],
        groups=groups, insights=insights.summary(), silence=silence,
        reach={k.isoformat():v for k,v in reach.items()})


def get_database(refresh):
    """Make sure data/msgstore.db exists: copy from the phone and decrypt if needed."""
    if backup.DB.exists() and not refresh:
        return True
    print("\n1. Getting your backup")
    if refresh or not backup.ENCRYPTED.exists():
        if backup.phone_connected():
            if not backup.pull_backup():
                return False
        elif not backup.ENCRYPTED.exists():
            print(f"  No backup found. Either plug your phone in with USB debugging on (README, step 4),\n"
                  f"  or copy msgstore.db.crypt15 into this folder:\n    {backup.DATA}")
            return False
        else:
            print("  Phone not connected, so using the backup already in data/.")
    print("\n2. Decrypting it")
    return backup.decrypt()


def choose_years(available, wanted):
    worth = [y for y, n in available.items() if n >= 100]  # skip years with a handful of stray messages
    if wanted:
        missing = [y for y in wanted if y not in available]
        if missing:
            sys.exit(f"No messages in {', '.join(map(str, missing))}. Your backup has: {', '.join(map(str, worth))}")
        return sorted(set(wanted))
    print("\n4. Which years?")
    for y in worth:
        print(f"  {y}: {available[y]:>9,} messages")
    if not sys.stdin.isatty():
        return worth or sorted(available)
    answer = input("  Press Enter for all of them, or type the years you want (e.g. 2024 2025): ").strip()
    picked = sorted({int(y) for y in re.findall(r"\d{4}", answer)} & set(available)) if answer else worth
    return picked or worth or sorted(available)


def main():
    ap = argparse.ArgumentParser(description="Build report.html from your WhatsApp backup.")
    ap.add_argument("--years", nargs="+", type=int, help="only these years (default: ask, or all)")
    ap.add_argument("--name", default=None, help="your name, for the report title")
    ap.add_argument("--refresh", action="store_true", help="copy and decrypt a fresh backup first")
    ap.add_argument("--pull", action="store_true", help="only copy the backup off the phone")
    ap.add_argument("--decrypt", action="store_true", help="only decrypt the backup (asks for the key)")
    ap.add_argument("--years-list", action="store_true", help="only list the years in the backup")
    ap.add_argument("--to-phone", action="store_true", help="copy report.html to the phone's Downloads")
    args = ap.parse_args()

    if args.pull:
        sys.exit(0 if backup.phone_connected() and backup.pull_backup() else 1)
    if args.decrypt:
        if not backup.ENCRYPTED.exists():
            sys.exit(f"No backup to decrypt: put msgstore.db.crypt15 in {backup.DATA}")
        sys.exit(0 if backup.decrypt() else 1)
    if args.years_list:
        if backup.phone_connected():
            backup.sync_timezone()
        if not backup.DB.exists():
            sys.exit("Not decrypted yet: run  python report.py --decrypt")
        for y, n in backup.years_available().items():
            print(f"{y}: {n:,} messages")
        return
    if not get_database(args.refresh):
        sys.exit(1)

    print("\n3. Contact names")
    if backup.phone_connected() and backup.sync_contacts():
        print(f"  Saved your contacts to data/contacts.json.")
        if backup.sync_timezone():
            print(f"  Using your phone's time zone: {backup.TIMEZONE.read_text()}")
    elif backup.CONTACTS.exists():
        print("  Phone not connected, using the contacts saved last time.")
    else:
        print("  Phone not connected: people not named by WhatsApp will show as numbers.\n"
              "  Plug the phone in and run this again to get names.")

    years = choose_years(backup.years_available(), args.years)
    name = args.name
    if name is None and sys.stdin.isatty():
        name = input("\n5. Your name for the title (Enter to skip): ").strip()

    print("\nCrunching the numbers...")
    report = {}
    first_years = backup.first_years()
    for period in [[y] for y in years] + ([years] if len(years) > 1 else []):
        label = str(period[0]) if len(period) == 1 else "all"
        print(f"  {label if label != 'all' else 'all years together'}")
        stats = analyse(backup.chats(period), period, first_years)
        if stats:
            stats["me"] = name or ""
            report[label] = stats

    if not report:
        sys.exit("No matching chats. Try --years with a year from --years-list.")
    blob = json.dumps(report, ensure_ascii=False).replace("<", "\\u003c")
    html = (backup.HERE / "template.html").read_text(encoding="utf-8").replace(
        "/*WRAPPED*/", (backup.HERE / "wrapped.js").read_text(encoding="utf-8")
    ).replace("/*DATA*/null", blob)
    out = backup.HERE / "report.html"
    out.write_text(html, encoding="utf-8")
    print(f"\nDone! Open this file in your browser:\n  {out}")
    if args.to_phone:
        if backup.phone_connected() and backup.adb("push", str(out), "/sdcard/Download/WhatsApp report.html") is not None:
            print("Copied to the phone: Files app > Downloads > WhatsApp report.html (open with Chrome).")
        else:
            print("Couldn't copy to the phone: is it plugged in and unlocked?")


if __name__ == "__main__":
    main()
