#!/usr/bin/env python3
"""Серия «Дубай в цифрах» (sx_*): живой фон на весь ролик, растущие столбики и счётчики, голос, бегущие субтитры.
usage: python3 city_render.py <id> ...   Фон: ветка property-media, папка broll (OSN_BROLL). Голос: property/voice/<id>_<n>.mp3
Сцены: hero (крупный заголовок), bars (рейтинг, растёт по мере рассказа), count (счётчик), ask (вопрос и призыв)."""
import os, re, subprocess, sys
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BROLL = os.environ.get('OSN_BROLL', '/home/claude/work/broll')
OUT = os.environ.get('OSN_OUT', '/home/claude/work/out')
W, H, FPS = 1080, 1920, 30
MID, SAND, BLUE, WHITE, SLATE = (14, 24, 38), (201, 178, 138), (92, 124, 160), (255, 255, 255), (186, 196, 208)
X0, X1 = 72, 1008
_f = {}


def F(w, s):
    if (w, s) not in _f:
        _f[w, s] = ImageFont.truetype('%s/fonts/Rubik_%s.ttf' % (REPO, {4: '400Regular', 5: '500Medium', 6: '600SemiBold', 7: '700Bold'}[w]), s)
    return _f[w, s]


def wrap(d, text, font, maxw):
    out = []
    for para in text.split('\n'):
        line = ''
        for word in para.split():
            t = (line + ' ' + word).strip()
            if d.textlength(t, font=font) <= maxw: line = t
            else: out.append(line); line = word
        out.append(line)
    return out


def fit(d, text, w, size, maxw, maxl):
    while size > 48:
        ls = wrap(d, text, F(w, size), maxw)
        if len(ls) <= maxl and all(d.textlength(l, font=F(w, size)) <= maxw for l in ls): break
        size -= 4
    return size, wrap(d, text, F(w, size), maxw)


ease = lambda x: 1 - (1 - min(1, max(0, x))) ** 3


def dur(p):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', p]))


def mask(strong):
    y = np.linspace(0, 1, H, dtype=np.float32)
    k = np.interp(y, [0, .1, .3, .5, .75, 1], [.72, .74, .92, .74, .34, .18] if not strong else [.56, .52, .44, .42, .34, .18])
    return cv2.merge([(k * 255).astype(np.uint8).reshape(H, 1).repeat(W, 1)] * 3)


SOFT, HARD = mask(False), mask(True)


def background(clip, ss, n):
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-stream_loop', '-1', '-ss', str(ss), '-i', '%s/%s.mp4' % (BROLL, clip), '-vf',
                          'scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,fps=%d' % (W, H, W, H, FPS), '-frames:v', str(n),
                          '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
    last = None
    for i in range(n):
        b = p.stdout.read(W * H * 3)
        if len(b) == W * H * 3: last = np.frombuffer(b, np.uint8).reshape(H, W, 3)
        z = 1 + .07 * i / max(1, n)
        yield cv2.warpAffine(last, np.float32([[z, 0, W / 2 * (1 - z)], [0, z, H / 2 * (1 - z)]]), (W, H))
    p.stdout.close(); p.wait()


NUM = [('eight million seats', '8 million seats'), ('to fifty four million', 'to 54 million'), ('Singapore, forty three', 'Singapore, 43'), ('Seoul, forty five', 'Seoul, 45'), ('forty eight million', '48 million'),
       ('Dubai, fifty four million', 'Dubai, 54 million'), ('three hundred metre', '300 metre'), ('Thirty one in', '31 in'), ('Thirty seven in', '37 in'), ('one hundred and twenty two', '122'),
       ('Eight hundred and twenty eight', '828'), ('Seven hundred and twenty five', '725'), ('twenty twenty five', '2025'), ('Nine thousand eight hundred', '9,800'), ('seven thousand eight hundred', '7,800'),
       ('sixteen thousand five hundred', '16,500'), ('sixty three billion dollars', '$63\u00a0billion'),
       ('Three point two five million', '3.25 million'), ('three point one seven', '3.17 million'), ('nineteen ninety', '1990'), ('six and a half million', '6.5 million'), ('eighteen and a half million', '18.5 million'),
       ('One million dollars', '$1 million'), ('sixteen square', '16 square'), ('twenty two', '22'), ('twenty eight', '28'), ('thirty three', '33'), ('thirty four', '34'), ('sixty two. Almost', '62. Almost'),
       ('a hundred and eighty three', '183'), ('two hundred and seventy eight thousand', '278,000'), ('the year two thousand', '2000'), ('eight hundred and sixty two thousand', '862,000'), ('four point eight six million', '4.86 million'),
       ('a hundred and forty thousand', '140,000'), ('ten million dollar', '$10 million'), ('forty two', '42'), ('sixty two', '62'), ('seventy eight', '78'), ('eighty six', '86'), ('five hundred and twenty five homes', '525 homes'),
       ('nine billion dollars', '$9 billion'), ('twenty twenty nine', '2029'), ('Thirty kilometres, fourteen', '30 km, 14'), ('eight hundred and fifty dirhams', 'AED 850'), ('one thousand and forty nine', 'AED 1,049'),
       ('twenty three percent', '23%'), ('fifteen to thirty percent', '15 to 30%'), ('one thousand nine hundred and fifty dirhams', 'AED 1,950'), ('five thousand five hundred and seventy five', 'AED 5,575'), ('Five million is', '5 million is'),
       ('two hundred and sixty million', '260 million'), ('a hundred and six million', '106 million'), ('Ninety five million', '95 million'), ('twenty thirty two', '2032'), ('Four hundred gates', '400 gates'),
       ('a hundred and fifty million', '150 million'), ('two thousand and one', '2001'), ('Seven million tons', '7 million tons'), ('Five hundred and sixty hectares', '560 hectares'), ('eighty thousand', '80,000')]


def chunks(text):
    for a, b in NUM: text = text.replace(a, b)
    text = text.replace('AED ', 'AED\u00a0').replace('$10 m', '$10\u00a0m')
    return _chunks(text)


def _chunks(text):
    """субтитры по 2-5 слов, время пропорционально длине"""
    out = []
    for sent in re.split(r'(?<=[.,?!])\s+', text):
        ws = sent.split(' ')
        while ws:
            n = 4 if len(ws) not in (5, 6) else (len(ws) + 1) // 2
            out.append(' '.join(ws[:n])); ws = ws[n:]
    tot = sum(len(c) + 3 for c in out); t = 0; res = []
    for c in out:
        k = (len(c) + 3) / tot; res.append((t, t + k, c.rstrip('.,'))); t += k
    return res


def draw_common(d, src):
    d.ellipse([X0, 214, X0 + 34, 248], outline=WHITE, width=6)
    d.text((X0 + 50, 212), 'osnova.property', font=F(5, 32), fill=WHITE)
    y = 1618
    for l in wrap(d, src + ' · Statistics only, not advice', F(4, 22), 800)[:2]:
        d.text((X0, y), l, font=F(4, 22), fill=SLATE); y += 30


def caption(d, text, t, T, y=1440):
    for a, b, c in chunks(text):
        if a <= t / T < b:
            s, ls = fit(d, c, 6, 58, 860, 2)
            for l in ls:
                d.text((W / 2, y), l, font=F(6, s), fill=WHITE, anchor='ma', stroke_width=5, stroke_fill=MID); y += int(s * 1.2)
            return


def scene_frame(im, sc, i, n, T, sp, last):
    d = ImageDraw.Draw(im); t = i / FPS; k = sc['k']
    draw_common(d, sp['src'])
    if k in ('hero', 'ask'):
        s, ls = fit(d, sc['head'], 7, 118 if k == 'hero' else 104, X1 - X0, 5)
        lh = int(s * 1.12); y = (1330 if k == 'hero' else 1290) - len(ls) * lh
        dy = 0 if sc.get('first') else int(40 * (1 - ease(t / .35)))
        if sc.get('eye'): d.text((X0, y - 70 + dy), sc['eye'], font=F(6, 42), fill=SAND, stroke_width=4, stroke_fill=MID)
        for li, l in enumerate(ls):
            hot = sc.get('hot') and li >= len(ls) - sc['hot']
            d.text((X0, y + li * lh + dy), l, font=F(7, s), fill=SAND if hot else WHITE)
        if k == 'ask':
            d.rectangle([X0, 1452, X1, 1556], fill=SAND)
            d.text((W / 2, 1504), 'Details in DM · osnova.property', font=F(6, 40), fill=MID, anchor='mm')
        else: caption(d, sc['say'], t, T)
        return
    s, ls = fit(d, sc['title'], 6, 68, X1 - X0, 2); y = 320
    for l in ls: d.text((X0, y), l, font=F(6, s), fill=WHITE); y += int(s * 1.18)
    if sc.get('sub'): d.text((X0, y + 10), sc['sub'], font=F(4, 34), fill=SLATE)
    if k == 'bars':
        rows, new = sc['rows'], sc.get('new', 0); mx = sc.get('mx') or max(r[1] for r in rows)
        slots = sc.get('slots') or len(rows); rh = min(250, 850 // slots); y = 540; fs = 44 if rh < 180 else 54
        for ri, (lab, val, disp, hot) in enumerate(rows):
            if ri < new: g = 1
            else: g = ease((t - .15 - .55 * (ri - new)) / .9)
            if g <= 0: y += rh; continue
            col = SAND if hot else BLUE
            x = X0; fl = sp.get('flags', {}).get(lab)
            if fl:
                im.paste(flag(fl), (X0, y + 4 + (fs - 44) // 2)); x += 74
            d.text((x, y), lab, font=F(5, fs), fill=WHITE); top = y + fs + 18; bh = rh - fs - 58 if rh < 180 else 104
            bw = max(8, int(690 * val / mx * g)); d.rectangle([X0, top, X0 + bw, top + bh], fill=col)
            num = disp(val * g) if callable(disp) else disp
            d.text((X0 + bw + 22, top + bh // 2), num, font=F(7, 58 if rh < 180 else 78), fill=SAND if hot else WHITE, anchor='lm')
            y += rh
    if k == 'count':
        a, b = sc['a'], sc['b']; g = ease(t / min(1.5, T * .7)); v = a + (b - a) * g
        txt = sc['fmt'](v); size = 230
        while d.textlength(sc['fmt'](b), font=F(7, size)) > X1 - X0: size -= 6
        d.text((X0, 720), txt, font=F(7, size), fill=SAND)
        yy = 720 + int(size * 1.2) + 20
        for l in wrap(d, sc['label'], F(5, 52), X1 - X0): d.text((X0, yy), l, font=F(5, 52), fill=WHITE); yy += 66
        if sc.get('bar'):
            d.rectangle([X0, yy + 40, X1, yy + 72], fill=(60, 76, 98)); d.rectangle([X0, yy + 40, X0 + int((X1 - X0) * sc['bar'] * g), yy + 72], fill=SAND)
    caption(d, sc['say'], t, T)


_fl = {}


def flag(c):
    if c not in _fl:
        p = next(p for p in ('%s/assets/flags/%s.png' % (REPO, x) for x in (c, c.upper())) if os.path.exists(p))
        _fl[c] = Image.open(p).convert('RGB').resize((60, 42), Image.LANCZOS)
    return _fl[c]


def build(rid):
    import json
    sp = SPECS[rid]; os.makedirs(OUT, exist_ok=True); say = json.load(open('%s/property/voice/%s.json' % (REPO, rid)))['parts']
    assert len(say) == len(sp['scenes'])
    tmp = '%s/%s_v.mp4' % (OUT, rid); ts = []
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H), '-r', str(FPS), '-i', '-', '-c:v', 'libx264',
                            '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', tmp], stdin=subprocess.PIPE)
    for i, sc in enumerate(sp['scenes']):
        last = i == len(sp['scenes']) - 1; sc['say'] = say[i]; sc['first'] = i == 0
        T = dur('%s/property/voice/%s_%d.mp3' % (REPO, rid, i)); n = round((T + (.22 if not last else 1.7)) * FPS); ts.append(n / FPS)
        m = SOFT if sc['k'] in ('hero', 'ask') else HARD
        for j, fr in enumerate(background(sc['clip'], sc.get('ss', 0), n)):
            im = Image.fromarray(cv2.multiply(fr, m, scale=1 / 255)); scene_frame(im, sc, j, n, T, sp, last); enc.stdin.write(im.tobytes())
    enc.stdin.close(); enc.wait()
    inp, fc = [], ''
    for i, t in enumerate(ts):
        inp += ['-i', '%s/property/voice/%s_%d.mp3' % (REPO, rid, i)]; fc += '[%d:a]aresample=44100,apad=whole_dur=%.3f,atrim=0:%.3f[a%d];' % (i + 1, t, t, i)
    tot = sum(ts); k = len(ts)
    fc += ''.join('[a%d]' % i for i in range(k)) + 'concat=n=%d:v=0:a=1[v];[%d:a]volume=0.17,afade=t=in:d=0.6,afade=t=out:st=%.2f:d=1.4[m];[v][m]amix=inputs=2:duration=first:normalize=0,aformat=channel_layouts=stereo,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=44100[a]' % (k, k + 1, tot - 1.5)
    out = '%s/%s.mp4' % (OUT, rid)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', tmp] + inp + ['-stream_loop', '-1', '-i', '%s/assets/music/%s' % (REPO, sp['music']), '-filter_complex', fc, '-map', '0:v', '-map', '[a]',
                    '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-t', '%.3f' % tot, '-movflags', '+faststart', out], check=True)
    os.remove(tmp); print(rid, '%.1f с' % tot, '%.1f МБ' % (os.path.getsize(out) / 1e6), flush=True)


M = ['leberch-dark-documentary-628700.mp3', 'nastelbom-cinematic-cinematic-music-623748.mp3', 'vaitsez-vlog-vlog-beat-620108.mp3', 'hot_dope-epic-4-625768.mp3', 'mixkit-driving-ambition-32.mp3']
i0 = lambda v: '{:,.0f}'.format(v)
hero = lambda head, clip, hot=0, eye=None: dict(k='hero', head=head, clip=clip, hot=hot, eye=eye)
ask = lambda head, clip: dict(k='ask', head=head, clip=clip)
count = lambda title, a, b, fmt, label, clip, **kw: dict(k='count', title=title, a=a, b=b, fmt=fmt, label=label, clip=clip, **kw)
bars = lambda title, sub, rows, new, clip, mx=None: dict(k='bars', title=title, sub=sub, rows=rows, new=new, clip=clip, mx=mx, slots={62: 6, 100: 4}.get(mx))
m2 = lambda v: '%d m²' % round(v)
mil = lambda v: '%.2fM' % v
MR = [('Monaco', 16, m2, 0), ('Hong Kong', 23, m2, 0), ('Singapore', 28, m2, 0), ('London', 33, m2, 0), ('New York', 34, m2, 0), ('Dubai', 62, m2, 1)]
TR = [('London', 42, i0, 0), ('New York', 62, i0, 0), ('Hong Kong', 78, i0, 0), ('Dubai', 86, i0, 1)]
FL = {'Monaco': 'mc', 'Hong Kong': 'hk', 'Singapore': 'sg', 'London': 'gb', 'New York': 'us', 'Dubai': 'ae', 'UAE': 'ae', 'United States': 'us', 'Amsterdam': 'nl', 'Seoul': 'kr', 'China': 'cn', 'United Kingdom': 'gb'}
aed = lambda v: 'AED ' + i0(v)
m1 = lambda v: '%.1fM' % v
AR = [('Amsterdam', 41.8, m1, 0), ('Singapore', 43.3, m1, 0), ('Seoul', 45.0, m1, 0), ('London', 48.3, m1, 0), ('Dubai', 54.0, m1, 1)]
SPECS = {
 'sx_indians': {'music': M[2], 'flags': FL, 'src': 'UN DESA, International Migrant Stock 2024', 'scenes': [
   hero('More Indians live in the UAE than in the USA', 'airport_1', 1),
   bars('Born in India, living in', 'UN estimate, 2024', [('UAE', 3.25, mil, 1), ('United States', 3.17, mil, 0)], 0, 'downtown_1'),
   hero('The largest Indian community abroad', 'marina_2', 1, 'UAE'),
   count('Indians living abroad', 6.5, 18.5, lambda v: '%.1fM' % v, 'up from 6.5M in 1990', 'plane_3'),
   hero('Homes. Shops. Offices.', 'timelapse_1', 1, 'They all need'),
   ask('Where did you move from?', 'downtown_3')]},
 'sx_million': {'music': M[3], 'flags': FL, 'src': 'Knight Frank, The Wealth Report 2026. Prime residential, end of 2025', 'scenes': [
   hero('What does $1,000,000 buy?', 'money_1', 1),
   bars('$1 million of luxury home', 'square metres', MR[:1], 0, 'marina_2', 62),
   bars('$1 million of luxury home', 'square metres', MR[:3], 1, 'marina_2', 62),
   bars('$1 million of luxury home', 'square metres', MR[:5], 3, 'downtown_0', 62),
   bars('$1 million of luxury home', 'square metres', MR, 5, 'downtown_1', 62),
   count('Dubai five years earlier', 62, 183, m2, 'for the same $1 million. Now it is 62 m²', 'downtown_2'),
   ask('Still cheap? Or are you late?', 'downtown_3')]},
 'sx_residents': {'music': M[4], 'src': 'Digital Dubai population dashboard, 24 Dec 2026; Dubai Municipality (2000)', 'scenes': [
   hero('+1 person every 2 minutes', 'night_0', 1, 'Dubai, 2026'),
   count('Dubai this year', 0, 278000, lambda v: '+' + i0(v), 'new residents in 2026', 'airport_1'),
   count('Dubai in 2000', 0, 862387, i0, 'people in the whole city', 'szr_1', bar=.17),
   count('Dubai today', 862387, 4858397, lambda v: '%.2fM' % (v / 1e6), 'people. 5.6 times more than in 2000', 'timelapse_1', bar=.97),
   count('To 5 million', 278000, 142000, i0, 'people left', 'metro_1'),
   ask('How many will stay?', 'downtown_3')]},
 'sx_tenm': {'music': M[0], 'flags': FL, 'src': 'Knight Frank, Global Super-Prime Intelligence, Q3 2026. Homes sold for US$10M+', 'scenes': [
   hero('Where do the most $10M homes sell?', 'marina_2', 1),
   bars('$10M+ homes sold', 'Q3 2026', TR[:2], 0, 'downtown_0', 100),
   bars('$10M+ homes sold', 'Q3 2026', TR[:3], 2, 'downtown_0', 100),
   bars('$10M+ homes sold', 'Q3 2026', TR, 3, 'downtown_1', 100),
   count('Dubai, 12 months', 0, 525, i0, 'homes at $10M+. Total: $9.25 billion', 'jlt_1'),
   ask('Would you have guessed Dubai?', 'downtown_3')]},
 'sx_metro': {'music': M[1], 'src': 'RTA; Khaleej Times, Sept 2026; DLD ready office sales, medians, 2025 and 2026 to 26 Dec', 'scenes': [
   hero('This metro line opens in 2029', 'metro_3', 1),
   count('Dubai Metro Blue Line', 0, 14, i0, 'stations on 30 km. One stop: Silicon Oasis', 'metro_1'),
   bars('Silicon Oasis office price', 'AED per sq ft, ready offices', [('2025', 850, aed, 0), ('2026', 1049, aed, 1)], 0, 'metro_1', 1650),
   count('One year', 0, 23, lambda v: '+%d%%' % round(v), 'and no trains yet', 'metro_3'),
   hero('+15 to 30%', 'night_0', 1, 'Land near new stations, RTA estimate'),
   ask('Buy before the station opens, or after?', 'timelapse_1')]},
 'sx_opus': {'music': M[0], 'src': 'DLD registered ready office sales, 2026 to 26 Dec, medians. The Opus: 16 sales, Business Bay: 704', 'scenes': [
   hero('A Dubai office tower with a hole in the middle', 'bbay_0', 1),
   hero('The Opus by Zaha Hadid', 'bbay_1', 1, 'Business Bay, Dubai'),
   bars('Office price, 2026', 'AED per sq ft', [('Business Bay', 1950, aed, 0)], 0, 'downtown_0', 9000),
   bars('Office price, 2026', 'AED per sq ft', [('Business Bay', 1950, aed, 0), ('The Opus', 5575, aed, 1)], 1, 'downtown_0', 9000),
   count('Same district', 1, 2.9, lambda v: '%.1fx' % v, 'the price per sq ft', 'downtown_1'),
   ask('Paying for the office, or the architect?', 'downtown_3')]},
 'sx_airport': {'music': M[4], 'flags': FL, 'src': 'OAG Busiest Airports 2026, scheduled international departing seats, via Khaleej Times, 2 Dec 2026', 'scenes': [
   hero('Lost 8 million seats. Still number one', 'airport_1', 2, 'Dubai airport, 2026'),
   count('Dubai International', 62.4, 54.0, m1, 'international departing seats in 2026. Down 13% in a year', 'plane_3'),
   bars('Busiest international airports', 'million departing seats, 2026', AR[:3], 0, 'traffic_2', 62),
   bars('Busiest international airports', 'million departing seats, 2026', AR[:4], 3, 'traffic_2', 62),
   bars('Busiest international airports', 'million departing seats, 2026', AR, 4, 'airport_1', 62),
   ask('Which airport did you fly through this year?', 'night_0')]},
 'sx_towers': {'music': M[3], 'flags': FL, 'src': 'CTBUH, completed buildings of 300 m or taller, July 2025, via Gulf News; Khaleej Times', 'scenes': [
   hero('The UAE has more 300-metre towers than the USA', 'downtown_0', 1),
   bars('Towers of 300 m or taller', 'completed, July 2025', [('United States', 31, i0, 0), ('UAE', 37, i0, 1)], 0, 'szr_1', 122),
   bars('Towers of 300 m or taller', 'completed, July 2025', [('United States', 31, i0, 0), ('UAE', 37, i0, 1), ('China', 122, i0, 0)], 2, 'szr_1', 122),
   count('Burj Khalifa', 0, 828, lambda v: '%d m' % round(v), 'the tallest building on Earth', 'downtown_2', bar=1),
   count('Burj Azizi, under construction', 0, 725, lambda v: '%d m' % round(v), 'planned height, Sheikh Zayed Road', 'timelapse_3', bar=.876),
   ask('How high would you live?', 'downtown_3')]},
 'sx_wealth': {'music': M[1], 'flags': FL, 'src': 'Henley & Partners / New World Wealth, 2025 forecast, via Khaleej Times, 24 Jun 2025', 'scenes': [
   hero('No country attracted more millionaires than the UAE', 'marina_2', 1, '2025'),
   count('Millionaires moving to the UAE', 0, 9800, lambda v: '+' + i0(v), 'net inflow, 2025 forecast. A record', 'plane_3'),
   bars('Millionaires moving out', 'net outflow, 2025 forecast', [('China', 7800, i0, 0), ('United Kingdom', 16500, i0, 1)], 0, 'airport_1', 20000),
   count('Wealth arriving in the UAE', 0, 63, lambda v: '$%dB' % round(v), 'with the new millionaires, 2025 estimate', 'money_1'),
   hero('Homes. Offices. Schools.', 'timelapse_1', 1, 'That money needs'),
   ask('What would make you move?', 'downtown_3')]},
 'sx_dwc': {'music': M[0], 'src': 'Dubai Media Office, 28 Apr 2024; Gulf News, Aug 2026; ACI World, 2025 total passengers', 'scenes': [
   hero('Dubai is building an airport for 260 million people a year', 'plane_3', 2),
   bars('Passengers a year', 'million. Busiest airports, 2025', [('Atlanta, busiest on Earth', 106.3, m1, 0), ('Dubai International', 95.2, m1, 0)], 0, 'airport_1', 330),
   bars('Passengers a year', 'million. 2025 traffic vs planned capacity', [('Atlanta, busiest on Earth', 106.3, m1, 0), ('Dubai International', 95.2, m1, 0), ('Al Maktoum, planned', 260, lambda v: '%dM' % round(v), 1)], 2, 'airport_1', 330),
   count('Al Maktoum International', 0, 400, i0, 'aircraft gates. Five parallel runways', 'traffic_2'),
   count('First phase', 2026, 2032, lambda v: '%d' % round(v), 'for 150 million passengers a year', 'timelapse_3'),
   ask('Where will everyone who works there live?', 'night_0')]},
 'sx_palm': {'music': M[2], 'src': 'Gulf News, 2021; CNN Travel, 2021 (Nakheel figures)', 'scenes': [
   hero('In 2001 this island was open sea', 'palm_0', 2, 'Palm Jumeirah, Dubai'),
   count('Rock from the Hajar mountains', 0, 7, lambda v: '%dM tons' % round(v), 'went into the island', 'palm_0', ss=6),
   count('New land', 0, 560, lambda v: '%d ha' % round(v), 'made of sand from the seabed', 'marina_2'),
   hero('Six years later people moved in', 'downtown_2', 2, '2007'),
   count('Palm Jumeirah today', 0, 80000, i0, 'residents, nearly. Source: Nakheel', 'timelapse_1'),
   ask('Would you live on land that did not exist?', 'downtown_3')]},
}

if __name__ == '__main__':
    for r in sys.argv[1:]: build(r)
