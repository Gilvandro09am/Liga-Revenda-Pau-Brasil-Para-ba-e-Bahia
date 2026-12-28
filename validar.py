import servidor as s
from http.client import HTTPConnection
from oportunidades import sku_pdv, pd

categorias = ['MARKETPLACE', 'MATCH no mês', 'CERVEJA no mês', 'NAB no mês',
              'CERVEJA LEVES no mês', 'CERVEJA MULTIPACK no mês', 'CERVEJA LITRINHO no mês']
amostra = pd.DataFrame({'Cluster Secundário':'SKU/PDV',
                       'Texto da Tarefa':['Comprar 3 SKUs distintos de '+x+'.' for x in categorias]})
assert sku_pdv(amostra).tolist()==[True]*4+[False]*3

from bases import cervejas
nomes_cerveja = cervejas().values()
assert not any(n.startswith(('BEATS RED MIX','MIKES HARD','GUARANA','PEPSI','H2OH')) for n in nomes_cerveja)

server=s.ThreadingHTTPServer(('127.0.0.1',0),s.Handler)
s.threading.Thread(target=server.serve_forever,daemon=True).start()
for route,status in [('/',200),('/dados.js',200),('/versao',200),('/img/pau-brasil.png',200),('/temporada.pbix',404),('/config_local.py',404)]:
    conn=HTTPConnection(*server.server_address)
    conn.request('GET',route)
    res=conn.getresponse()
    assert res.status==status
    content=res.read()
    if route=='/dados.js':
        dados=s.json.loads(content.split(b'=',1)[1])
        groups=dados['groups']
        agenda=dados['agenda']
        assert len(agenda)==sum(map(len,groups.values()))
        esperado={'Patos':(15,120),'Sousa':(17,100),'Segmentado':(11,100),'Guarabira ON':(14,115),'Guarabira OFF':(3,115)}
        assert set(groups)==set(esperado)
        for liga,rows in groups.items():
            n,total=esperado[liga]
            assert len(rows)==n
            for r in rows:
                indicadores={i['name'] for i in r['items']}
                for codigo,cliente in agenda[str(r['sector'])].items():
                    assert codigo.isdigit() and cliente['nome'] and cliente['tarefas']
                    for nome,texto,dia,historico,detalhe,gap,extra in cliente['tarefas']:
                        assert len(str(r['sector']))==3
                        assert isinstance(detalhe,str) and (gap is None or gap >= 0)
                        assert nome in indicadores and texto and isinstance(historico,bool)
                        assert extra is None or extra['tipo'] in ('valores','cestas','lista')
                        if nome=='SKU Cooler':
                            assert extra['tipo']=='lista' and all(isinstance(x,str) for x in extra['itens'])
                            if gap is not None:
                                assert gap==max(0,10-int(texto.split()[0]))
                        if texto=='Task de faturamento pendente' and extra:
                            assert [x[0] for x in extra['itens']]==['Meta','Real','Falta']
                        if texto=='Portfólio ideal pendente' and extra:
                            for cesta,meta,real,falta,comprados,opcoes in extra['itens']:
                                assert falta==max(0,meta-real) and (falta or not opcoes)
                                assert real>=len(comprados)
                        if nome=='SKU/PDV':
                            assert not any(x in texto.upper() for x in ('LEVES','MULTIPACK','LITRINHO'))
                        if dia:
                            from datetime import date
                            date.fromisoformat(dia)
                assert sum(i['w'] for i in r['items'])==total
                assert sum(i['w'] for i in r['items'] if i['value']>=i['goal']>0)==r['points']
                assert r['rank']==1+len(set(x['score'] for x in rows if x['score']>r['score'])) if liga=='Patos' else r['rank']==1+sum(x['score']>r['score'] for x in rows)
                if liga.startswith('Guarabira'):
                    assert all(i.get('src') in (None,'PDF') for i in r['items'])
server.shutdown()
print('OK')
