#!/usr/bin/env python3
"""OSNOVA story Reels renderer (design system B): b-roll scenes + data cards + ElevenLabs voice + music.
usage: python3 render.py <id> [<id> ...]   (specs in SPECS below)"""
import json, os, subprocess, sys
from PIL import Image, ImageDraw, ImageFont

REPO = '/home/claude/osnova-finance-data'
BROLL = '/home/claude/work/broll'
OUT = '/home/claude/work/out'
TMP = '/home/claude/work/tmp'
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
            f, ls = fit(d, big, 6, 230 if n == 1 else 180, X1 - X0 - 96, 1, 90)
            d.text((X0 + 48, y + 56), ls[0], font=f, fill={'sand': SAND, 'brick': BRICK, 'white': WHITE}[col])
            fl = F(4, 44); yy = y + 56 + int(f.size * 1.12) + 24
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
            hot = i == len(sc['rows']) - 1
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
        t = dur(mp3) + (0.35 if not last else 1.6); total += t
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
        cmd += ['-i', mp3, '-filter_complex', vf + ';[2:a]aresample=44100,apad=whole_dur=%.3f[a]' % t, '-map', '[v]', '-map', '[a]', '-t', '%.3f' % t,
                '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-r', '30', '-c:a', 'aac', '-b:a', '160k', '-ac', '2', seg]
        run(cmd); segs.append(seg)
    lst = '%s/%s.txt' % (TMP, rid); open(lst, 'w').write(''.join("file '%s'\n" % s for s in segs))
    raw = '%s/%s_raw.mp4' % (TMP, rid)
    run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', raw])
    out = '%s/%s.mp4' % (OUT, rid)
    run(['ffmpeg', '-v', 'error', '-y', '-i', raw, '-stream_loop', '-1', '-i', '%s/assets/music/%s' % (REPO, sp['music']), '-filter_complex',
         '[1:a]volume=0.16,afade=t=in:d=1,afade=t=out:st=%.2f:d=1.5[m];[0:a]volume=1.0[v];[v][m]amix=inputs=2:duration=first:normalize=0[a]' % (total - 1.6),
         '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-t', '%.3f' % total, '-movflags', '+faststart', out])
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

if __name__ == '__main__':
    for r in sys.argv[1:]: build(r)
