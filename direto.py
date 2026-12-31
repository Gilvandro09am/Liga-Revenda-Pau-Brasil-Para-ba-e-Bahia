import sys,json,datetime,pathlib,os
sys.path.insert(0,'.tools')
from bases import tabela as table, versao, MES, compras_cooler, vendas_mes, loja_planificador, tasks_compra
version,stamp=versao()
targets=table('fMetas')
assert set(targets.idData.astype(str))=={MES},'Confira o mês das metas'
targets=targets.groupby('idSetor').sum(numeric_only=True)
def total(df,col):
    return df.groupby('idSetor')[col].sum()
def count(df):
    return df.groupby('idSetor').size()
b=table('fBeesForce')
import oportunidades
import guarabira
import volumes
clientes=table('dClientes')
portfolio=table('fPortifolioIdeal')
selecao=oportunidades.filtros(b)
b['idSetor']=b.idPdv.map(clientes.set_index('idPDV').idSetor)

# Volumes, coberturas e distribuições direto da 03.02.37 (sem planilha manual).
# Como no BI, o setor é o do cadastro do cliente; sem cadastro, fica o setor da nota.
vendas=vendas_mes().copy()
vendas['setor']=vendas.pdv.map(clientes.set_index('idPDV').idSetor).fillna(vendas.setor)
vendas=vendas.groupby(['setor','pdv','Produto'],as_index=False).agg({'Descrição':'first','qtde':'sum'})
vv=volumes.preparar(vendas)
g=table('fGiro')
compra=tasks_compra()
a=table('fAderencia').dropna(subset=['PDV Aderido e Executado'])
s=table('fScoreIndependente')
f=table('Fscore')
c=table('fSkuPdvColler')
vis=table('fVendendoComBees')
visits=total(vis,'Visitas Efetivas')
bonus=(total(vis,'Aba Presentinho')/visits).clip(upper=1).fillna(0)
metrics={
# Tasks de compra validadas: planilha fBeesForcePauBrasilTasksDeCompra (metas continuam da fMetas).
'Marketplace':('TASK MARKETPLACE',compra['mkt']),
'Task NAB':('TASK NAB',compra['nab']),
'SKU/PDV':('sku/pdv cerveja',compra['sku']),
'Score 5 TT':('TASK FAT|FSCORE FATURAMENTO',total(portfolio,'Column11').add(count(f[f['TASK FAT']==1]),fill_value=0)),
'NAB Zero':('VOL NAB ZERO',volumes.realizado(vv,volumes.LIGAS['NAB Zero'])),
'Volume RGB':('VOL RGB',volumes.realizado(vv,volumes.LIGAS['Volume RGB'])),
'Pure Gold':('AMBEV TRI',volumes.realizado(vv,volumes.LIGAS['Pure Gold'])),
'Pure Gold OW':('AMBEV TRI',volumes.realizado(vv,volumes.LIGAS['Pure Gold OW'])),
'Oferta de pontos':('DESAFIO COMPLETO',total(table('fOfertaDePontos'),'ofertas completas')),
'Giro':('DESAFIO CAMPANHA',total(g[g.Categoria.isin(['SOPI','VISA'])],'Quantidade de Giro OK')),
'Loja Ideal':('LOJA IDEAL',total(table('fLojaIdeal'),'Nº Lojas Ideal')),
'Score independente':('FSCORE CUPONS',s[s['Pontos Total']>=100].groupby('idSetor')['UNB PDV'].nunique()),
'Aderência':('Tasks Faixas',a['PDV Aderido e Executado'].str.lower().eq('sim').groupby(a.idSetor).mean()),
'SKU Cooler':('sku foco',count(c[c['SKU >= 10']>=1]))}
rules={'Patos':{2:20,3:10,0:15,8:10,6:15,12:10,5:10,4:15,13:15},
'Sousa':{0:10,3:10,8:10,2:15,1:10,4:15,9:15,6:15},
'Segmentado':{4:15,8:10,1:15,10:25,11:20,7:15}}
setores={}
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
    elif league=='Sousa':
        # Desempate de Sousa e Itaporanga: %Aderência à política comercial (PDF da liga).
        _,actual,target=measure(list(metrics).index('Aderência'))
    if not str(r.Vendedor).strip() or any(x['goal']<=0 for x in items):
        raise ValueError(f'Confira vendedor e metas do setor {r.Setor}')
    groups[league].append(dict(name=str(r.Vendedor).strip(),sector=int(r.Setor),items=items,points=points,score=float(points+(actual/target if target else 0))))
    setores[key]=groups[league][-1]
guarabira_ligas,guarabira_data=guarabira.construir(b,f,portfolio,table('fLojaIdeal'),vv,compra)
for league,rows in guarabira_ligas.items():
    groups[league]=rows
    for r in rows:
        setores[r.pop('idSetor')]=r
grupos_setor={k:{i['name']:mapa[i['name']] for i in r['items'] if i['name'] in mapa}
             for k,r in setores.items() for mapa in [volumes.GUARABIRA if k.startswith(f'{guarabira.REVENDA}_') else volumes.LIGAS]}
tarefas_vendas,sugestoes=volumes.oportunidades(vv,{k:m for k,m in grupos_setor.items() if m})
agenda=oportunidades.construir(setores,clientes,b,selecao,g,c,a,f,portfolio,compras_cooler(c),tarefas_vendas,loja_planificador())
mix={str(setores[k]['sector']):m for k,m in sugestoes.items()}
for league,rows in groups.items():
    rows.sort(key=lambda x:-x['score'])
    ranks={}
    for i,r in enumerate(rows):
        r['rank']=ranks.setdefault(r['score'],len(ranks)+1 if league=='Patos' else i+1)
    print(league,len(rows),[r['points'] for r in rows],sum(x['goal']<=0 for r in rows for x in r['items']))
if versao()[0]!=version:
    raise ValueError("Bases alteradas durante a leitura")
data=dict(version=version,date=datetime.datetime.fromtimestamp(stamp).strftime('%d/%m/%Y às %H:%M'),groups=groups,agenda=agenda,mix=mix,guarabira=dict(pdf=guarabira_data))

destino=pathlib.Path('dados.js')
referencia=pathlib.Path(sys.argv[2]) if len(sys.argv)==3 and sys.argv[1]=='--conferir' else destino
anterior=json.loads(referencia.read_bytes().split(b'=',1)[1])['groups'] if referencia.exists() else None
for liga,rows in groups.items():
    if len(rows)!={'Patos':15,'Sousa':17,'Segmentado':11,'Guarabira ON':14,'Guarabira OFF':3}[liga]:
        raise ValueError(f'Confira participantes em {liga}')
    if anterior and liga in anterior and sorted(r['sector'] for r in rows)!=sorted(r['sector'] for r in anterior[liga]):
        raise ValueError(f'Setores divergentes em {liga}')
conteudo='window.liga='+json.dumps(data,allow_nan=False,separators=(',',':'))
if '--conferir' in sys.argv:
    pathlib.Path('.tools/previa.js').write_text(conteudo,encoding='utf8')
    if anterior!=groups:
        raise ValueError('A prévia diverge da referência')
    print('Classificações e indicadores idênticos')
else:
    pasta=pathlib.Path('historico')/MES
    pasta.mkdir(parents=True,exist_ok=True)
    if destino.exists():
        (pasta/f'{destino.stat().st_mtime_ns}.js').write_bytes(destino.read_bytes())
    pathlib.Path('dados.tmp').write_text(conteudo,encoding='utf8')
    os.replace('dados.tmp',destino)

