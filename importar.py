import sys,json,datetime,pathlib,os
sys.path.insert(0,'.tools')
from pbixray import PBIXRay
import pandas as pd
source=pathlib.Path(sys.argv[1] if len(sys.argv)>1 else 'temporada.pbix')
stamp=source.stat().st_mtime
table=PBIXRay(str(source)).get_table
targets=table('fMetas')
assert set(targets.idData.astype(str))=={'202612'},'Confira o mês das metas'
targets=targets.groupby('idSetor').sum(numeric_only=True)
def total(df,col):
    return df.groupby('idSetor')[col].sum()
def count(df):
    return df.groupby('idSetor').size()
b=table('fBeesForce')
b['idSetor']=b.idPdv.map(table('dClientes').set_index('idPDV').idSetor)
valid=b[b.Validada>0]
v=table('fVolumesNabZero')
g=table('fGiro')
p=table('fCoberturaPureGold')
a=table('fAderencia').dropna(subset=['PDV Aderido e Executado'])
s=table('fScoreIndependente')
f=table('Fscore')
c=table('fSkuPdvColler')
vis=table('fVendendoComBees')
visits=total(vis,'Visitas Efetivas')
bonus=(total(vis,'Aba Presentinho')/visits).clip(upper=1).fillna(0)
metrics={
'Marketplace':('TASK MARKETPLACE',count(valid[valid['Cluster Primário']=='Marketplace'])),
'Task NAB':('TASK NAB',count(valid[valid.Categoria.str.contains('NAB',case=False,na=False)&valid['Cluster Primário'].str.contains('Desenvolvimento de Portfólio',case=False,na=False)])),
'SKU/PDV':('sku/pdv cerveja',total(b[(b['Cluster Secundário']=='SKU/PDV')&b['Texto da Tarefa'].str.contains('SKUs distintos de (?:CERVEJA|NAB|MATCH|MARKETPLACE)',case=False,na=False)],'Validada')),
'Score 5 TT':('TASK FAT|FSCORE FATURAMENTO',total(table('fPortifolioIdeal'),'Column11').add(count(f[f['TASK FAT']==1]),fill_value=0)),
'NAB Zero':('VOL NAB ZERO',total(v,'Volume TT NAB ZERO')),
'Volume RGB':('VOL RGB',total(v,'Volume TT RGB')),
'Pure Gold':('AMBEV TRI',total(p,'COB STE PG E COR 600')),
'Pure Gold OW':('AMBEV TRI',total(p,'Cob STE PG 600 OW')),
'Oferta de pontos':('DESAFIO COMPLETO',total(table('fOfertaDePontos'),'ofertas completas')),
'Giro':('DESAFIO CAMPANHA',total(g[g.Categoria.isin(['SOPI','VISA'])],'Quantidade de Giro OK')),
'Loja Ideal':('LOJA IDEAL',total(table('fLojaIdeal'),'Nº Lojas Ideal')),
'Score independente':('FSCORE CUPONS',s[s['Pontos Total']>=100].groupby('idSetor')['UNB PDV'].nunique()),
'Aderência':('Tasks Faixas',a['PDV Aderido e Executado'].str.lower().eq('sim').groupby(a.idSetor).mean()),
'SKU Cooler':('sku foco',count(c[c['SKU >= 10']>=1]))}
rules={'Patos':{2:20,3:10,0:15,8:10,6:15,12:10,5:10,4:15,13:15},
'Sousa':{0:10,3:10,8:10,2:15,1:10,4:15,9:15,6:15},
'Segmentado':{4:15,8:10,1:15,10:25,11:20,7:15}}
groups={k:[] for k in rules}
for r in table('dSetores').dropna(subset=['GV','Setor']).itertuples():
    if r.GV in (4,5): league='Patos'
    elif r.GV in (2,3): league='Sousa'
    elif r.GV in (1,9) and r.Setor in [107,108,109,111,112,113,114,115,116,117,202]: league='Segmentado'
    else: continue
    key=r.idSetor
    row=targets.loc[key].fillna(0)
    items=[]
    def measure(i):
        name=list(metrics)[i]
        cols,series=metrics[name]
        return name,float(series.get(key,0)),float(sum(row[col] for col in cols.split('|')))
    for i,w in rules[league].items():
        name,value,goal=measure(i)
        items.append(dict(name=name,value=value,goal=goal,w=w,won=goal>0 and value>=goal))
    points=sum(x['w'] for x in items if x['won'])
    _,actual,target=measure(0)
    if league=='Patos':
        actual,target=bonus.get(key,0),row['tarefa digitalização']*1000
    groups[league].append(dict(name=str(r.Vendedor),sector=int(r.Setor),items=items,points=points,score=float(points+(actual/target if target else 0))))
for league,rows in groups.items():
    rows.sort(key=lambda x:-x['score'])
    ranks={}
    for i,r in enumerate(rows):
        r['rank']=ranks.setdefault(r['score'],len(ranks)+1 if league=='Patos' else i+1)
    print(league,len(rows),[r['points'] for r in rows],sum(x['goal']<=0 for r in rows for x in r['items']))
assert stamp==source.stat().st_mtime
data=dict(version=str(stamp),date=datetime.datetime.fromtimestamp(stamp).strftime('%d/%m/%Y às %H:%M'),groups=groups)
pathlib.Path('dados.tmp').write_text('window.liga='+json.dumps(data,allow_nan=False),encoding='utf8')
os.replace('dados.tmp','dados.js')


