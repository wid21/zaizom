import openpyxl, glob, pandas as pd, numpy as np
FILES = {'Enterprise':'*Group1*','Private Cloud':'*Group2*','AI / GPU':'*Group3*','Active-Active':'*Group4*'}
def load(datadir):
    hourly, minute, meta = [], [], []
    for typ, pat in FILES.items():
        f = glob.glob(f'{datadir}/{pat}.xlsx')[0]
        wb = openpyxl.load_workbook(f, read_only=True, data_only=True)
        ws = wb['سجل_السنة_لكل_كبينة_8760']; rows = list(ws.iter_rows(values_only=True))
        hdr = rows[2]; cabs = [c for c in hdr if str(c).startswith('CAB')]; ci = [hdr.index(c) for c in cabs]
        ts = pd.to_datetime([r[1] for r in rows[3:] if r[0] is not None])
        data = np.array([[r[i] for i in ci] for r in rows[3:] if r[0] is not None], float)
        for j,c in enumerate(cabs): hourly.append(pd.DataFrame({'ts':ts,'cab':c,'type':typ,'kw':data[:,j]}))
        ws = wb['قراءات_بالدقيقة_لكل_كبينة']; rows = list(ws.iter_rows(values_only=True))
        hdr = rows[2]; ci = [hdr.index(c) for c in cabs]
        m = np.array([[r[i] for i in ci] for r in rows[3:] if r[0] is not None], float)
        for j,c in enumerate(cabs): minute.append(pd.DataFrame({'minute':np.arange(len(m)),'cab':c,'kw':m[:,j]}))
        ws = wb['ملخص_الكباين_واللوحة']; rows = list(ws.iter_rows(values_only=True))
        h = list(rows[7]); res_i = h.index('المحجوز (kW)')
        for r in rows[8:]:
            if r[0] and str(r[0]).startswith('CAB'):
                meta.append({'cab':r[0],'type':typ,'reserved_kw':float(r[res_i])})
    return pd.concat(hourly), pd.concat(minute), pd.DataFrame(meta)
if __name__=='__main__':
    import sys
    H,M,meta = load(sys.argv[1]); H.to_parquet('hourly.parquet'); M.to_parquet('minute.parquet'); meta.to_csv('meta.csv',index=False)
    print(H.shape, M.shape, meta.shape); print(meta.groupby('type').reserved_kw.first())
    s = H.groupby(['type','cab']).kw.agg(['mean','std','max']).join(M.groupby('cab').kw.agg(mmax='max',mmean='mean'),on='cab')
    print(s.round(2).to_string())
