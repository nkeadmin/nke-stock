"""Bonfiglioli motors. Reads NKE's own list (sheet titled BONFIGLIOLI MOTOR PRICE LIST: all rows, standard and brake),
or the older BVN motors list price, sheet 'Tab.2_BN_BE_BX' (4 pole, 1500 rpm).
Only IE2 (BE) and IE3 (BX). Without brake: B3 and B5/B14 prices (columns I and K).
With brake: B3 and B5/B14 prices (columns M and O). The columns are found by their headings.
HP is the standard rating for the kW (the sheet's own hidden HP column is not used).
Usage: python3 bonfiglioli.py LIST.xlsx OUT.json"""
import sys, re, os, warnings
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import openpyxl
warnings.simplefilter('ignore')

SRC, OUT = sys.argv[1], sys.argv[2]
wb = openpyxl.load_workbook(SRC, data_only=True)

def nice(v): return ' '.join(str(v or '').split()).upper()
def number(v):
    if isinstance(v, (int, float)): return float(v)
    try: return float(str(v or '').strip().replace(',', ''))
    except ValueError: return None

# ---- NKE's own Bonfiglioli list (one sheet, blocks for 3000 / 1500 / 1000 rpm; Standard and Brake price columns)
first = wb.worksheets[0]
top = ' '.join(nice(c) for r in first.iter_rows(max_row=10, values_only=True) for c in r if c is not None)
if 'BONFIGLIOLI MOTOR PRICE LIST' in top:
    grid = [list(r) for r in first.iter_rows(values_only=True)]
    secs = Sections(); n = 0
    hdr = None
    for i, r in enumerate(grid):
        t = [nice(c) for c in r]
        if 'EFFICIENCY' in t and 'KW' in t:
            hdr = {h: t.index(h) for h in ('EFFICIENCY', 'FRAME SIZE', 'POLE', 'KW', 'HP') if h in t}
            price_cols = {}
            for j, h in enumerate(t):
                if h != 'INR': continue
                for k in range(i - 1, max(-1, i - 10), -1):            # STANDARD MOTOR / BRAKE MOTOR heading above the column
                    above = nice(grid[k][j]) if j < len(grid[k]) else ''
                    if 'BRAKE' in above: price_cols['BRAKE'] = j; break
                    if 'STANDARD' in above: price_cols['STD'] = j; break
            if set(price_cols) != {'STD', 'BRAKE'}: raise SystemExit(f'row {i + 1}: STANDARD MOTOR / BRAKE MOTOR columns not found')
            continue
        if not hdr: continue
        eff = nice(r[hdr['EFFICIENCY']])
        if not re.fullmatch(r'IE\d', eff): continue
        frame = nice(r[hdr['FRAME SIZE']]).replace(' ', '')
        pole, kw = number(r[hdr['POLE']]), number(r[hdr['KW']])
        hp = number(r[hdr['HP']]) if 'HP' in hdr else None
        if not (frame and pole and kw): raise SystemExit(f'row {i + 1}: frame, pole or kW missing')
        for kind, j in price_cols.items():
            price = number(r[j])
            if not price: continue                                       # NA = not made with brake
            row = {'kw': kw, 'hp': hp or hp_of_kw(kw), 'pole': int(pole), 'frame': frame, 'cat': f'{frame} {int(pole)}P',
                   'price': round(price), 'price_b5': round(price), 'price_b14': round(price), 'page': 1}
            secs.add(f'{eff}' + (' with brake' if kind == 'BRAKE' else ''), eff, kind, 'B3', row); n += 1
    if not n: raise SystemExit('no prices found')
    date = date_from_name(SRC)
    if not date:
        m = openpyxl.load_workbook(SRC).properties.modified
        date = m.strftime('%Y-%m-%d') if m else None
    save(OUT, 'Bonfiglioli', 'Motor price list', date, 'GST extra', os.path.basename(SRC),
         'Same price for B3, B5 and B14', None, None, secs.list())
    raise SystemExit(0)

# ---- Bonfiglioli BVN list (older format)
name = next((n for n in wb.sheetnames if n.replace(' ', '').upper().startswith('TAB.2_BN_BE_BX')), None)
if not name: raise SystemExit("sheet Tab.2_BN_BE_BX not found")
ws = wb[name]
rows = list(ws.iter_rows(values_only=True))

def txt(v): return ' '.join(str(v or '').split()).upper()
# header rows: one row has W/o brake / With brake groups, one has B3 / B5 B14, one has KW / Hp
r_grp = next(i for i, r in enumerate(rows[:15]) if any('W/O BRAKE' in txt(c) for c in r))
r_mnt = next(i for i, r in enumerate(rows[:15]) if sum(txt(c) == 'B3' for c in r) >= 2)
r_kw = next(i for i, r in enumerate(rows[:15]) if any(txt(c) == 'KW' for c in r))
kwc = [j for j, c in enumerate(rows[r_kw]) if txt(c) == 'KW'][0]
# group starts (merged cells keep their text in the first column)
groups = sorted((j, 'brake' if 'WITH BRAKE' in txt(c) else 'plain') for j, c in enumerate(rows[r_grp]) if 'BRAKE' in txt(c))
def group_of(j): return [g for s, g in groups if s <= j][-1] if any(s <= j for s, g in groups) else None
cols = {}
for j, c in enumerate(rows[r_mnt]):
    t = txt(c); g = group_of(j)
    if g and t in ('B3', 'B5 B14') and (g, t) not in cols: cols[(g, t)] = j
need = [('plain', 'B3'), ('plain', 'B5 B14'), ('brake', 'B3'), ('brake', 'B5 B14')]
missing = [k for k in need if k not in cols]
if missing: raise SystemExit(f'price columns not found: {missing}')

def num(v):
    if isinstance(v, (int, float)): return float(v)
    s = str(v or '').strip().replace(',', '.')
    try: return float(s)
    except ValueError: return None

secs = Sections()
for r in rows[r_kw + 1:]:
    if not r or len(r) <= kwc: continue
    eff = next((str(c).strip() for c in r[:kwc] if isinstance(c, str) and re.fullmatch(r'IE\d', str(c).strip())), None)
    if eff not in ('IE2', 'IE3'): continue                      # IE1 is not used
    texts = [c for c in r[:kwc] if c is not None]
    series = next((str(c) for c in texts if str(c) in ('BN', 'BE', 'BX')), '')
    size = ''.join(str(c) for c in texts if c not in (eff, series))   # 100, 'LB', 4 -> '100LB4'
    m = re.match(r'(\d{2,3})([A-Z]*)(\d{1,2})$', size)
    if not m: raise SystemExit(f'size not understood: {texts}')
    frame, pole = m.group(1) + m.group(2), int(m.group(3))
    kw = num(r[kwc])
    if not kw: continue
    for g, label in (('plain', ''), ('brake', ' with brake')):
        b3, b5 = num(r[cols[(g, 'B3')]]), num(r[cols[(g, 'B5 B14')]])
        if not b3: continue
        row = {'kw': kw, 'hp': hp_of_kw(kw), 'pole': pole, 'frame': frame, 'cat': f'{series} {frame} {pole}', 'price': round(b3, 2), 'page': 1}
        if b5: row['price_b5'] = row['price_b14'] = round(b5, 2)
        secs.add(f'{eff} {series}{label}', eff, 'BRAKE' if g == 'brake' else 'STD', 'B3', row)

save(OUT, 'Bonfiglioli', 'BVN motors', date_from_name(SRC), 'GST extra', os.path.basename(SRC),
     'B5 and B14 prices are taken from the list; B35 is not in this list', None, None, secs.list())
