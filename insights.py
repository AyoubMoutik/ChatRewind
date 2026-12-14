"""Local counters. Only fixed vocabulary and aggregates leave this module."""
from collections import Counter
from statistics import median
import re

MEDIA_NAMES = {1:'Photos', 2:'Audio', 3:'Videos', 9:'Files', 13:'GIFs', 20:'Stickers',
               42:'View once', 43:'View once'}
LEXICON = {
    'Latin Darija': 'salam slm labas labess kifach kidayr kidayra wach wch daba bzaf bzzaf 3lach safi sf wakha makaynch mzyan zwina zwin 7it bghit chno chnu khoya khouya rah ana nta nti fin yallah haniya hhh layhfdek chhal 3afak walakin',
    'Arabic Darija': 'واش دابا بزاف علاش صافي واخا ماشي كيداير مزيان شنو بغيت خويا حيت راه كيفاش كاين شحال عافاك',
    'English': 'the and is a to i my me you your it for yes no hi hello thanks with are this that have how what when do can in on good love just of not will we',
    'French': 'je tu il elle nous vous le la les de du des un une pas est que et pour merci salut bonjour oui non avec mon ma comment ça bien dans au ce sur très',
    'Arabic': 'أنا أنت هذا هذه ذلك في على من إلى عن هو هي لا نعم شكرا كيف ماذا كان أن التي الذي مع عند ما هل اليوم',
}
WORDS = {w:k for k, words in LEXICON.items() for w in words.split()}
LATIN = re.compile(r'(?=[a-z0-9]*[a-z])(?=[a-z0-9]*[23789])[a-z23789]+')
LAUGHS = {'hhhh':re.compile('h{4,}'), 'haha':re.compile('(?:ha){2,}'),
          '😂':re.compile('😂'), '😭':re.compile('😭')}


class Insights:
    def __init__(self):
        self.stats, self.hourly, self.media, self.languages, self.terms, self.laughs = (
            Counter() for _ in range(6))
        self.suhoor = Counter()
        self.dates = Counter()
        self.known_seconds = 0

    def chat(self, msgs, emoji, laugh):
        counts, icons, monthly = Counter(), Counter(), Counter()
        replies = [[], []]
        prev = None
        session = run = 0
        for when, mine, text, kind, seconds in msgs:
            date = when.date().isoformat()
            monthly[date[:7]] += 1
            self.hourly[date + when.strftime(' %H:00')] += 1
            self.dates[date] += 1
            icons.update(emoji.findall(text))
            gap = (when-prev).total_seconds() if prev else 0
            counts['gap'] = max(counts['gap'], gap)
            if not prev or gap > 21600:
                session = run = 0
            elif mine != last:
                replies[mine].append(max(0, gap)/60)
            if gap > 1800:
                session = 0
            session += 1
            run = run+1 if run and mine == last else 1
            self.stats['session'] = max(self.stats['session'], session)
            counts['night'] += when.hour < 5
            if mine:
                self.stats['double'] += run > 1
                self.stats['night'] += when.hour < 5
                if 3 <= when.hour < 6:
                    self.suhoor[date] += 1
                counts['fun'] += bool(laugh.search(text))
                if kind in MEDIA_NAMES:
                    self.media[MEDIA_NAMES[kind]] += 1
                    if kind == 2 and seconds is not None and seconds >= 0:
                        self.stats['audio'] += seconds
                        self.known_seconds += 1
                elif text:
                    self.language(text.lower())
                    self.stats['characters'] += len(text)
            else:
                counts['photos'] += kind == 1
                counts['run'] = max(counts['run'], run)
                if kind == 2 and seconds and seconds > 0:
                    counts['audio'] += seconds
            prev, last = when, mine
        return dict(counts, monthly=monthly, icon=icons.most_common(1)[0][0] if icons else '',
                    their_reply=median(replies[0]) if replies[0] else None,
                    samples=len(replies[0]), reply=median(replies[1]) if replies[1] else None)

    def language(self, text):
        words = re.findall(r"[^\W_]+", text)
        self.stats['words'] += len(words)
        for w in words:
            lang = WORDS.get(w)
            if lang and 'Darija' in lang:
                self.terms[w] += 1
            if not lang and LATIN.fullmatch(w):
                lang = 'Latin Darija'
            if not lang and re.fullmatch('[ء-ي]+', w):
                lang = 'Arabic'
            self.languages[lang or 'Other'] += 1
        for key, pattern in LAUGHS.items():
            self.laughs[key] += bool(pattern.search(text))
        for seq in re.findall('h{2,}', text):
            self.stats['longest'] = max(self.stats['longest'], len(seq))

    def summary(self):
        return dict(stats=self.stats, media=self.media, languages=self.languages,
                    terms=dict(self.terms.most_common(8)), laughs=self.laughs,
                    suhoor=self.suhoor, dates=self.dates, known=self.known_seconds,
                    peak=self.hourly.most_common(1)[0] if self.hourly else None)
