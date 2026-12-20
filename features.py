import pandas as pd, numpy as np
# جدول المرجع من ملف الفكرة: (الاستهلاك الطبيعي، الاستهلاك الأقصى) كنسبة من المحجوز
REF = {'Enterprise':(0.25,0.65),'Active-Active':(0.30,0.85),'Private Cloud':(0.50,0.85),'AI / GPU':(0.65,0.85)}
def minute_feats(M):
    out = []
    for cab, g in M.groupby('cab'):
        k = g.sort_values('minute').kw.values
        roll = pd.Series(k).rolling(60).mean().max()
        out.append({'cab':cab,'min_max':k.max(),'min_mean':k.mean(),
                    'spike_factor':k.max()/roll,             # لحظي ÷ أعلى متوسط ساعة
                    'min_cv':k.std()/k.mean(),
                    'spike_count':int((np.diff(k) > 0.15*k.mean()).sum())})  # قفزات مفاجئة خلال دقيقة
    return pd.DataFrame(out)
def window_feats(H, meta, Mf):
    """ميزات لكل كبينة في فترة زمنية معينة"""
    g = H.groupby('cab').kw
    f = pd.DataFrame({'mean':g.mean(),'std':g.std(),'p95':g.quantile(.95),'p99':g.quantile(.99),'max':g.max()}).reset_index()
    f = f.merge(meta,on='cab').merge(Mf,on='cab')
    f['util'] = f['mean']/f.reserved_kw
    f['cv'] = f['std']/f['mean']
    f['peak_ratio'] = f['max']/f['mean']
    f['inst_peak_util'] = f.min_max/f.reserved_kw
    f['ref_normal'] = f.type.map(lambda t: REF[t][0]); f['ref_max'] = f.type.map(lambda t: REF[t][1])
    f['util_vs_ref'] = f.util/f.ref_normal
    return f
