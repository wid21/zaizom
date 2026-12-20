"""
البعد الرابع لمراكز البيانات — منصة تحسين السعة الكهربائية
التشغيل:  streamlit run app.py
"""
import tempfile, hashlib, os
import numpy as np, pandas as pd, streamlit as st
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import model

st.set_page_config(page_title='البعد الرابع | منصة سعة مراكز البيانات', page_icon='▣', layout='wide')

# ================================================================== الهوية البصرية
NAVY, TEAL, INK, MUTED, LINE, BG = '#0B2545', '#0E7C7B', '#1B2B3A', '#6B7A8C', '#E3E8EF', '#F6F8FB'
DEC = {'خفض مباشر': '#1F9D74', 'خفض مع المراقبة': '#E0A030', 'إبقاء السعة': '#8A94A6', 'تتطلب فحصًا': '#D64545'}
ORDER = list(DEC)
LOAD_CS = [[0, '#E6F2F2'], [.45, '#5FB3B0'], [.7, '#E0A030'], [.88, '#D64545'], [1, '#8E1B1B']]
FONT = 'IBM Plex Sans Arabic, Segoe UI, Tahoma, sans-serif'
TYPE_AR = {'Enterprise': 'الأنظمة المؤسسية', 'Private Cloud': 'السحابة الخاصة',
           'AI / GPU': 'الذكاء الاصطناعي (GPU)', 'Active-Active': 'التشغيل النشط-النشط'}
FEAT_AR = {'peak_util': 'الذروة إلى السعة المحجوزة', 'util_vs_ref': 'الاستغلال مقارنة بالمرجع',
           'spike_factor': 'معامل الذروة اللحظية', 'util': 'نسبة الاستغلال', 'inst_peak_util': 'الذروة اللحظية إلى المحجوز',
           'peak_ratio': 'الذروة إلى المتوسط', 'min_cv': 'التذبذب اللحظي', 'cv': 'معامل التذبذب',
           'type_code': 'فئة النظام', 'spike_count': 'عدد القفزات اللحظية'}

st.markdown(f"""<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+Arabic:wght@400;500;600;700&display=swap');
html, body, .stApp, [class*="css"], button, input, textarea, select {{font-family: {FONT} !important;}}
.block-container, [data-testid="stSidebar"] {{direction: rtl; text-align: right;}}
.block-container {{padding-top: 1.2rem; max-width: 1400px;}}
[data-testid="stSidebar"] {{border-left: 1px solid {LINE};}}
.hero {{background: {NAVY}; color: #fff; border-radius: 16px; padding: 22px 28px; margin-bottom: 18px;}}
.hero-t {{font-size: 28px; font-weight: 700; letter-spacing: .2px;}}
.hero-s {{font-size: 15px; color: #C9D6E8; margin-top: 4px;}}
.chips {{margin-top: 14px; display: flex; gap: 8px; flex-wrap: wrap;}}
.chips span {{background: rgba(255,255,255,.08); border: 1px solid rgba(255,255,255,.18); border-radius: 999px;
              padding: 4px 12px; font-size: 12.5px; color: #E6EEF8;}}
.kpis {{display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 12px; margin: 6px 0 14px;}}
.kpi {{background: #fff; border: 1px solid {LINE}; border-radius: 12px; padding: 14px 16px;}}
.kpi-l {{font-size: 13px; color: {MUTED};}}
.kpi-v {{font-size: 26px; font-weight: 700; color: {NAVY}; unicode-bidi: plaintext; text-align: right; margin-top: 2px;}}
.kpi-s {{font-size: 12.5px; color: {MUTED}; unicode-bidi: plaintext; text-align: right;}}
.kpi-s.good {{color: #1F9D74;}} .kpi-s.bad {{color: #D64545;}}
.sec {{font-size: 18px; font-weight: 700; color: {NAVY}; margin: 18px 0 2px; padding-right: 10px; border-right: 4px solid {TEAL};}}
.sec-d {{font-size: 13.5px; color: {MUTED}; margin: 2px 0 10px;}}
.card {{background: #fff; border: 1px solid {LINE}; border-radius: 12px; padding: 16px 18px;}}
.chip {{display: inline-block; border-radius: 999px; padding: 3px 12px; font-size: 13px; font-weight: 600;}}
.legend-row {{display: flex; align-items: center; gap: 8px; font-size: 13px; margin: 4px 0; color: {INK};}}
.legend-sw {{width: 14px; height: 14px; border-radius: 3px; display: inline-block;}}
.verdict {{border-radius: 12px; padding: 16px 20px; margin: 8px 0 12px; background: #fff;}}
.stTabs [data-baseweb="tab-list"] {{gap: 4px; border-bottom: 1px solid {LINE};}}
.stTabs [data-baseweb="tab"] {{padding: 10px 14px; font-weight: 500;}}
.stTabs [aria-selected="true"] {{color: {TEAL} !important;}}
</style>""", unsafe_allow_html=True)


def kpis(items):
    """items: (العنوان، القيمة، سطر توضيحي، النبرة)"""
    html = ''.join(f'<div class="kpi"><div class="kpi-l">{l}</div><div class="kpi-v">{v}</div>'
                   f'<div class="kpi-s {t or ""}">{s or "&nbsp;"}</div></div>' for l, v, s, t in items)
    st.markdown(f'<div class="kpis">{html}</div>', unsafe_allow_html=True)

def section(title, desc=None):
    st.markdown(f'<div class="sec">{title}</div>' + (f'<div class="sec-d">{desc}</div>' if desc else ''),
                unsafe_allow_html=True)

def chip(dec):
    c = DEC[dec]
    return f'<span class="chip" style="background:{c}1F;color:{c};border:1px solid {c}66">{dec}</span>'

def style(fig, h=380, **kw):
    base = dict(height=h, font=dict(family=FONT, color=INK, size=13), paper_bgcolor='rgba(0,0,0,0)',
                plot_bgcolor='rgba(0,0,0,0)', margin=dict(l=70, r=20, t=50, b=40),
                title_font=dict(size=15, color=NAVY), legend=dict(orientation='h', y=-0.18),
                hoverlabel=dict(font_family=FONT))
    base.update(kw); fig.update_layout(**base)
    fig.update_xaxes(gridcolor=LINE, zerolinecolor=LINE); fig.update_yaxes(gridcolor=LINE, zerolinecolor=LINE)
    return fig

def kw(v, d=1):
    return f'{v:,.{d}f} kW'

# ================================================================== الإعدادات
with st.sidebar:
    st.markdown(f'<div style="font-size:20px;font-weight:700;color:{NAVY};margin-bottom:4px">إعدادات التحليل</div>'
                f'<div style="font-size:13px;color:{MUTED};margin-bottom:14px">حمّل بيانات الكبائن ثم شغّل النموذج</div>',
                unsafe_allow_html=True)
    files = st.file_uploader('ملفات بيانات الكبائن (Excel)', type='xlsx', accept_multiple_files=True)
    folder = st.text_input('أو مسار مجلد البيانات', value='data')
    st.divider()
    safety = st.slider('معامل الأمان', 1.10, 1.50, model.SAFETY, 0.05, help='هامش إضافي فوق الذروة المتوقعة')
    horizon = st.slider('أفق التنبؤ (بالأشهر)', 3, 12, model.HORIZON, help='يُعاد تقييم الكبائن شهريًا')
    cost_mw = st.number_input('تكلفة إنشاء الميجاواط (ريال)', min_value=0, value=0, step=1_000_000,
                              help='تُستخدم لتقدير القيمة المالية للسعة المحررة')
    run = st.button('تشغيل التحليل', type='primary', width='stretch')

def data_dir():
    if files:
        h = hashlib.md5(b''.join(sorted(f.name.encode() for f in files))).hexdigest()[:8]
        d = os.path.join(tempfile.gettempdir(), f'dc4d_{h}')
        os.makedirs(d, exist_ok=True)
        for f in files:
            open(os.path.join(d, f.name), 'wb').write(f.getbuffer())
        return d
    return folder

@st.cache_data(show_spinner=False)
def run_model(d, safety, horizon):
    r = model.main(d, safety=safety, horizon=horizon, save=False)
    H = r.pop('H')
    r['daily'] = H.pivot_table(index=H.ts.dt.normalize(), columns='cab', values='kw', aggfunc='max')
    r['minute'] = r.pop('M').pivot(index='minute', columns='cab', values='kw')
    return r

st.markdown("""<div class="hero"><div class="hero-t">البعد الرابع لمراكز البيانات</div>
<div class="hero-s">منصة ذكية لتحديد السعة الكهربائية الفعلية لكل كبينة، وتحرير السعة المحجوزة غير المستغلة دون المساس بموثوقية التشغيل</div>
<div class="chips"><span>متنبئ الذروة · LightGBM Quantile</span><span>كاشف السلوك الشاذ · Isolation Forest</span>
<span>مصنّف القرار · LightGBM</span><span>توأم رقمي لمركز البيانات</span></div></div>""", unsafe_allow_html=True)

if run:
    st.session_state.params = (data_dir(), safety, horizon)
if 'params' not in st.session_state:
    st.info('لبدء التحليل، حمّل ملفات بيانات الكبائن أو حدّد مسار المجلد، ثم اضغط «تشغيل التحليل».')
    st.stop()
try:
    with st.spinner('جارٍ تدريب النموذج وتحليل الكبائن...'):
        R = run_model(*st.session_state.params)
except Exception as e:
    st.error(f'تعذّرت قراءة الملفات: {e}')
    st.stop()

C, m, daily = R['cabs'].copy(), R['metrics'], R['daily']
meta = C.set_index('cab')
types = list(dict.fromkeys(C.type))
RES_TOT, REC_TOT = C.reserved_kw.sum(), C.recommended_kw.sum()
FREED = RES_TOT - REC_TOT
with st.sidebar:
    CAP = st.number_input('السعة الكلية لمركز البيانات (kW)', min_value=0.0, value=float(RES_TOT), step=10.0, key='cap',
                          help='سعة أنظمة UPS المخصصة للأحمال التقنية لكل مسار تغذية (N). القيمة الافتراضية = إجمالي المحجوز، أي أن مركز البيانات ممتلئ.')

def reason(r):
    if r.decision == 'تتطلب فحصًا':
        return (f'سُجّلت قراءة لحظية بلغت {r.min_max:.2f} kW ({r.min_max / r.reserved_kw:.0%} من السعة المحجوزة)، '
                f'وتتجاوز ذروتها اللحظية نظيراتها بمعامل {r.spike_factor:.2f}. رصدها كاشف السلوك الشاذ '
                f'(درجة {r.anomaly_score:.2f})، ويُوصى بفحصها قبل اتخاذ أي إجراء.')
    if r.decision == 'إبقاء السعة':
        return (f'الذروة المتوقعة ({r.pred_peak_next:.2f} kW) بعد احتساب التذبذب اللحظي ومعامل الأمان تقارب السعة '
                f'المحجوزة، والوفر المتاح أقل من {model.MIN_SAVING:.0%}؛ لذا يُوصى بالإبقاء على السعة الحالية.')
    if r.decision == 'خفض مع المراقبة':
        return (f'يمكن تحرير {r.freed_kw:.2f} kW، إلا أن نسبة الاستغلال ({r.util:.0%}) أعلى من المرجع المعتاد لفئتها '
                f'أو أن الذروة مرتفعة نسبيًا؛ لذا يُوصى بالخفض مع مراقبة الأداء.')
    return f'الاستهلاك مستقر (معامل تذبذب {r.cv:.0%})، ويمكن تحرير {r.freed_kw:.2f} kW بأمان دون التأثير على التشغيل.'

def cab_card(cab):
    r = meta.loc[cab]
    st.markdown(f"""<div class="card"><div style="display:flex;justify-content:space-between;align-items:center">
<div style="font-size:18px;font-weight:700;color:{NAVY}">{cab}
<span style="font-size:13px;color:{MUTED};font-weight:400"> · {TYPE_AR[r.type]}</span></div>{chip(r.decision)}</div>
<div style="font-size:14px;color:{INK};margin-top:10px;line-height:1.8">{reason(r)}</div></div>""", unsafe_allow_html=True)
    kpis([('السعة المحجوزة', kw(r.reserved_kw, 2), None, None),
          ('متوسط الاستهلاك', kw(r['mean'], 2), f'{r.util:.0%} من المحجوز', None),
          ('أعلى قراءة لحظية', kw(r.min_max, 2), f'{r.min_max / r.reserved_kw:.0%} من المحجوز', None),
          ('السعة المقترحة', kw(r.recommended_kw, 2), f'ثقة النموذج {r.confidence:.0%}', None),
          ('السعة المحررة', kw(r.freed_kw, 2), None, 'good' if r.freed_kw > 0 else None)])

tabs = st.tabs(['التوأم الرقمي', 'المحاكاة الزمنية', 'ملخص النتائج', 'الأثر قبل وبعد', 'اختبار الإجهاد',
                'أفق السعة', 'طلب استضافة جديد', 'تحليل الكبائن', 'موثوقية النموذج'])

# ================================================================== التوأم الرقمي
W, D, HGT, GAP = 0.6, 1.1, 2.2, 0.05
ROW_SLOTS, USED_SLOTS = 24, 20        # كل صف يتسع لـ 24 كبينة، المشغول منها 20
FREE_SLOTS = list(range(USED_SLOTS, ROW_SLOTS))
ROW_Y = [0.0, 2.5, 4.9, 7.4]          # صفّان يتقابلان على ممر بارد، وبين الزوجين ممر ساخن
FACES = [(0, 1, 2), (0, 2, 3), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
         (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)]
CORNERS = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]
EDGES = [(0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7), (7, 4), (0, 4), (1, 5), (2, 6), (3, 7)]

def layout_positions():
    pos = {}
    for r, t in enumerate(types):
        for i, c in enumerate([c for c in C.cab if meta.type[c] == t]):
            pos[c] = (i * (W + GAP), ROW_Y[r])
    return pos

def mesh_boxes(specs, **kw_):
    xs, ys, zs, I, J, K = [], [], [], [], [], []
    for n, (x, y, z, dx, dy, dz) in enumerate(specs):
        for a, b, c in CORNERS:
            xs.append(x + a * dx); ys.append(y + b * dy); zs.append(z + c * dz)
        I += [8 * n + f[0] for f in FACES]; J += [8 * n + f[1] for f in FACES]; K += [8 * n + f[2] for f in FACES]
    return go.Mesh3d(x=xs, y=ys, z=zs, i=I, j=J, k=K, flatshading=True,
                     lighting=dict(ambient=.65, diffuse=.6, specular=.15), **kw_)

def wire(specs, color, width=2):
    xs, ys, zs = [], [], []
    for x, y, z, dx, dy, dz in specs:
        P = [(x + a * dx, y + b * dy, z + c * dz) for a, b, c in CORNERS]
        for e0, e1 in EDGES:
            for p in (P[e0], P[e1], (None, None, None)):
                xs.append(p[0]); ys.append(p[1]); zs.append(p[2])
    return go.Scatter3d(x=xs, y=ys, z=zs, mode='lines', line=dict(color=color, width=width), hoverinfo='skip')

def twin_fig(mode, day, show_rec, placements=None, height=640):
    pos = layout_positions(); cabs = list(pos)
    L = (W + GAP) * ROW_SLOTS
    tr = []
    # الأرضية والممرات
    floor = [(-2.2, -1.0, -0.02, L + 3.0, 10.6, 0.02)]
    tr.append(mesh_boxes(floor, color='#E9EEF4', hoverinfo='skip', opacity=1))
    cold = [(0, D, 0, L - GAP, ROW_Y[1] - D, 0.004), (0, ROW_Y[3] - (ROW_Y[3] - ROW_Y[2] - D), 0, L - GAP,
                                                      ROW_Y[3] - ROW_Y[2] - D, 0.004)]
    hot = [(0, ROW_Y[1] + D, 0, L - GAP, ROW_Y[2] - ROW_Y[1] - D, 0.004)]
    tr.append(mesh_boxes(cold, color='#CFE6F5', hoverinfo='skip'))
    tr.append(mesh_boxes(hot, color='#F6DFD2', hoverinfo='skip'))
    # وحدات التبريد عند طرفي الممرات الباردة
    crac = [(-1.9, -0.1, 0, 1.0, ROW_Y[1] + D + 0.2, 1.9), (-1.9, ROW_Y[2] - 0.1, 0, 1.0, ROW_Y[3] - ROW_Y[2] + D + 0.2, 1.9)]
    tr.append(mesh_boxes(crac, color='#9CC9E6', opacity=1, hovertext=['وحدة تبريد (CRAC)'] * 16, hoverinfo='text'))
    tr.append(wire(crac, '#5E8FB3', 2))

    # بيانات الكبائن
    util = (daily.loc[day] / meta.reserved_kw) if day is not None else meta['mean'] / meta.reserved_kw
    info = {c: (f'<b>{c}</b> · {TYPE_AR[meta.type[c]]}<br>المحجوز: {meta.reserved_kw[c]:.1f} kW'
                f'<br>الحمل: {util[c] * meta.reserved_kw[c]:.2f} kW ({util[c]:.0%})'
                f'<br>المقترح: {meta.recommended_kw[c]:.2f} kW<br>القرار: {meta.decision[c]}') for c in cabs}
    shells = [(pos[c][0], pos[c][1], 0, W, D, HGT) for c in cabs]
    tr.append(mesh_boxes(shells, color='#C5D0DC', opacity=.10, hovertext=sum([[info[c]] * 8 for c in cabs], []),
                         hoverinfo='text'))
    tr.append(wire(shells, '#6E7F93', 1.6))
    inset = 0.06
    fills = [(pos[c][0] + inset, pos[c][1] + inset, 0, W - 2 * inset, D - 2 * inset,
              max(0.02, HGT * min(util[c], 1.0))) for c in cabs]
    hov = sum([[info[c]] * 8 for c in cabs], [])
    if mode == 'load':
        tr.append(mesh_boxes(fills, intensity=sum([[float(util[c])] * 8 for c in cabs], []), colorscale=LOAD_CS,
                             cmin=0, cmax=1, hovertext=hov, hoverinfo='text', opacity=1,
                             colorbar=dict(title=dict(text='الحمل من<br>المحجوز'), tickformat='.0%', len=.55, thickness=14, x=1.0)))
    else:
        fc = sum([[DEC[meta.decision[c]]] * 12 for c in cabs], [])
        tr.append(mesh_boxes(fills, facecolor=fc, hovertext=hov, hoverinfo='text', opacity=1))
    if show_rec:
        xs, ys, zs = [], [], []
        for c in cabs:
            if meta.recommended_kw[c] >= meta.reserved_kw[c] - 1e-6:
                continue                                   # لا خفض: المستوى المقترح = أعلى الكبينة
            x, y, z = pos[c][0], pos[c][1], HGT * meta.recommended_kw[c] / meta.reserved_kw[c]
            for px, py in [(x, y), (x + W, y), (x + W, y + D), (x, y + D), (x, y), (None, None)]:
                xs.append(px); ys.append(py); zs.append(z if px is not None else None)
        tr.append(go.Scatter3d(x=xs, y=ys, z=zs, mode='lines', line=dict(color=NAVY, width=5), hoverinfo='skip'))
    # المواضع الشاغرة والمواقع المقترحة للكبائن الجديدة
    placed = {(r, i): lbl for r, i, lbl in (placements or [])}
    empty = [(i * (W + GAP), ROW_Y[r], 0, W, D, HGT) for r in range(len(types)) for i in FREE_SLOTS if (r, i) not in placed]
    if empty:
        tr.append(wire(empty, '#B4BFCC', 1))
    if placed:
        boxes = [(i * (W + GAP), ROW_Y[r], 0, W, D, HGT) for (r, i) in placed]
        tr.append(mesh_boxes(boxes, color='#2F80ED', opacity=.55, hoverinfo='text',
                             hovertext=sum([[f'<b>موقع مقترح</b><br>{lbl}'] * 8 for lbl in placed.values()], [])))
        tr.append(wire(boxes, '#1C5FC4', 3))
    tr.append(go.Scatter3d(x=[L / 2] * 3, y=[(D + ROW_Y[1]) / 2, (ROW_Y[1] + D + ROW_Y[2]) / 2, (ROW_Y[2] + D + ROW_Y[3]) / 2],
                           z=[0.05] * 3, mode='text', text=['ممر بارد', 'ممر ساخن', 'ممر بارد'],
                           textfont=dict(size=12, color=['#2F6F9F', '#B0603A', '#2F6F9F'], family=FONT), hoverinfo='skip'))
    fig = go.Figure(tr)
    ax = dict(visible=False, showbackground=False)
    fig.update_layout(height=height, margin=dict(l=0, r=0, t=10, b=0), showlegend=False, paper_bgcolor='rgba(0,0,0,0)',
                      font=dict(family=FONT), hoverlabel=dict(font_family=FONT, bgcolor='#fff'),
                      scene=dict(xaxis=ax, yaxis=ax, zaxis=ax, aspectmode='data', bgcolor='rgba(0,0,0,0)',
                                 camera=dict(eye=dict(x=-1.15, y=-1.85, z=1.25), center=dict(x=-0.1, y=0, z=-0.15))))
    return fig

with tabs[0]:
    section('التوأم الرقمي لمركز البيانات',
            'نموذج ثلاثي الأبعاد لمركز البيانات: الإطار الشفاف يمثل السعة المحجوزة لكل كبينة، والجزء الملوّن يمثل الحمل الفعلي، '
            'والإطار الداكن يحدد مستوى السعة التي يقترحها النموذج. يمكن تدوير المشهد وتكبيره، والمرور على أي كبينة لعرض تفاصيلها.')
    c1, c2, c3 = st.columns([1.3, 2.4, 1])
    mode = c1.radio('طريقة العرض', ['مستوى الحمل', 'قرار النموذج'], horizontal=True)
    days = list(daily.index)
    day = c2.select_slider('اليوم', options=days, value=days[days.index(daily.sum(axis=1).idxmax())],
                           format_func=lambda d: f'{d:%Y-%m-%d}', disabled=(mode != 'مستوى الحمل'))
    show_rec = c3.toggle('إظهار السعة المقترحة', value=True)
    left, right = st.columns([3.2, 1])
    left.plotly_chart(twin_fig('load' if mode == 'مستوى الحمل' else 'decision',
                               day if mode == 'مستوى الحمل' else None, show_rec),
                      width='stretch', config={'displaylogo': False})
    with right:
        st.markdown('<div class="card" style="margin-bottom:12px"><div class="kpi-l" style="margin-bottom:6px">'
                    'ترتيب الصفوف (من الأمام إلى الخلف)</div>' + ''.join(
                        f'<div class="legend-row"><span style="color:{TEAL};font-weight:700">{i + 1}</span>{TYPE_AR[t]}</div>'
                        for i, t in enumerate(types)) +
                    f'<div class="legend-row" style="color:{MUTED};font-size:12px;margin-top:6px">'
                    'الممرات الزرقاء باردة، والبرتقالية ساخنة، ووحدات التبريد على الجانب.</div></div>',
                    unsafe_allow_html=True)
        if mode == 'مستوى الحمل':
            u = daily.loc[day] / meta.reserved_kw
            tot = daily.loc[day].sum()
            st.markdown(f'<div class="sec-d">ذروة الحمل في {day:%Y-%m-%d}</div>', unsafe_allow_html=True)
            kpis([('إجمالي الحمل', kw(tot, 0), f'{tot / RES_TOT:.0%} من السعة المحجوزة', None),
                  ('أعلى كبينة حملًا', u.idxmax(), f'{u.max():.0%} من المحجوز', 'bad' if u.max() > .8 else None),
                  ('كبائن تتجاوز 80%', f'{int((u > .8).sum())}', 'من أصل 80 كبينة', None)])
        else:
            cnt = C.decision.value_counts()
            st.markdown('<div class="card">' + ''.join(
                f'<div class="legend-row"><span class="legend-sw" style="background:{DEC[d]}"></span>{d}'
                f'<span style="margin-right:auto;color:{MUTED}">{cnt.get(d, 0)} كبينة</span></div>' for d in ORDER)
                + '</div>', unsafe_allow_html=True)
            kpis([('السعة المحررة', kw(FREED), f'{FREED / RES_TOT:.1%} من السعة المحجوزة', 'good')])
    section('فحص كبينة')
    cab_card(st.selectbox('اختر الكبينة', C.cab, index=int(np.where(C.cab == 'CAB-57')[0][0]), key='twin_cab'))

# ================================================================== المحاكاة الزمنية
def replay_fig(step):
    cabs = [[c for c in C.cab if meta.type[c] == t] for t in types]
    util = daily / meta.reserved_kw
    total = daily.sum(axis=1)
    codes = {d: i for i, d in enumerate(ORDER)}
    dec_cs = []
    for i, d in enumerate(ORDER):
        dec_cs += [[i / 4, DEC[d]], [(i + 1) / 4, DEC[d]]]
    ylab = [TYPE_AR[t] for t in types]

    def heat(i):
        return go.Heatmap(z=[[util[c].iloc[i] for c in row] for row in cabs], zmin=0, zmax=1, colorscale=LOAD_CS,
                          xgap=3, ygap=3, colorbar=dict(title='الحمل', tickformat='.0%', len=.45, y=.78, thickness=14),
                          text=[[f'{c}: {util[c].iloc[i]:.0%}' for c in row] for row in cabs], hoverinfo='text')
    def line(i):
        return go.Scatter(x=total.index[:i + 1], y=total.values[:i + 1], line=dict(color=TEAL, width=2),
                          fill='tozeroy', fillcolor='rgba(14,124,123,.10)', hoverinfo='x+y')
    base = [dict(type='line', xref='x2', yref='y2', x0=total.index[0], x1=total.index[-1], y0=RES_TOT, y1=RES_TOT,
                 line=dict(dash='dash', color=MUTED))]
    final = base + [
        dict(type='rect', xref='x2', yref='y2', x0=total.index[0], x1=total.index[-1], y0=REC_TOT, y1=RES_TOT,
             fillcolor='rgba(31,157,116,.15)', line_width=0),
        dict(type='line', xref='x2', yref='y2', x0=total.index[0], x1=total.index[-1], y0=REC_TOT, y1=REC_TOT,
             line=dict(color=NAVY, width=3))]
    ann = [dict(xref='x2', yref='y2', x=total.index[len(total) // 2], y=(RES_TOT + REC_TOT) / 2, showarrow=False,
                text=f'<b>السعة المحررة: {FREED:,.0f} kW ({FREED / RES_TOT:.1%})</b>', font=dict(size=16, color='#14694E'))]
    def title(i):
        return f'{total.index[i]:%Y-%m-%d}  ·  الحمل الإجمالي {total.iloc[i]:,.0f} kW من أصل {RES_TOT:,.0f} kW محجوزة'

    days_ = list(range(0, len(total), step)) + [len(total) - 1]
    frames = [go.Frame(name=str(i), data=[heat(i), line(i)], traces=[0, 1],
                       layout=dict(title_text=title(i), shapes=base, annotations=[])) for i in days_]
    final_heat = go.Heatmap(z=[[codes[meta.decision[c]] for c in row] for row in cabs], zmin=0, zmax=4,
                            colorscale=dec_cs, xgap=3, ygap=3,
                            colorbar=dict(title='القرار', len=.45, y=.78, thickness=14,
                                          tickvals=[.5, 1.5, 2.5, 3.5], ticktext=ORDER),
                            text=[[f'{c}: {meta.decision[c]}' for c in row] for row in cabs], hoverinfo='text')
    frames.append(go.Frame(name='model', data=[final_heat, line(len(total) - 1)], traces=[0, 1],
                           layout=dict(title_text='قرار النموذج لكل كبينة بعد تحليل عام كامل',
                                       shapes=final, annotations=ann)))
    fig = make_subplots(rows=2, cols=1, row_heights=[.45, .55], vertical_spacing=.08)
    fig.add_trace(heat(0), 1, 1); fig.add_trace(line(0), 2, 1)
    fig.frames = frames
    btn = dict(frame=dict(duration=90, redraw=True), transition=dict(duration=0), fromcurrent=True)
    style(fig, 720, margin=dict(l=170, r=20, t=70, b=40), showlegend=False, title_text=title(0), shapes=base,
          yaxis=dict(tickvals=list(range(len(types))), ticktext=ylab, autorange='reversed'),
          xaxis=dict(showticklabels=False, range=[-0.5, 19.5], fixedrange=True, showgrid=False),
          xaxis2=dict(range=[total.index[0], total.index[-1]]), yaxis2=dict(range=[0, RES_TOT * 1.08], title='kW'),
          updatemenus=[dict(type='buttons', direction='left', x=0, y=-.06, xanchor='left', bgcolor='#fff',
                            bordercolor=LINE, font=dict(family=FONT), buttons=[
              dict(label='▶ تشغيل', method='animate', args=[None, btn]),
              dict(label='⏸ إيقاف', method='animate', args=[[None], dict(frame=dict(duration=0, redraw=False), mode='immediate')]),
              dict(label='قرار النموذج', method='animate',
                   args=[['model'], dict(frame=dict(duration=0, redraw=True), mode='immediate')])])],
          sliders=[dict(active=0, x=.32, len=.68, y=-.04, currentvalue=dict(visible=False), bordercolor=LINE,
                        steps=[dict(label='', method='animate', args=[[f.name], dict(mode='immediate', frame=dict(duration=0, redraw=True))])
                               for f in frames])])
    return fig

with tabs[1]:
    section('محاكاة عام كامل', 'كل إطار يمثل يومًا من عام 2026. تُظهر الخلايا حمل كل كبينة نسبةً إلى سعتها المحجوزة، '
            'ويُظهر المنحنى الحمل الإجمالي مقابل السعة المحجوزة. في الإطار الأخير يعرض النموذج قراره لكل كبينة.')
    total = daily.sum(axis=1)
    kpis([('ذروة الحمل السنوية', kw(total.max(), 0), f'في {total.idxmax():%Y-%m-%d}', None),
          ('السعة المحجوزة', kw(RES_TOT, 0), None, None),
          ('السعة بعد التحسين', kw(REC_TOT, 0), f'−{FREED:,.1f} kW', 'good'),
          ('نسبة التحرير', f'{FREED / RES_TOT:.1%}', None, 'good')])
    step = st.select_slider('سرعة العرض (أيام لكل إطار)', [1, 2, 3, 7], value=2)
    st.plotly_chart(replay_fig(step), width='stretch', config={'displaylogo': False})

# ================================================================== ملخص النتائج
with tabs[2]:
    section('ملخص النتائج')
    kpis([('إجمالي السعة المحجوزة', kw(RES_TOT, 0), f'{len(C)} كبينة', None),
          ('السعة المحررة', kw(FREED), f'{FREED / RES_TOT:.1%} من الإجمالي', 'good'),
          ('كبائن تتطلب فحصًا', f'{int((C.decision == "تتطلب فحصًا").sum())}', 'رصدها كاشف السلوك الشاذ', 'bad'),
          ('القيمة التقديرية', f'{FREED / 1000 * cost_mw:,.0f} ريال' if cost_mw else '—',
           None if cost_mw else 'أدخل تكلفة الميجاواط من الإعدادات', None)])
    bt = R['by_type'].reset_index()
    bt['name'] = bt.type.map(TYPE_AR)
    l, r = st.columns([3, 2])
    fig = go.Figure([go.Bar(name='السعة المحجوزة', x=bt.name, y=bt.reserved_kw, marker_color='#C5CEDA'),
                     go.Bar(name='السعة المقترحة', x=bt.name, y=bt.recommended_kw, marker_color=TEAL,
                            text=[f'−{p:.0%}' for p in bt.freed_pct], textposition='outside')])
    l.plotly_chart(style(fig, 400, barmode='group', title='السعة المحجوزة مقابل المقترحة حسب الفئة',
                         yaxis_title='kW'), width='stretch')
    cnt = C.groupby('type').decision.value_counts().unstack(fill_value=0).reindex(columns=ORDER, fill_value=0)
    fig2 = go.Figure([go.Bar(name=d, y=[TYPE_AR[t] for t in cnt.index], x=cnt[d], orientation='h', marker_color=DEC[d])
                      for d in ORDER])
    r.plotly_chart(style(fig2, 400, barmode='stack', title='توزيع قرارات النموذج', margin=dict(l=170, r=20, t=50, b=40)),
                   width='stretch')
    show = bt[['name', 'cabinets', 'reserved_kw', 'recommended_kw', 'freed_kw', 'freed_pct', 'extra_cabinets_same_type']]
    show.columns = ['الفئة', 'عدد الكبائن', 'المحجوز (kW)', 'المقترح (kW)', 'المحرر (kW)', 'نسبة التحرير', 'كبائن إضافية ممكنة']
    st.dataframe(show.style.format({'المحجوز (kW)': '{:.1f}', 'المقترح (kW)': '{:.1f}', 'المحرر (kW)': '{:.1f}',
                                    'نسبة التحرير': '{:.1%}'}), hide_index=True, width='stretch')

# ================================================================== الأثر قبل وبعد
with tabs[3]:
    section('قياس الأثر', '«قبل»: حجز السعة وفق ما يطلبه المورّد (الممارسة الحالية). «بعد»: حجز السعة وفق توصية النموذج.')
    res, rec, avg = C.reserved_kw, C.recommended_kw, C['mean']
    reduced = C.freed_kw > 0
    headroom = ((rec - C.min_max) / rec)[reduced]
    extra = int(R['by_type'].extra_cabinets_same_type.sum())
    rows = [('السعة المحجوزة', res.sum(), rec.sum(), 'kW'),
            ('نسبة الاستغلال', avg.sum() / res.sum(), avg.sum() / rec.sum(), '%'),
            ('السعة غير المستغلة', (res - avg).sum(), (rec - avg).sum(), 'kW'),
            ('السعة المتاحة لاستضافات جديدة', 0.0, FREED, 'kW'),
            ('كبائن إضافية يمكن استضافتها', 0, extra, 'كبينة'),
            ('كبائن ذات سلوك شاذ تم رصدها', 0, int((C.decision == 'تتطلب فحصًا').sum()), 'كبينة')]
    if cost_mw:
        rows.append(('القيمة التقديرية للسعة المحررة', 0, FREED / 1000 * cost_mw, 'ريال'))

    def fmt(v, u):
        return f'{v:.1%}' if u == '%' else f'{v:,.0f} {u}' if u in ('ريال', 'كبينة') else f'{v:,.1f} {u}'
    kpis([(n, fmt(a, u), f'قبل: {fmt(b, u)}', 'good') for n, b, a, u in rows])

    section('هل تأثرت موثوقية التشغيل؟')
    kpis([('كبائن تجاوزت السعة المقترحة', f'{m["exceed"]} / {len(C)}', 'اختبار على أربعة أشهر لم يرها النموذج', 'good'),
          ('أدنى هامش أمان بعد الخفض', f'{headroom.min():.0%}', 'بين السعة المقترحة وأعلى قراءة لحظية', None),
          ('متوسط هامش الأمان بعد الخفض', f'{headroom.mean():.0%}', None, None)])
    g = C.groupby('type').agg(res=('reserved_kw', 'sum'), rec=('recommended_kw', 'sum'), avg=('mean', 'sum'))
    names = [TYPE_AR[t] for t in g.index]
    l, r = st.columns(2)
    fu = go.Figure([go.Bar(name='قبل', x=names, y=g.avg / g.res, marker_color='#C5CEDA',
                           text=[f'{v:.0%}' for v in g.avg / g.res], textposition='outside'),
                    go.Bar(name='بعد', x=names, y=g.avg / g.rec, marker_color=TEAL,
                           text=[f'{v:.0%}' for v in g.avg / g.rec], textposition='outside')])
    l.plotly_chart(style(fu, 400, barmode='group', title='نسبة الاستغلال حسب الفئة',
                         yaxis=dict(tickformat='.0%', range=[0, 1])), width='stretch')
    fw = go.Figure([go.Bar(name='قبل', x=names, y=g.res - g.avg, marker_color='#C5CEDA'),
                    go.Bar(name='بعد', x=names, y=g.rec - g.avg, marker_color=TEAL)])
    r.plotly_chart(style(fw, 400, barmode='group', title='السعة غير المستغلة حسب الفئة (kW)'), width='stretch')
    out = pd.DataFrame([(n, fmt(b, u), fmt(a, u)) for n, b, a, u in rows], columns=['المؤشر', 'قبل', 'بعد'])
    st.dataframe(out, hide_index=True, width='stretch')
    st.download_button('تنزيل جدول الأثر (CSV)', out.to_csv(index=False).encode('utf-8-sig'), 'impact_before_after.csv', 'text/csv')

# ================================================================== اختبار الإجهاد
with tabs[4]:
    section('اختبار الإجهاد: فقدان مسار تغذية',
            'نفترض أسوأ حالة تشغيلية: فقدان أحد مساري التغذية (2N)، فيحمل المسار المتبقي كامل حمل مركز البيانات. '
            'يتحقق الاختبار من قدرة المسار المتبقي على تحمّل الحمل، ومن بقاء كل كبينة ضمن سعتها المقترحة.')
    c1, c2, c3 = st.columns(3)
    surge = c1.slider('زيادة مفاجئة في الحمل', 0, 50, 10, 5, format='%d%%') / 100
    fill = c2.toggle('إشغال السعة المحررة باستضافات جديدة', value=True,
                     help='نفترض أن السعة المحررة شُغلت بكبائن جديدة تسلك سلوك الكبائن القائمة')
    coincide = c3.toggle('تزامن الذروات اللحظية لجميع الكبائن', value=False,
                         help='أسوأ حالة نظرية: كل كبينة تبلغ أعلى قراءة لحظية لها في اللحظة نفسها')
    obs_peak = float(daily.sum(axis=1).max())
    base = float(C.min_max.sum()) if coincide else obs_peak
    new_load = FREED * obs_peak / REC_TOT if fill else 0.0
    total = (base + new_load) * (1 + surge)
    margin = 1 - total / CAP if CAP else -1
    max_surge = CAP / (base + new_load) - 1 if base + new_load else 0
    red = C.freed_kw > 0
    cab_limit = float((C.recommended_kw[red] / C.min_max[red]).min() - 1)
    ex_after = C[(C.min_max * (1 + surge) > C.recommended_kw)]
    ex_before = C[(C.min_max * (1 + surge) > C.reserved_kw)]
    if margin >= .10 and ex_after.shape[0] == ex_before.shape[0]:
        v, col, msg = 'التشغيل آمن', '#1F9D74', 'يتحمّل المسار المتبقي كامل الحمل بهامش مريح، ولم يتسبب التحسين في أي تجاوز إضافي على مستوى الكبائن.'
    elif margin >= 0:
        v, col, msg = 'آمن بهامش محدود', '#E0A030', 'يتحمّل المسار المتبقي الحمل، لكن الهامش أقل من 10% أو ظهرت تجاوزات على مستوى بعض الكبائن؛ يُوصى بالمراقبة.'
    else:
        v, col, msg = 'تجاوز سعة المسار', '#D64545', f'يتجاوز الحمل سعة المسار المتبقي بمقدار {total - CAP:,.1f} kW في هذا السيناريو.'
    st.markdown(f'<div class="verdict" style="border:1px solid {col}55;border-right:6px solid {col}">'
                f'<div style="font-size:24px;font-weight:700;color:{col}">{v}</div>'
                f'<div style="font-size:14px;color:{INK};margin-top:4px">{msg}</div></div>', unsafe_allow_html=True)
    kpis([('الحمل على المسار المتبقي', kw(total, 0), f'من أصل {CAP:,.0f} kW', None),
          ('الهامش المتبقي', f'{margin:.1%}', None, 'good' if margin >= .1 else 'bad'),
          ('أقصى زيادة يتحملها المسار', f'{max_surge:.0%}', 'قبل بلوغ سعة المسار', None),
          ('أقصى زيادة تتحملها الكبائن المخفّضة', f'{cab_limit:.0%}', 'قبل تجاوز أي كبينة سعتها المقترحة', None)])
    l, r = st.columns([1.2, 1])
    parts = [('الحمل المرصود' if not coincide else 'تزامن الذروات اللحظية', base, '#5FB3B0'),
             ('الاستضافات الجديدة', new_load * 1, '#2F80ED'), ('الزيادة المفاجئة', (base + new_load) * surge, '#E0A030')]
    fb = go.Figure([go.Bar(y=['المسار المتبقي'], x=[val], orientation='h', name=n, marker_color=c_,
                           text=[f'{val:,.0f}'], textposition='inside') for n, val, c_ in parts if val > 0])
    fb.add_vline(x=CAP, line_dash='dash', line_color=NAVY, annotation_text=f'سعة المسار {CAP:,.0f} kW', annotation_position='top')
    l.plotly_chart(style(fb, 260, barmode='stack', xaxis=dict(title='kW', range=[0, max(CAP, total) * 1.12]),
                         margin=dict(l=110, r=20, t=50, b=40), legend=dict(orientation='h', y=1.35)), width='stretch')
    sv = np.linspace(0, .6, 61)
    fs = go.Figure(go.Scatter(x=sv, y=1 - (base + new_load) * (1 + sv) / CAP, line=dict(color=TEAL, width=3)))
    fs.add_hline(y=0, line_color='#D64545', line_dash='dash'); fs.add_hline(y=.1, line_color='#E0A030', line_dash='dot')
    fs.add_vline(x=surge, line_color=NAVY)
    r.plotly_chart(style(fs, 260, title='الهامش المتبقي مقابل نسبة الزيادة', showlegend=False,
                         xaxis=dict(tickformat='.0%', title='الزيادة في الحمل'), yaxis=dict(tickformat='.0%')), width='stretch')
    section('الكبائن تحت الإجهاد', 'كل نقطة كبينة: الأفقي سعتها المقترحة، والرأسي أعلى قراءة لحظية بعد تطبيق الزيادة. '
            'النقاط فوق الخط تتجاوز سعتها المقترحة.')
    stressed = C.min_max * (1 + surge)
    fsc = go.Figure()
    for d in ORDER:
        g = C[C.decision == d]
        fsc.add_trace(go.Scatter(x=g.recommended_kw, y=stressed[g.index], mode='markers', name=d,
                                 marker=dict(color=DEC[d], size=10, line=dict(color='#fff', width=1)),
                                 text=g.cab, hovertemplate='%{text}<br>المقترح %{x:.2f} kW<br>الذروة %{y:.2f} kW<extra></extra>'))
    mx = float(max(C.recommended_kw.max(), stressed.max())) * 1.05
    fsc.add_trace(go.Scatter(x=[0, mx], y=[0, mx], mode='lines', line=dict(color=MUTED, dash='dash'), showlegend=False, hoverinfo='skip'))
    a, b = st.columns([2, 1])
    a.plotly_chart(style(fsc, 420, xaxis=dict(title='السعة المقترحة (kW)', range=[0, mx]),
                         yaxis=dict(title='الذروة اللحظية بعد الزيادة (kW)', range=[0, mx])), width='stretch')
    with b:
        kpis([('كبائن تتجاوز سعتها المقترحة', f'{len(ex_after)}', f'مقابل {len(ex_before)} وفق السعة المحجوزة الحالية',
               'good' if len(ex_after) == len(ex_before) else 'bad')])
        if len(ex_after):
            st.dataframe(ex_after[['cab', 'decision']].rename(columns={'cab': 'الكبينة', 'decision': 'القرار'}),
                         hide_index=True, width='stretch', height=200)

# ================================================================== أفق السعة
with tabs[5]:
    section('أفق السعة: متى يمتلئ مركز البيانات؟',
            'يقدّر النموذج المدة المتبقية حتى امتلاء مركز البيانات وفق الطلب الشهري على الاستضافة ونمو الحمل، قبل التحسين وبعده.')
    mt = daily.sum(axis=1).resample('MS').mean()
    from scipy.stats import theilslopes
    g_est = float(max(0.0, theilslopes(mt.values, np.arange(len(mt)))[0] * 12 / mt.mean()))
    c1, c2, c3 = st.columns(3)
    demand = c1.number_input('الطلب الشهري على الاستضافة (kW)', min_value=0.0, value=15.0, step=5.0)
    growth = c2.slider('النمو السنوي في حمل الكبائن القائمة', 0.0, 30.0, round(g_est * 100, 1), 0.5, format='%.1f%%',
                       help=f'القيمة الافتراضية مقدّرة من بيانات 2026: {g_est:.1%} سنويًا') / 100
    model_alloc = c3.toggle('حجز الطلبات الجديدة وفق النموذج', value=True,
                            help='حجز الطلبات الجديدة بنسبة الاحتياج الفعلي لفئتها بدل كامل السعة المطلوبة')
    ok_c = C[C.decision != 'تتطلب فحصًا']
    fleet = float(ok_c.recommended_kw.sum() / ok_c.reserved_kw.sum()) if model_alloc else 1.0
    months = np.arange(0, 61)
    before = RES_TOT + demand * months
    after = np.minimum(REC_TOT * (1 + growth) ** (months / 12), RES_TOT) + demand * fleet * months
    def runway(curve):
        over = np.where(curve >= CAP - 1e-6)[0] if demand > 0 else np.where(curve > CAP + 1e-6)[0]
        return int(over[0]) if len(over) else None
    rb, ra = runway(before), runway(after)
    def mtxt(x):
        return 'أكثر من 60 شهرًا' if x is None else ('ممتلئ الآن' if x == 0 else f'{x} شهرًا')
    gained = (60 if ra is None else ra) - (60 if rb is None else rb)
    start = daily.index[-1] + pd.offsets.MonthBegin(1)
    kpis([('أفق السعة قبل التحسين', mtxt(rb), None, 'bad' if rb == 0 else None),
          ('أفق السعة بعد التحسين', mtxt(ra), None if ra is None else f'حتى {start + pd.DateOffset(months=ra):%Y-%m}', 'good'),
          ('المدة المكتسبة', f'{gained}{"+" if ra is None else ""} شهرًا', 'تأجيل الحاجة إلى إنشاء سعة جديدة', 'good'),
          ('سعة الطلبات المستوعبة', kw(demand * (60 if ra is None else ra), 0), 'خلال أفق السعة بعد التحسين', None)])
    x = [start + pd.DateOffset(months=int(k)) for k in months]
    fr = go.Figure([go.Scatter(x=x, y=before, name='قبل التحسين', line=dict(color='#9AA6B5', width=3)),
                    go.Scatter(x=x, y=after, name='بعد التحسين', line=dict(color=TEAL, width=3))])
    fr.add_hline(y=CAP, line_dash='dash', line_color=NAVY, annotation_text=f'سعة مركز البيانات {CAP:,.0f} kW', annotation_position='top right')
    for rw, c_, lbl in [(rb, '#9AA6B5', 'امتلاء قبل التحسين'), (ra, TEAL, 'امتلاء بعد التحسين')]:
        if rw is not None:
            fr.add_trace(go.Scatter(x=[x[rw]], y=[CAP], mode='markers+text', marker=dict(size=12, color=c_),
                                    text=[lbl], textposition='bottom center', showlegend=False))
    if rb is not None and ra is not None and ra > rb:
        fr.add_vrect(x0=x[rb], x1=x[ra], fillcolor='rgba(31,157,116,.10)', line_width=0,
                     annotation_text=f'{gained} شهرًا إضافيًا', annotation_position='top')
    st.plotly_chart(style(fr, 440, title='السعة الملتزم بها عبر الزمن', yaxis_title='kW'), width='stretch')
    st.caption(f'الافتراضات: الطلبات الجديدة تُحجز {"بنسبة " + format(fleet, ".0%") + " من السعة المطلوبة (متوسط احتياج الكبائن السليمة)" if model_alloc else "بكامل السعة المطلوبة"}، '
               f'والسعة المقترحة للكبائن القائمة تنمو {growth:.1%} سنويًا مع نمو حملها ولا تتجاوز سعتها المحجوزة الأصلية.')

# ================================================================== طلب استضافة جديد
def row_headroom():
    g = C.groupby('type').agg(res=('reserved_kw', 'sum'), rec=('recommended_kw', 'sum'))
    return {r: float(g.res[t] - g.rec[t]) for r, t in enumerate(types)}

def place(n, alloc, n_type):
    """يوزّع الكبائن الجديدة على المواضع الشاغرة حسب هامش لوحة توزيع كل صف بعد التحسين"""
    head = row_headroom(); own = types.index(n_type)
    order = [own] + sorted([r for r in head if r != own], key=lambda r: -head[r])
    plan, left = [], int(n)
    for r in order:
        k = min(len(FREE_SLOTS), int(head[r] // alloc) if alloc > 0 else 0, left)
        plan += [(r, FREE_SLOTS[i]) for i in range(k)]; left -= k
        if left == 0:
            break
    return plan, left

def type_ratio(t):
    g = C[(C.type == t) & (C.decision != 'تتطلب فحصًا')]
    return float(min(1.0, (g.recommended_kw / g.reserved_kw).quantile(0.9)))

with tabs[6]:
    section('تقييم طلب استضافة جديد', 'أدخل بيانات الطلب، وسيحدد النموذج مدى توفر السعة قبل التحسين وبعده.')
    cap = CAP
    i2, i3, i4 = st.columns(3)
    n_type = i2.selectbox('فئة النظام', types, format_func=lambda t: TYPE_AR[t])
    n_cabs = i3.number_input('عدد الكبائن', min_value=1, value=5, step=1)
    n_kw = i4.number_input('السعة المطلوبة لكل كبينة (kW)', min_value=0.1,
                           value=float(meta[meta.type == n_type].reserved_kw.iloc[0]), step=0.5, key=f'kw_{n_type}')
    avail_before, avail_after = cap - RES_TOT, cap - REC_TOT
    ratio = type_ratio(n_type)
    need_full, need_model = n_cabs * n_kw, n_cabs * n_kw * ratio
    if need_full <= avail_before:
        v, col, msg = 'السعة متاحة', '#1F9D74', 'السعة الحالية تكفي لاستيعاب الطلب بكامل السعة المطلوبة دون الحاجة إلى التحسين.'
    elif need_full <= avail_after:
        v, col, msg = 'السعة متاحة بفضل النموذج', TEAL, (
            'وفق الممارسة الحالية لا تتوفر سعة لهذا الطلب. بعد التحسين، تكفي السعة المحررة من الكبائن القائمة '
            'لاستيعاب الطلب **بكامل** السعة التي طلبها المورّد.')
    elif need_model <= avail_after:
        v, col, msg = 'السعة متاحة بشروط', '#E0A030', (
            f'لا تكفي السعة لحجز كامل الطلب، إلا أن أنظمة فئة «{TYPE_AR[n_type]}» تحتاج فعليًا نحو {ratio:.0%} من سعتها '
            f'المحجوزة. يُوصى بحجز {need_model:,.1f} kW بقرار «خفض مع المراقبة»، وإعادة التقييم بعد ثلاثة أشهر من التشغيل.')
    else:
        v, col, msg = 'السعة غير كافية', '#D64545', f'حتى بعد التحسين، يبلغ العجز {need_model - avail_after:,.1f} kW.'
    st.markdown(f'<div class="verdict" style="border:1px solid {col}55;border-right:6px solid {col}">'
                f'<div style="font-size:24px;font-weight:700;color:{col}">{v}</div></div>', unsafe_allow_html=True)
    st.markdown(msg)
    kpis([('المتاح قبل التحسين', kw(max(avail_before, 0)), None, None),
          ('المتاح بعد التحسين', kw(max(avail_after, 0)), None, 'good'),
          ('الطلب بالسعة الكاملة', kw(need_full), None, None),
          ('الطلب وفق النموذج', kw(need_model), f'{ratio:.0%} من السعة المطلوبة', None)])
    fit_full, fit_model = int(max(avail_after, 0) // n_kw), int(max(avail_after, 0) // (n_kw * ratio))
    st.caption(f'بعد التحسين يمكن استضافة {fit_full} كبينة من هذه الفئة بالسعة الكاملة، أو {fit_model} كبينة وفق توصية النموذج.')
    req = [need_full, need_full if need_full <= avail_after else need_model]
    fig = go.Figure([
        go.Bar(y=['قبل التحسين', 'بعد التحسين'], x=[RES_TOT, REC_TOT], orientation='h', name='الكبائن القائمة',
               marker_color='#C5CEDA', text=[f'{RES_TOT:,.0f}', f'{REC_TOT:,.0f}'], textposition='inside'),
        go.Bar(y=['قبل التحسين', 'بعد التحسين'], x=req, orientation='h', name='الطلب الجديد', marker_color=col,
               text=[f'{x:,.0f}' for x in req], textposition='inside')])
    fig.add_vline(x=cap, line_dash='dash', line_color=NAVY, annotation_text=f'سعة مركز البيانات {cap:,.0f} kW',
                  annotation_position='top')
    st.plotly_chart(style(fig, 280, barmode='stack', xaxis_title='kW', margin=dict(l=110, r=20, t=50, b=40),
                          yaxis=dict(autorange='reversed'), legend=dict(orientation='h', y=1.25)), width='stretch')

    # ---- اقتراح أفضل موقع
    section('الموقع المقترح داخل مركز البيانات',
            'يغذّي كل صف لوحة توزيع سعتها مجموع السعة المحجوزة لكبائن الصف. يختار النموذج المواضع الشاغرة في صف الفئة نفسها أولًا، '
            'ثم في الصفوف ذات الهامش الأكبر في لوحات التوزيع بعد التحسين.')
    alloc = n_kw if need_full <= avail_after else n_kw * ratio
    plan, left = place(n_cabs, alloc, n_type)
    if not plan:
        st.warning('لا توجد مواضع مناسبة: لوحات التوزيع لا تملك هامشًا كافيًا، أو لا توجد مواضع شاغرة.')
    else:
        head = row_headroom()
        used = pd.Series([r for r, _ in plan]).value_counts()
        P = pd.DataFrame([(f'N-{k + 1:02d}', TYPE_AR[types[r]], f'الصف {r + 1}', f'الموضع {i + 1}', alloc) for k, (r, i) in enumerate(plan)],
                         columns=['الكبينة الجديدة', 'صف الفئة', 'الصف', 'الموضع', 'السعة المحجوزة (kW)'])
        kpis([('كبائن تم تحديد موقعها', f'{len(plan)} / {n_cabs}', None if left == 0 else f'تعذّر توزيع {left} كبينة', 'good' if left == 0 else 'bad'),
              ('صفوف مستخدمة', f'{used.size}', ' · '.join(f'الصف {r + 1}' for r in used.index), None),
              ('السعة المحجوزة لكل كبينة جديدة', kw(alloc, 2), None, None)])
        labels = [(r, i, f'{P.iloc[k, 0]} · الصف {r + 1} · الموضع {i + 1}<br>السعة المحجوزة: {alloc:.2f} kW')
                  for k, (r, i) in enumerate(plan)]
        st.plotly_chart(twin_fig('decision', None, False, placements=labels, height=540), width='stretch',
                        config={'displaylogo': False}, key='twin_place')
        st.caption('المربعات الزرقاء: المواقع المقترحة · الإطارات المتقطعة: مواضع شاغرة')
        a, b = st.columns(2)
        hp = pd.DataFrame([(f'الصف {r + 1}', TYPE_AR[t], head[r], head[r] - used.get(r, 0) * alloc)
                           for r, t in enumerate(types)], columns=['الصف', 'الفئة', 'هامش اللوحة قبل (kW)', 'هامش اللوحة بعد (kW)'])
        a.dataframe(hp.style.format({'هامش اللوحة قبل (kW)': '{:.1f}', 'هامش اللوحة بعد (kW)': '{:.1f}'}),
                    hide_index=True, width='stretch')
        b.dataframe(P.style.format({'السعة المحجوزة (kW)': '{:.2f}'}), hide_index=True, width='stretch')

# ================================================================== تحليل الكبائن
with tabs[7]:
    section('تحليل الكبائن')
    f1, f2 = st.columns(2)
    t_sel = f1.multiselect('الفئة', types, default=types, format_func=lambda t: TYPE_AR[t])
    d_sel = f2.multiselect('القرار', ORDER, default=ORDER)
    T = C[C.type.isin(t_sel) & C.decision.isin(d_sel)].copy()
    T['type'] = T.type.map(TYPE_AR)
    cols = {'cab': 'الكبينة', 'type': 'الفئة', 'reserved_kw': 'المحجوز', 'mean': 'متوسط الحمل', 'min_max': 'أعلى قراءة لحظية',
            'pred_peak_next': 'الذروة المتوقعة', 'recommended_kw': 'المقترح', 'freed_kw': 'المحرر',
            'decision': 'القرار', 'confidence': 'الثقة'}
    st.dataframe(T[list(cols)].rename(columns=cols).style
                 .map(lambda x: f'background-color:{DEC[x]}26;color:{DEC[x]};font-weight:600' if x in DEC else '', subset=['القرار'])
                 .format({k: '{:.2f}' for k in ['المحجوز', 'متوسط الحمل', 'أعلى قراءة لحظية', 'الذروة المتوقعة', 'المقترح', 'المحرر']}
                         | {'الثقة': '{:.0%}'}), hide_index=True, width='stretch', height=320)
    cab = st.selectbox('اختر كبينة للتحليل', C.cab, index=int(np.where(C.cab == 'CAB-57')[0][0]))
    cab_card(cab)
    r_ = meta.loc[cab]
    g1, g2 = st.columns(2)
    fy = go.Figure(go.Scatter(x=daily.index, y=daily[cab], name='ذروة الحمل اليومية', line=dict(color=TEAL)))
    fy.add_hline(y=r_.reserved_kw, line_dash='dash', line_color=MUTED, annotation_text='المحجوز')
    fy.add_hline(y=r_.recommended_kw, line_color=NAVY, line_width=2, annotation_text='المقترح', annotation_position='bottom left')
    g1.plotly_chart(style(fy, 340, title='ذروة الحمل اليومية خلال العام', showlegend=False,
                          yaxis=dict(range=[0, r_.reserved_kw * 1.1], title='kW')), width='stretch')
    mn = R['minute'][cab]
    fm = go.Figure(go.Scatter(x=mn.index, y=mn.values, line=dict(color='#D9822B', width=1)))
    fm.add_hline(y=r_.reserved_kw, line_dash='dash', line_color=MUTED, annotation_text='المحجوز')
    g2.plotly_chart(style(fm, 340, title='القراءات الدقيقية ليوم تشغيلي نموذجي', showlegend=False,
                          yaxis=dict(range=[0, r_.reserved_kw * 1.1], title='kW'), xaxis_title='الدقيقة'), width='stretch')

# ================================================================== موثوقية النموذج
with tabs[8]:
    section('موثوقية النموذج', 'دُرّب المتنبئ على بيانات يناير–أغسطس واختُبر على سبتمبر–ديسمبر. '
            'واختُبر المصنّف على كبائن لم يرها أثناء التدريب (GroupKFold).')
    kpis([('كبائن تجاوزت السعة المقترحة', f'{m["exceed"]} / {len(C)}', None, 'good'),
          ('أدنى هامش أمان متبقٍ', f'{m["min_margin"]:.0%}', None, None),
          ('متوسط خطأ تنبؤ الذروة', f'{m["peak_err"]:+.1%}', 'قبل تطبيق معامل الأمان', None),
          ('دقة المصنّف على كبائن جديدة', f'{m["acc"]:.1%}', f'Macro-F1 = {m["f1"]:.2f}', 'good')])
    l, r = st.columns(2)
    cm = R['cm']
    fc = go.Figure(go.Heatmap(z=cm.values, x=[c.replace('متوقع: ', '') for c in cm.columns],
                              y=[i.replace('فعلي: ', '') for i in cm.index],
                              colorscale=[[0, '#F1F6F8'], [1, TEAL]], text=cm.values, texttemplate='%{text}', showscale=False))
    l.plotly_chart(style(fc, 380, title='مصفوفة الالتباس (الأفقي: توقع النموذج)', yaxis=dict(autorange='reversed'),
                         margin=dict(l=130, r=20, t=50, b=60)), width='stretch')
    imp = R['importance'].sort_values()
    fi = go.Figure(go.Bar(x=imp.values, y=[FEAT_AR.get(k, k) for k in imp.index], orientation='h', marker_color=TEAL))
    r.plotly_chart(style(fi, 380, title='أهمية المتغيرات في قرار المصنّف', xaxis_tickformat='.0%',
                         margin=dict(l=190, r=20, t=50, b=40)), width='stretch')
    btab = R['bt'].round(3).rename(columns={'actual_max': 'الذروة الفعلية', 'pred_max': 'الذروة المتوقعة',
                                            'anomaly_train': 'سلوك شاذ', 'rec': 'السعة المقترحة',
                                            'actual_inst': 'الذروة اللحظية الفعلية', 'peak_err': 'خطأ التنبؤ',
                                            'exceed': 'تجاوز؟'})
    btab.index.name = 'الكبينة'
    st.dataframe(btab, width='stretch')
