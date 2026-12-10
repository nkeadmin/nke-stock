"""Bonfiglioli AS series gearbox list price (Excel, sheet 'AS').
For each gearbox size there is a 2-stage column (models P, F, R, PR, U) and a 3-stage 'D' column (DP, DF, ...).
Rows give the price by input: HS (solid input shaft) and motor frame 63 ... 250 (motor adapter).
A '-' means that size cannot take that frame. Option rows (PV, LO, CC, AC) are not read.
Usage: python3 bonfiglioli_as.py LIST.xlsx OUT.json"""
import sys, re, os, json, warnings
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import date_from_name
import openpyxl
warnings.simplefilter('ignore')

SRC, OUT = sys.argv[1], sys.argv[2]
wb = openpyxl.load_workbook(SRC, data_only=True)
ws = next((wb[n] for n in wb.sheetnames if n.strip().upper() == 'AS'), wb.worksheets[0])
R = list(ws.iter_rows(values_only=True))
def t(v): return ' '.join(str(v if v is not None else '').split()).upper()

base_row = next(i for i, r in enumerate(R[:20]) if sum(bool(re.fullmatch(r'AS_\d+_BASE', t(c))) for c in r) >= 3)
stage_row = next(i for i, r in enumerate(R[:20]) if sum(t(c) in ('2X',) or t(c).startswith('3X') for c in r) >= 3)
var_row = next(i for i in range(stage_row + 1, min(stage_row + 5, len(R))) if sum(bool(re.fullmatch(r'[PFRU ]+', t(c))) for c in R[i] if t(c)) >= 3)
label_col = next(j for j, c in enumerate(R[base_row + 7] if len(R) > base_row + 7 else []) if t(c) in ('HS',)) if False else None
# column C (or whichever column holds HS / frame numbers)
for i in range(var_row + 1, len(R)):
    js = [j for j, c in enumerate(R[i]) if t(c) == 'HS']
    if js: label_col = js[0]; first = i; break
if label_col is None: raise SystemExit('HS row not found')

cols = []
for j, c in enumerate(R[base_row]):
    m = re.fullmatch(r'AS_(\d+)_BASE', t(c))
    if not m: continue
    st = t(R[stage_row][j])
    stages = 3 if st.startswith('3X') else 2
    variants = t(R[var_row][j]).split() or ['P']
    if variants == ['U']: variants = ['P', 'F']          # the AS 55 columns print 'U' by mistake; they are P and F like the other sizes
    cols.append((j, int(m.group(1)), stages, variants))

rows = []
for i in range(first, len(R)):
    lab = R[i][label_col] if len(R[i]) > label_col else None
    if lab is None: continue
    if t(lab) == 'HS': inp = 'HS'
    elif isinstance(lab, (int, float)): inp = str(int(lab))
    else: break                                        # PV, LO, CC, AC: options, not read
    for j, size, stages, variants in cols:
        v = R[i][j] if len(R[i]) > j else None
        if not isinstance(v, (int, float)) or v <= 0: continue
        for var in variants:
            model = f'AS {size} {"D" if stages == 3 else ""}{var}'
            rows.append({'series': 'AS', 'size': size, 'stages': stages, 'variant': var, 'model': model,
                         'frame': inp, 'price': round(v, 2)})

data = {'make': 'Bonfiglioli', 'series': 'AS', 'list': 'AS series', 'date': date_from_name(SRC), 'tax': 'GST extra',
        'source': os.path.basename(SRC), 'kind': 'gearbox', 'rows': rows}
json.dump(data, open(OUT, 'w'), indent=1)
print('Bonfiglioli AS gearboxes', data['date'], 'prices', len(rows), 'models', len({r['model'] for r in rows}),
      'frames', sorted({r['frame'] for r in rows}, key=lambda x: (x != 'HS', int(x) if x.isdigit() else 0)))
