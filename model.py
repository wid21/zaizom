"""
البعد الرابع لمراكز البيانات — موديل الذكاء الاصطناعي
=====================================================
ثلاث أجزاء:
  1) المتنبئ (LightGBM Quantile Regression): يتنبأ بأعلى استهلاك ممكن لكل كبينة في المستقبل
  2) كاشف الشذوذ (Isolation Forest): يكشف الكباين اللي تتصرف بشكل مختلف عن أخواتها من نفس النوع
  3) المصنّف (LightGBM Classifier): يعطي القرار النهائي (1 من 4)

التشغيل:  python model.py <مجلد ملفات الإكسل>
"""
import sys, warnings
import numpy as np, pandas as pd, lightgbm as lgb
from sklearn.ensemble import IsolationForest
from scipy.stats import theilslopes
from sklearn.model_selection import GroupKFold
from sklearn.metrics import f1_score, accuracy_score, confusion_matrix
from load import load
from features import minute_feats, window_feats, REF
warnings.filterwarnings('ignore')

SAFETY = 1.25          # معامل السلامة 25% من ملف الفكرة
Q = 0.995              # الكوانتايل المستهدف للمتنبئ
MIN_SAVING = 0.15      # أقل وفر يستاهل نخفض عشانه
HORIZON = 6            # أفق التنبؤ بالشهور (الموديل يعيد التقييم كل شهر)
ANOM_THRESHOLD = 0.6   # Isolation Forest: ~0.5 طبيعي، كل ما قرب من 1 = شاذ
TRAIN_END = '2026-09-01'   # تدريب 8 شهور (يناير–أغسطس) واختبار 4 شهور (سبتمبر–ديسمبر)
LABELS = {0: 'إبقاء السعة', 1: 'خفض مع المراقبة', 2: 'خفض مباشر', 3: 'تتطلب فحصًا'}
TYPES = list(REF)

# ---------------------------------------------------------------- 1) المتنبئ
def calendar(df):
    t = df.ts
    return pd.DataFrame({'hour': t.dt.hour, 'dow': t.dt.dayofweek,
                         'weekend': t.dt.dayofweek.isin([4, 5]).astype(int),   # الجمعة والسبت
                         'type': df.type.map(TYPES.index)})

def level_trend(Htr):
    """مستوى كل كبينة = أعلى متوسط شهري شافه الموديل (محافظ)، + اتجاه نمو Theil-Sen (ما نفترض نزول)"""
    out = {}
    for cab, g in Htr.groupby('cab'):
        mm = g.set_index('ts').kw.resample('MS').mean()
        slope = theilslopes(mm.values, np.arange(len(mm)))[0]
        out[cab] = (mm.max(), max(slope, 0.0), mm.index[-1])
    return out

def fit_forecaster(Htr):
    """المتنبئ يتعلم شكل الاستهلاك داخل الشهر (الساعة، اليوم، الويكند، النوع) كنسبة من متوسط الشهر،
    وبعدين نضربه في مستوى الشهر المتوقع"""
    tr = level_trend(Htr)
    month_mean = Htr.groupby(['cab', Htr.ts.dt.to_period('M')]).kw.transform('mean')
    X = calendar(Htr); y = Htr.kw / month_mean
    m = lgb.LGBMRegressor(objective='quantile', alpha=Q, n_estimators=300, learning_rate=0.05,
                          num_leaves=31, min_child_samples=200, verbose=-1)
    m.fit(X, y, categorical_feature=['type'])
    def predict(df):
        last = df.cab.map(lambda c: tr[c][2])
        ahead = ((df.ts.dt.year - last.dt.year) * 12 + df.ts.dt.month - last.dt.month).clip(lower=0)
        lvl = df.cab.map(lambda c: tr[c][0]) + df.cab.map(lambda c: tr[c][1]) * ahead
        return m.predict(calendar(df)) * lvl.values
    return predict

def future_frame(cabs_types, start, months):
    ts = pd.date_range(start, periods=24 * 30 * months, freq='h')
    return pd.concat([pd.DataFrame({'ts': ts, 'cab': c, 'type': t}) for c, t in cabs_types])

# ---------------------------------------------------------------- 2) كاشف الشذوذ
def anomaly(f):
    """نقارن كل كبينة بأخواتها من نفس النوع (نسبة من الوسيط) ثم Isolation Forest"""
    Z = pd.DataFrame({
        'spike_vs_peers': f.spike_factor / f.groupby('type').spike_factor.transform('median'),
        'jitter_vs_peers': f.min_cv / f.groupby('type').min_cv.transform('median'),
        'peak_vs_peers': f.peak_ratio / f.groupby('type').peak_ratio.transform('median'),
        'inst_peak_vs_ref': f.inst_peak_util / f.ref_max})        # أعلى قراءة لحظية ÷ الحد الأقصى المرجعي
    iso = IsolationForest(n_estimators=500, random_state=0).fit(Z)
    score = -iso.score_samples(Z)                               # كل ما زاد = أغرب
    return score > ANOM_THRESHOLD, score

# ---------------------------------------------------------------- 3) المصنّف
CLS_COLS = ['util', 'cv', 'peak_ratio', 'spike_factor', 'min_cv', 'spike_count',
            'inst_peak_util', 'util_vs_ref', 'peak_util', 'type_code']
def add_cols(f):
    f['peak_util'] = f['max'] / f.reserved_kw
    f['type_code'] = f.type.map(TYPES.index)
    f['rec_rule'] = np.minimum(f.reserved_kw, SAFETY * f['max'] * f.spike_factor)
    return f

def weak_label(f):
    """Labels مبدئية من قواعد ملف الفكرة — في الواقع م. محمد والفريق يراجعونها ويصححونها"""
    saving = 1 - f.rec_rule / f.reserved_kw
    lab = np.where(saving < MIN_SAVING, 0,
          np.where((f.util_vs_ref > 1.2) | (f.cv > 0.3) | (f.inst_peak_util > 0.7), 1, 2))
    problem = (f.spike_factor > 1.25) | (f.inst_peak_util > f.ref_max) | (f.util > f.ref_max)
    return np.where(problem, 3, lab)

def monthly_windows(H, meta, Mf):
    rows = []
    for p, g in H.groupby(H.ts.dt.to_period('M')):
        w = add_cols(window_feats(g, meta, Mf)); w['period'] = str(p); rows.append(w)
    return pd.concat(rows, ignore_index=True)

# ================================================================= التشغيل
def main(datadir, safety=None, horizon=None, save=True):
    global SAFETY, HORIZON
    if safety: SAFETY = safety
    if horizon: HORIZON = horizon
    print('تحميل البيانات...')
    H, M, meta = load(datadir)
    Mf = minute_feats(M)
    cabs_types = meta[['cab', 'type']].values.tolist()
    spike = Mf.set_index('cab').spike_factor
    reserved = meta.set_index('cab').reserved_kw

    # ---- Backtest: نتدرب على 8 شهور ونختبر على 4 شهور ما شافها الموديل
    print('\n[1] المتنبئ — Backtest (تدريب يناير–أغسطس، اختبار سبتمبر–ديسمبر)')
    Htr, Hte = H[H.ts < TRAIN_END], H[H.ts >= TRAIN_END].copy()
    fc = fit_forecaster(Htr)
    Hte['q'] = fc(Hte)
    coverage = (Hte.kw <= Hte.q).mean()
    bt = Hte.groupby('cab').agg(actual_max=('kw', 'max'), pred_max=('q', 'max'))
    ftr = add_cols(window_feats(Htr, meta, Mf)).set_index('cab')
    bt['anomaly_train'] = anomaly(ftr.reset_index())[0]
    bt['rec'] = np.minimum(reserved, SAFETY * bt.pred_max * spike)
    bt.loc[bt.anomaly_train, 'rec'] = reserved               # الشاذة ما تنخفض
    bt['actual_inst'] = bt.actual_max * spike                       # تقدير القراءة اللحظية
    bt['peak_err'] = bt.pred_max / bt.actual_max - 1                # خطأ تنبؤ الذروة قبل معامل السلامة
    bt['exceed'] = (bt.actual_inst > bt.rec) & ~bt.anomaly_train
    print(f'   نسبة الساعات تحت التنبؤ (الهدف {Q:.1%}): {coverage:.2%}')
    print(f'   كباين تجاوزت السعة المقترحة: {int(bt.exceed.sum())} من {len(bt)}')
    ok = ~bt.anomaly_train
    print(f'   كباين شاذة من بيانات التدريب: {list(bt[bt.anomaly_train].index)}')
    print(f'   أقل هامش أمان متبقي (الكباين اللي خفضناها): {((bt.rec - bt.actual_inst) / bt.rec)[ok].min():.1%}')
    print(f'   خطأ تنبؤ الذروة: متوسط {bt.peak_err.mean():+.1%} | أسوأ {bt.peak_err.min():+.1%}')
    print('   الكباين المتجاوزة:', list(bt[bt.exceed].index))

    # ---- المصنّف: نوافذ شهرية = 960 عينة
    print('\n[3] المصنّف — تدريب على نوافذ شهرية (80 كبينة × 12 شهر)')
    W = monthly_windows(H, meta, Mf); W['label'] = weak_label(W)
    gkf = GroupKFold(n_splits=5); pred = np.zeros(len(W), int)
    clf_params = dict(n_estimators=200, learning_rate=0.05, num_leaves=15, min_child_samples=10, verbose=-1)
    for tr_i, te_i in gkf.split(W, W.label, W.cab):          # كباين الاختبار ما شافها الموديل أبدًا
        c = lgb.LGBMClassifier(**clf_params).fit(W.loc[tr_i, CLS_COLS], W.label[tr_i])
        pred[te_i] = c.predict(W.loc[te_i, CLS_COLS])
    acc, f1 = accuracy_score(W.label, pred), f1_score(W.label, pred, average='macro')
    print(f'   دقة على كباين جديدة: {acc:.1%} | Macro-F1: {f1:.2f}')
    cm = confusion_matrix(W.label, pred, labels=[0, 1, 2, 3])
    clf = lgb.LGBMClassifier(**clf_params).fit(W[CLS_COLS], W.label)
    imp = pd.Series(clf.booster_.feature_importance('gain'), CLS_COLS).sort_values(ascending=False)
    imp = (imp / imp.sum()).round(3)

    # ---- النموذج النهائي: نتدرب على السنة كاملة ونتنبأ بـ 12 شهر قدام
    print(f'\n[نهائي] تدريب على 2026 كاملة والتنبؤ بأول {HORIZON} شهور من 2027')
    fc_full = fit_forecaster(H)
    F = future_frame(cabs_types, '2027-01-01', HORIZON); F['q'] = fc_full(F)
    pred_peak = F.groupby('cab').q.max()

    f = add_cols(window_feats(H, meta, Mf))
    f['anomaly'], f['anomaly_score'] = anomaly(f)
    f['rule_label'] = weak_label(f)
    proba = clf.predict_proba(f[CLS_COLS])
    f['decision_code'] = proba.argmax(1); f['confidence'] = proba.max(1)
    f.loc[f.anomaly, 'decision_code'] = 3                     # كاشف الشذوذ له الكلمة الأخيرة
    f['pred_peak_next'] = f.cab.map(pred_peak)
    f['recommended_kw'] = np.minimum(f.reserved_kw, SAFETY * f.pred_peak_next * f.spike_factor)
    f.loc[f.decision_code.isin([0, 3]), 'recommended_kw'] = f.reserved_kw   # ما نخفض المشكلة أو اللي ما ينفع
    f['freed_kw'] = f.reserved_kw - f.recommended_kw
    f['decision'] = f.decision_code.map(LABELS)
    f = f.merge(bt[['exceed']].rename(columns={'exceed': 'backtest_exceed'}), left_on='cab', right_index=True)

    print(f'   كباين شاذة: {", ".join(f[f.anomaly].cab)}')
    print(f.groupby('decision').cab.count().to_string())
    tot_res, tot_free = f.reserved_kw.sum(), f.freed_kw.sum()
    print(f'   المحجوز: {tot_res:.1f} kW | المحرر: {tot_free:.1f} kW ({tot_free / tot_res:.1%})')
    by_type = f.groupby('type').agg(cabinets=('cab', 'count'), reserved_kw=('reserved_kw', 'sum'),
                                    recommended_kw=('recommended_kw', 'sum'), freed_kw=('freed_kw', 'sum'))
    by_type['freed_pct'] = by_type.freed_kw / by_type.reserved_kw
    by_type['extra_cabinets_same_type'] = (by_type.freed_kw / f.groupby('type').reserved_kw.first()).astype(int)
    print(by_type.round(2).to_string())

    # ---- حفظ النتايج
    out = f[['cab', 'type', 'reserved_kw', 'mean', 'max', 'util', 'cv', 'spike_factor', 'min_max',
             'pred_peak_next', 'recommended_kw', 'freed_kw', 'anomaly', 'anomaly_score',
             'rule_label', 'decision', 'confidence', 'backtest_exceed']].copy()
    out['rule_label'] = out.rule_label.map(LABELS)
    metrics = pd.DataFrame({'المقياس': ['تغطية المتنبئ (هدف 99.5%)', 'كباين تجاوزت السعة في الاختبار',
                                        'دقة المصنّف على كباين جديدة', 'Macro-F1 للمصنّف',
                                        'إجمالي المحجوز kW', 'إجمالي المحرر kW', 'نسبة التحرير'],
                            'القيمة': [round(coverage, 4), int(bt.exceed.sum()), round(acc, 3), round(f1, 3),
                                       round(tot_res, 1), round(tot_free, 1), round(tot_free / tot_res, 3)]})
    cm_df = pd.DataFrame(cm, index=[f'فعلي: {LABELS[i]}' for i in range(4)],
                         columns=[f'متوقع: {LABELS[i]}' for i in range(4)])
    if save:
        with pd.ExcelWriter('results.xlsx') as xw:
            out.round(3).to_excel(xw, sheet_name='قرارات_الكباين', index=False)
            by_type.round(3).to_excel(xw, sheet_name='ملخص_حسب_النوع')
            metrics.to_excel(xw, sheet_name='دقة_الموديل', index=False)
            cm_df.to_excel(xw, sheet_name='مصفوفة_الالتباس')
            imp.rename('الأهمية').to_frame().to_excel(xw, sheet_name='أهمية_الميزات')
            bt.round(3).to_excel(xw, sheet_name='Backtest')
        print('\nتم الحفظ: results.xlsx')
    return dict(cabs=out, by_type=by_type, bt=bt, cm=cm_df, importance=imp, H=H, M=M,
                metrics=dict(coverage=coverage, exceed=int(bt.exceed.sum()), acc=acc, f1=f1,
                             reserved=tot_res, freed=tot_free,
                             min_margin=float(((bt.rec - bt.actual_inst) / bt.rec)[ok].min()),
                             peak_err=float(bt.peak_err.mean())))

if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else '.')
