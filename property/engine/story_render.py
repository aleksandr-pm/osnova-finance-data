#!/usr/bin/env python3
"""OSNOVA story Reels renderer (design system B): b-roll scenes + data cards + ElevenLabs voice + music.
usage: python3 render.py <id> [<id> ...]   (specs in SPECS below)"""
import json, os, subprocess, sys
from PIL import Image, ImageDraw, ImageFont

REPO = '/home/claude/osnova-finance-data'
BROLL = os.environ.get('OSN_BROLL', '/home/claude/work/broll')
OUT = os.environ.get('OSN_OUT', '/home/claude/work/out')
TMP = os.environ.get('OSN_TMP', '/home/claude/work/tmp')
W, H = 1080, 1920
NAVY, MID, INK = (27, 47, 74), (14, 24, 38), (22, 38, 61)
SAND, SLATE, BRICK, WHITE = (201, 178, 138), (148, 160, 178), (214, 110, 84), (255, 255, 255)
TILE = (38, 58, 92)
F = lambda w, s: ImageFont.truetype('%s/fonts/Rubik_%s.ttf' % (REPO, {4: '400Regular', 5: '500Medium', 6: '600SemiBold', 7: '700Bold'}[w]), s)
X0, X1 = 72, 1008
BRAND = 'OSNOVA Property · UAE, by the numbers · Statistics only'


def wrap(d, text, font, maxw):
    out = []
    for para in text.split('\n'):
        line = ''
        for word in para.split():
            t = (line + ' ' + word).strip()
            if d.textlength(t, font=font) <= maxw: line = t
            else:
                if line: out.append(line)
                line = word
        out.append(line)
    return out


def fit(d, text, weight, size, maxw, maxlines, minsize=56):
    while size > minsize:
        f = F(weight, size); ls = wrap(d, text, f, maxw)
        if len(ls) <= maxlines and all(d.textlength(l, font=f) <= maxw for l in ls): return f, ls
        size -= 4
    f = F(weight, minsize); return f, wrap(d, text, f, maxw)


def ring(d, cx=975, cy=250, r=27, col=WHITE):
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=col, width=8)


def footer(d, src):
    f = F(4, 22); y = 1612
    for l in wrap(d, src, f, X1 - X0)[:2]:
        d.text((X0, y), l, font=f, fill=SLATE); y += 32
    d.text((X0, y), BRAND, font=f, fill=SLATE)


def cta(d):
    d.rectangle([X0, 1452, X1, 1560], fill=SAND)
    f = F(5, 38); t = 'Details in DM · osnova.property'
    d.text(((W - d.textlength(t, font=f)) / 2, 1484), t, font=f, fill=MID)


def hero_overlay(sc, src, last):
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    g = Image.new('L', (1, H))
    for y in range(H):
        a = 70 if y < 500 else 70 + (y - 500) / 620 * 185 if y < 1120 else 255
        g.putpixel((0, y), int(min(255, a)))
    grad = Image.new('RGBA', (W, H), MID + (0,)); grad.putalpha(g.resize((W, H)))
    im = Image.alpha_composite(im, grad)
    d = ImageDraw.Draw(im); ring(d)
    f, ls = fit(d, sc['head'], 5, 104, X1 - X0, 4)
    lh = int(f.size * 1.18); ytop = min(1080, (1400 if last else 1560) - len(ls) * lh)
    d.text((X0, ytop - 76), sc['eye'].upper(), font=F(5, 36), fill=SAND)
    for i, l in enumerate(ls): d.text((X0, ytop + i * lh), l, font=f, fill=WHITE)
    if last: cta(d)
    footer(d, src)
    return im


def card(sc, src, last):
    im = Image.new('RGBA', (W, H), (NAVY if sc.get('bg') != 'mid' else MID) + (255,))
    d = ImageDraw.Draw(im); ring(d)
    d.text((X0, 232), sc['eye'].upper(), font=F(5, 36), fill=SAND)
    if 'tiles' in sc:
        n = len(sc['tiles']); th = 560 if n == 1 else 420; gap = 24
        y = 470 if n > 1 else 600
        for big, label, col in sc['tiles']:
            d.rectangle([X0, y, X1, y + th], fill=TILE)
            f, ls = fit(d, big, 6, 230 if n == 1 else 180, X1 - X0 - 96, 1, 110)
            if d.textlength(ls[0], font=f) > X1 - X0 - 96 or len(ls) > 1: f, ls = fit(d, big, 6, 120, X1 - X0 - 96, 2, 70)
            for li, l in enumerate(ls[:2]): d.text((X0 + 48, y + 56 + li * int(f.size * 1.1)), l, font=f, fill={'sand': SAND, 'brick': BRICK, 'white': WHITE}[col])
            fl = F(4, 44); yy = y + 56 + int(f.size * 1.12) * min(2, len(ls)) + 24
            for l in wrap(d, label, fl, X1 - X0 - 96)[:3]:
                d.text((X0 + 48, yy), l, font=fl, fill=WHITE); yy += 58
            y += th + gap
    if 'rows' in sc:
        y = 380
        if sc.get('title'):
            f, ls = fit(d, sc['title'], 5, 76, X1 - X0, 2)
            for l in ls: d.text((X0, y), l, font=f, fill=WHITE); y += int(f.size * 1.2)
            y += 40
        for i, (lab, val) in enumerate(sc['rows']):
            hot = (i == sc['hot']) if 'hot' in sc else i == len(sc['rows']) - 1
            d.rectangle([X0, y, X1, y + 180], fill=TILE if hot else (32, 50, 80))
            d.text((X0 + 40, y + 34), lab, font=F(4, 40), fill=WHITE if hot else SLATE)
            fv = F(6, 64); d.text((X0 + 40, y + 92), val, font=fv, fill=SAND if hot else WHITE)
            y += 204
    if last: cta(d)
    footer(d, src)
    return im


def dur(p):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', p]).strip())


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode: sys.exit('ffmpeg failed: ' + r.stderr[-1500:])


def build(rid):
    sp = SPECS[rid]; os.makedirs(OUT, exist_ok=True); os.makedirs(TMP, exist_ok=True)
    segs = []; total = 0
    for i, sc in enumerate(sp['scenes']):
        mp3 = '%s/property/voice/%s_%d.mp3' % (REPO, rid, i)
        last = i == len(sp['scenes']) - 1
        silent = sp.get('silent')
        t = sc['t'] if silent else dur(mp3) + (0.35 if not last else 1.6); total += t
        png = '%s/%s_%d.png' % (TMP, rid, i)
        (hero_overlay if sc['k'] == 'hero' else card)(sc, sp['src'], last).save(png)
        seg = '%s/%s_%d.mp4' % (TMP, rid, i)
        if sc['k'] == 'hero':
            vf = ('[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,fps=30,eq=saturation=0.85[b];'
                  '[1:v]format=rgba,fade=in:st=0:d=0.25:alpha=1[o];[b][o]overlay=0:0,format=yuv420p[v]')
            cmd = ['ffmpeg', '-v', 'error', '-y', '-stream_loop', '-1', '-ss', str(sc.get('ss', 0)), '-i', '%s/%s.mp4' % (BROLL, sc['clip']), '-loop', '1', '-i', png]
        else:
            vf = '[0:v]fps=30,format=yuv420p,fade=in:st=0:d=0.2[v]'
            cmd = ['ffmpeg', '-v', 'error', '-y', '-loop', '1', '-i', png, '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo']
        cmd += (['-f', 'lavfi', '-t', '%.3f' % t, '-i', 'anullsrc=r=44100:cl=stereo'] if silent else ['-i', mp3]) + ['-filter_complex', vf + ';[2:a]aresample=44100,apad=whole_dur=%.3f[a]' % t, '-map', '[v]', '-map', '[a]', '-t', '%.3f' % t,
                '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-r', '30', '-c:a', 'aac', '-b:a', '160k', '-ac', '2', seg]
        run(cmd); segs.append(seg)
    lst = '%s/%s.txt' % (TMP, rid); open(lst, 'w').write(''.join("file '%s'\n" % s for s in segs))
    raw = '%s/%s_raw.mp4' % (TMP, rid)
    run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', raw])
    out = '%s/%s.mp4' % (OUT, rid)
    run(['ffmpeg', '-v', 'error', '-y', '-i', raw, '-stream_loop', '-1', '-i', '%s/assets/music/%s' % (REPO, sp['music']), '-filter_complex',
         '[1:a]volume=%s,afade=t=in:d=1,afade=t=out:st=%.2f:d=1.5[m];[0:a]volume=1.0[v];[v][m]amix=inputs=2:duration=first:normalize=0,volume=6dB,alimiter=limit=0.95[a]' % ('0.5' if sp.get('silent') else '0.16', total - 1.6),
         '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-t', '%.3f' % total, '-movflags', '+faststart', out])
    # выравнивание громкости к средней -19 дБ
    import re
    mv = float(re.search(r'mean_volume: (-?[\d.]+)', subprocess.run(['ffmpeg', '-i', out, '-af', 'volumedetect', '-vn', '-f', 'null', '-'], capture_output=True, text=True).stderr).group(1))
    if abs(-19 - mv) > 1:
        lv = out[:-4] + '_lv.mp4'
        run(['ffmpeg', '-v', 'error', '-y', '-i', out, '-af', 'volume=%.1fdB,alimiter=limit=0.95' % (-19 - mv), '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart', lv]); os.replace(lv, out)
    print(rid, '%.1fs' % total, '%.1f MB' % (os.path.getsize(out) / 1e6))


H_ = lambda eye, head, clip, ss=0: {'k': 'hero', 'eye': eye, 'head': head, 'clip': clip, 'ss': ss}
SPECS = {
 'st10_n1': {'music': 'leberch-dark-documentary-628700.mp3',
  'src': 'WAM / ADGM, Dec 2026; CBRE UAE Real Estate Market Review Q2 and Q3 2026',
  'scenes': [
   H_('Abu Dhabi, 2026', '26 global firms moved in', 'glass_0'),
   {'k': 'card', 'eye': 'What they manage', 'tiles': [('$6 trillion+', 'in global assets, managed by firms that set up in ADGM since January 2026', 'sand')]},
   H_('The problem', 'They all need offices.', 'officein_2'),
   {'k': 'card', 'bg': 'mid', 'eye': 'Abu Dhabi offices', 'tiles': [('96%', 'occupied. Almost nothing is free (CBRE, Q3 2026)', 'brick')]},
   {'k': 'card', 'eye': 'Demand faster than supply', 'tiles': [('+16%', 'average office rent in Abu Dhabi, year on year (CBRE, Q2 2026)', 'sand')]},
   H_('Where the pressure is', 'Offices, not apartments.', 'handshake_1')]},
 'st10_n2': {'music': 'nastelbom-cinematic-cinematic-music-623748.mp3',
  'src': 'DIFC H1 2026 results; CBRE UAE Real Estate Market Review Q3 2026',
  'scenes': [
   H_('DIFC, Dubai, 2026', '10,000+ companies', 'szr_1'),
   {'k': 'card', 'eye': 'Last 12 months', 'tiles': [('+2,318', 'new active companies in DIFC', 'sand'), ('+30%', 'growth, year on year', 'white')]},
   {'k': 'card', 'bg': 'mid', 'eye': 'Offices across Dubai', 'tiles': [('95%', 'occupied (CBRE, Q3 2026)', 'brick')]},
   H_('The question', 'Where do the next 2,000 go?', 'emptyoff_0'),
   H_('Next door', 'Business Bay.\nDowntown.\nSheikh Zayed Road.', 'bbay_0'),
   H_('Before you buy', 'Check what was paid, not what is asked.', 'laptop_0')]},
 'st10_n3': {'music': 'vaitsez-vlog-vlog-beat-620108.mp3',
  'src': 'Dubai Land Department fees; UAE VAT, 5% on commercial property. Agent fee: typical market rate',
  'scenes': [
   H_('Office in Dubai', 'Listed at AED 2,000,000', 'officein_0'),
   {'k': 'card', 'eye': 'On top of the price', 'title': 'What you pay on a AED 2M office', 'rows': [('DLD registration, 4%', 'AED 80,000')]},
   {'k': 'card', 'eye': 'On top of the price', 'title': 'What you pay on a AED 2M office', 'rows': [('DLD registration, 4%', 'AED 80,000'), ('VAT on commercial property, 5%', 'AED 100,000')]},
   {'k': 'card', 'eye': 'On top of the price', 'title': 'What you pay on a AED 2M office', 'rows': [('DLD registration, 4%', 'AED 80,000'), ('VAT on commercial property, 5%', 'AED 100,000'), ('Agent, 2% plus VAT', 'AED 42,000')]},
   {'k': 'card', 'bg': 'mid', 'eye': 'Total extra', 'tiles': [('+222,000', 'dirhams on top of the listing price. That is 11.1%', 'brick')]},
   H_('About the VAT', 'Reclaimable if you are VAT registered.', 'sign_1'),
   H_('The real number', 'Work out yield on AED 2,222,000.', 'money_1')]},
}

C1 = lambda eye, big, label, col='sand', bg=None: dict({'k': 'card', 'eye': eye, 'tiles': [(big, label, col)]}, **({'bg': bg} if bg else {}))
def quiz(q, opts, right, big, label, src, clip, music):
    rows = list(zip('ABC', opts))
    return {'silent': 1, 'music': music, 'src': src, 'scenes': [
        dict(H_('Quiz', q, clip), t=3.0),
        {'k': 'card', 'eye': 'Take a guess', 'title': q, 'rows': rows, 'hot': -1, 't': 3.6},
        {'k': 'card', 'eye': 'The answer', 'title': q, 'rows': rows, 'hot': right, 't': 2.2},
        dict(C1('The answer', big, label, 'sand', 'mid'), t=4.6)]}
def one(eye, hook, clip, eye2, big, label, col, eye3, close, clip3, src, music):
    return {'silent': 1, 'music': music, 'src': src, 'scenes': [
        dict(H_(eye, hook, clip), t=3.2), dict(C1(eye2, big, label, col), t=4.2), dict(H_(eye3, close, clip3), t=4.4)]}
M = ['leberch-dark-documentary-628700.mp3', 'nastelbom-cinematic-cinematic-music-623748.mp3', 'vaitsez-vlog-vlog-beat-620108.mp3', 'hot_dope-epic-4-625768.mp3', 'mixkit-driving-ambition-32.mp3']
CBRE3 = 'CBRE UAE Real Estate Market Review Q3 2026'
SPECS.update({
 'st10_n4': {'music': M[1], 'src': 'ADGM Q3 2026 results; ' + CBRE3, 'scenes': [
   H_('Abu Dhabi, one quarter', '959 new licences', 'glass_1'),
   {'k': 'card', 'eye': 'ADGM, Q3 2026', 'tiles': [('14,603', 'active licences', 'sand'), ('50,000+', 'people working in the centre', 'white')]},
   H_('The catch', 'Every licence needs an address.', 'window_1'),
   H_('Supply', 'Towers are not built in a quarter.', 'cranes_1'),
   C1('Abu Dhabi offices', '96%', 'occupied (CBRE, Q3 2026). New space is what the market is waiting for', 'brick', 'mid')]},
 'st10_n5': {'music': M[0], 'src': 'ADGM and company announcements, 9-10 Dec 2026; WAM', 'scenes': [
   H_('Abu Dhabi, December 2026', 'One week of arrivals', 'glass_2'),
   C1('Arrival 1', '3iQ', 'Canadian digital asset manager opens its first Middle East office in ADGM', 'sand'),
   C1('Arrival 2', 'Ethereum Institutional', 'registers its first office anywhere in the world, in ADGM', 'white', 'mid'),
   C1('Arrival 3', 'arbitrateAD', 'Abu Dhabi International Arbitration Centre opens its ADGM office', 'sand'),
   H_('What it adds up to', 'One more lease each, in a market that is almost full.', 'officein_2')]},
 'st10_n6': {'music': M[0], 'src': 'Bright Rich | CORFAC International, Dubai office market Q3 2026', 'scenes': [
   {'k': 'card', 'eye': 'Dubai prime offices, 2026', 'tiles': [('+13.7%', 'prime rents since January', 'sand'), ('3.9%', 'vacancy', 'white')]},
   H_('It sounds like', 'Rents can only go up.', 'szr_1'),
   H_('2027 to 2030', 'A lot of new towers are coming.', 'cranes_0'),
   H_('The risk', 'In some districts vacancy may rise and rents may soften.', 'emptyoff_0'),
   H_('So', 'Location and building quality matter more than the word "office".', 'window_0')]},
 'st10_n7': {'music': M[3], 'src': 'UAE Ministry of Economy, Sharjah Investment Forum, Oct 2026 (Khaleej Times)', 'scenes': [
   C1('Foreign direct investment into the UAE', '$48.3bn', 'in 2025', 'sand', 'mid'),
   H_('2025', 'A record year.', 'night_0'),
   H_('Money arrives with', 'Companies and people.', 'workers_0'),
   H_('They need', 'Offices. Warehouses. Shops.', 'port_1'),
   H_('That is', 'The demand behind commercial property here.', 'timelapse_1')]},
 'st10_n8': {'music': M[2], 'src': 'UAE Federal Competitiveness and Statistics Centre, GDP H1 2026', 'scenes': [
   H_('Take a guess', 'How much of the UAE economy is oil?', 'night_1'),
   {'k': 'card', 'eye': 'Take a guess', 'title': 'Oil as a share of UAE GDP', 'rows': [('A', 'Half'), ('B', 'A third'), ('C', 'A fifth')], 'hot': -1},
   C1('The answer', '20.8%', 'oil share of UAE GDP, first half of 2026', 'sand', 'mid'),
   {'k': 'card', 'eye': 'The other 79%', 'tiles': [('79.2%', 'non-oil economy', 'white'), ('+14.8%', 'finance and insurance, the fastest growing part', 'sand')]},
   H_('And', 'Finance works in offices.', 'officein_0')]},
 'st10_n9': {'music': M[4], 'src': 'CRC Property, Dubai commercial real estate Q3 2026 (Khaleej Times)', 'scenes': [
   H_('Dubai, Q3 2026', 'About 1,100 offices sold', 'downtown_1'),
   {'k': 'card', 'eye': 'Office sales, Q3 2026', 'tiles': [('AED 4.3bn', 'total value', 'sand'), ('+39.4%', 'against a year earlier', 'white')]},
   H_('What changed', 'Smaller investors came back.', 'handshake_1'),
   H_('Offices', 'No longer an asset only for funds.', 'window_2')]},
 'st10_n10': {'music': M[1], 'src': 'Khaleej Times, Dubai retail property sales H1 2026; CBRE UAE Market Review Q2 2026', 'scenes': [
   H_('Dubai retail property', 'Sales almost tripled in six months', 'downtown_0'),
   {'k': 'card', 'eye': 'H1 2026', 'tiles': [('+177%', 'retail property sales', 'sand'), ('AED 3.8bn', 'total value', 'white')]},
   C1('Retail space in Dubai', '98%', 'occupied (CBRE, Q2 2026)', 'brick', 'mid'),
   H_('Tenants', 'A shop tenant tends to stay for years.', 'night_0'),
   H_('For an investor', 'Steady income, if the entry price is checked against real sales.', 'laptop_0')]},
 'sq_oil': quiz('How much of the UAE economy is oil?', ['50%', '35%', '21%'], 2, '20.8%', 'oil share of UAE GDP, H1 2026. The other 79.2% is non-oil', 'UAE FCSC, GDP H1 2026', 'night_1', M[2]),
 'sq_occ': quiz('How full are Dubai offices?', ['75%', '85%', '95%'], 2, '95%', 'office occupancy in Dubai, Q3 2026. In Abu Dhabi: 96%', CBRE3, 'szr_1', M[4]),
 'sq_difc': quiz('How many companies are in DIFC?', ['4,000', '7,000', '10,000'], 2, '10,018', 'active companies in DIFC, mid 2026. Up 30% in a year', 'DIFC H1 2026 results', 'metro_1', M[3]),
 'sq_cost': quiz('Extra cost on top of a AED 2M office?', ['4%', '7%', '11%'], 2, '11%', 'DLD 4% + VAT 5% + agent 2% plus VAT = AED 222,000', 'Dubai Land Department fees; UAE VAT. Agent fee: typical market rate', 'officein_0', M[2]),
 'sq_fdi': quiz('Foreign investment into the UAE in 2025?', ['$18bn', '$33bn', '$48bn'], 2, '$48.3bn', 'foreign direct investment in 2025, a record', 'UAE Ministry of Economy, Oct 2026 (Khaleej Times)', 'timelapse_0', M[3]),
 'sn_lic': one('Abu Dhabi, one quarter', '959 new licences', 'glass_1', 'ADGM, Q3 2026', '14,603', 'active licences. Every one needs an office address', 'sand', 'Abu Dhabi offices', '96% full.', 'cranes_1', 'ADGM Q3 2026 results; ' + CBRE3, M[1]),
 'sn_sales': one('Dubai offices, Q3 2026', 'AED 4.3 billion in sales', 'downtown_2', 'Against a year earlier', '+39.4%', 'office sales value in Dubai, Q3 2026. About 1,100 deals', 'sand', 'Who is buying', 'Smaller investors are back.', 'handshake_1', 'CRC Property, Q3 2026 (Khaleej Times)', M[4]),
 'sn_retail': one('Dubai retail property', 'Sales almost tripled', 'downtown_3', 'H1 2026', '+177%', 'retail property sales, to AED 3.8bn', 'sand', 'Occupancy', '98% of retail space is let.', 'night_0', 'Khaleej Times, H1 2026; CBRE UAE Market Review Q2 2026', M[0]),
 'sn_vac': one('Dubai offices', 'Vacancy: 3.9%', 'szr_1', 'Prime rents since January', '+13.7%', 'Dubai prime office rents in 2026', 'sand', 'Watch', 'New towers arrive 2027 to 2030.', 'cranes_0', 'Bright Rich | CORFAC International, Q3 2026', M[1]),
 'sn_adgm': one('Abu Dhabi, 2026', '26 global firms moved in', 'glass_0', 'What they manage', '$6 trillion+', 'in global assets, firms that set up in ADGM since January', 'sand', 'Offices there', '96% full.', 'window_1', 'WAM / ADGM, Dec 2026; ' + CBRE3, M[0]),
})

# sv_*: district vs district, silent, 12.5 s (experiment from 22.12.2026). Data: osnova-dld-proxy, 2026 YTD to 19 Dec, medians, ready units
DLDSRC = 'DLD registered sales and Ejari leases, 2026 to 19 Dec. Medians, ready units'
def versus(q, clip, eye2, a, b, eye3, c, e, music):
    return {'silent': 1, 'music': music, 'src': DLDSRC, 'scenes': [
        dict(H_('Paid, not asked', q, clip), t=3.2),
        {'k': 'card', 'eye': eye2, 'tiles': [a, b], 't': 4.4},
        {'k': 'card', 'bg': 'mid', 'eye': eye3, 'tiles': [c, e], 't': 4.9}]}
SPECS.update({
 'sv_bb_jlt': versus('Business Bay or JLT: where do offices cost more?', 'bbay_0', 'Price paid per sq ft, 2026',
   ('AED 1,953', 'Business Bay. 690 office sales', 'sand'), ('AED 1,748', 'JLT. 652 office sales', 'white'), 'Against 2025',
   ('+7%', 'Business Bay', 'white'), ('+23%', 'JLT. The cheaper district is catching up', 'sand'), M[4]),
 'sv_bh_dso': versus('How much office does AED 1 million buy?', 'jlt_2', 'At the median price paid, 2026',
   ('500 sq ft', 'Barsha Heights, at AED 2,000 per sq ft', 'white'), ('953 sq ft', 'Silicon Oasis, at AED 1,049 per sq ft', 'sand'), 'Rent paid per sq ft a year',
   ('AED 134', 'Barsha Heights. 560 new leases', 'white'), ('AED 95', 'Silicon Oasis. 439 new leases', 'sand'), M[2]),
 'sv_bb_shop': versus('Office or shop in Business Bay: which sells for more?', 'jlt_1', 'Price paid per sq ft, 2026',
   ('AED 2,944', 'Shops. 70 sales', 'sand'), ('AED 1,953', 'Offices. 690 sales', 'white'), 'Rent paid per sq ft a year',
   ('AED 212', 'Shops. 363 new leases', 'sand'), ('AED 155', 'Offices. 3,582 new leases', 'white'), M[0]),
})

# цикл 25.12.2026: 6 квизов sq_* (лучший формат по медиане; sq_shops и sq_adrent продолжают тему sq_occ) и эксперимент sm_*: вопрос-миф и факт, без голоса, 12.4 с
ASKSRC = 'Portal listings, Dec 2026; DLD registered sales, 2026 to 19 Dec. Medians'
def myth(q, clip, eye2, a, b, close, clip3, src, music):
    return {'silent': 1, 'music': music, 'src': src, 'scenes': [
        dict(H_('Myth or fact?', q, clip), t=3.2),
        {'k': 'card', 'eye': eye2, 'tiles': [a, b], 't': 4.8},
        dict(H_('Fact', close, clip3), t=4.4)]}
SPECS.update({
 'sq_shops': quiz('How full are the shops in Dubai?', ['97%', '87%', '77%'], 0, '97%', 'retail occupancy in Dubai, Q3 2026. Retail rents: +5% in a year', CBRE3, 'downtown_0', M[1]),
 'sq_adrent': quiz('Abu Dhabi office rents: up how much in a year?', ['+5%', '+20%', '+10%'], 1, '+20%', 'average office rent in Abu Dhabi, year on year. Occupancy: 96%', CBRE3, 'glass_2', M[0]),
 'sq_whrent': quiz('Dubai warehouse rents: up how much in a year?', ['+12%', '+6%', '+2%'], 0, '+12%', 'average industrial rent in Dubai, year on year. Abu Dhabi: +6%', CBRE3, 'port_1', M[3]),
 'sq_jlt': quiz('JLT office prices: up how much in 2026?', ['+3%', '+13%', '+23%'], 2, '+23%', 'median price paid: AED 1,748 per sq ft in 2026, AED 1,425 in 2025', DLDSRC, 'jlt_2', M[4]),
 'sq_most': quiz('Which Dubai district sold the most offices in 2026?', ['Downtown', 'Business Bay', 'JLT'], 1, '1,430', 'office sales in Business Bay in 2026, AED 12.1bn. JLT: 671', DLDSRC, 'timelapse_1', M[2]),
 'sq_ticket': quiz('What does the median Dubai office sell for?', ['AED 0.9M', 'AED 2.4M', 'AED 5.1M'], 1, 'AED 2.4M', 'median office deal in Dubai, 2026. 4,999 registered sales', DLDSRC, 'metro_0', M[1]),
 'sm_asked': myth('Is the asking price what buyers pay?', 'laptop_0', 'JLT offices, per sq ft',
   ('AED 2,250', 'Asked. Median of 331 listings', 'white'), ('AED 1,748', 'Paid. Median of 652 registered sales', 'sand'),
   'Asked is an opinion. Paid is a fact.', 'night_0', ASKSRC, M[0]),
 'sm_tax': myth('Is buying an office in Dubai tax free?', 'money_1', 'On a commercial purchase',
   ('5%', 'VAT on commercial property', 'brick'), ('4%', 'Dubai Land Department registration fee', 'white'),
   'Add 9% before you work out the yield.', 'sign_1', 'Dubai Land Department fees; UAE VAT, 5% on commercial property', M[2]),
 'sm_apart': myth('Is Dubai property only about apartments?', 'downtown_1', 'Registered sales, 2026',
   ('4,999', 'offices sold in Dubai. AED 25bn', 'sand'), ('1,502', 'shops sold in Dubai. AED 6bn', 'white'),
   'Commercial is a market of its own.', 'szr_1', DLDSRC, M[4]),
})

if __name__ == '__main__':
    for r in sys.argv[1:]: build(r)
