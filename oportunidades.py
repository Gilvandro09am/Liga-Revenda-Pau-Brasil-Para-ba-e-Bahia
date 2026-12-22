"""Detalhes locais de visitas. Não alteram a classificação."""
from metas import pd


def filtros(b):
    return {
        'Marketplace': b['Cluster Primário'].eq('Marketplace'),
        'Task NAB': b.Categoria.str.contains('NAB', case=False, na=False) &
                    b['Cluster Primário'].str.contains('Desenvolvimento de Portfólio', case=False, na=False),
        'SKU/PDV': b['Cluster Secundário'].eq('SKU/PDV') &
                   b['Texto da Tarefa'].str.contains('SKUs distintos de (?:CERVEJA|NAB|MATCH|MARKETPLACE)', case=False, na=False)
    }


def numero(n):
    return f'{n:,.2f}'.rstrip('0').rstrip('.').translate(str.maketrans(',.','.,'))


def saldo(meta, real, dinheiro=False):
    if pd.isna(meta) or pd.isna(real):
        return '', None
    gap = max(0, round(float(meta)-float(real), 2))
    if dinheiro:
        valor = lambda x: 'R$ ' + f'{x:,.2f}'.translate(str.maketrans(',.','.,'))
        return f'Gap {valor(gap)} · Meta {valor(meta)} · Real {valor(real)}', None
    return f'Falta{"m" if gap != 1 else ""} {numero(gap)} · Solicitado {numero(meta)} · Comprado {numero(real)}', gap


def mix(r, produtos):
    # Colunas numeradas a partir de 1. LN inclui Zero e RGB inclui as três embalagens.
    grupos = [(14,'LN Zero',34,36), (13,'LN',27,36), (12,'600 ml',20,26),
              (15,'Litrinho',46,51), (16,'Inteira',37,45), (17,'Litro',52,57),
              (18,'RGB',37,57)]
    faltas = {}
    detalhes = []
    for col, nome, inicio, fim in grupos:
        meta = r[f'Column{col}']
        if pd.isna(meta):
            continue
        itens = [(produtos[i-1],r[f'Column{i}']) for i in range(inicio,fim+1)]
        real = sum(int(v) for _,v in itens if pd.notna(v))
        gap = int(meta)-real
        if gap <= 0:
            continue
        faltas[nome] = gap
        opcoes = [sku for sku,v in itens if pd.notna(v) and v==0 and not sku.startswith('OUTROS')]
        detalhes.append(f'{nome} {real}/{int(meta)} · Opções: '+(', '.join(opcoes) or 'conferir mix'))
    total = (faltas.get('600 ml',0) + max(faltas.get('LN',0),faltas.get('LN Zero',0))
             + max(faltas.get('RGB',0), sum(faltas.get(k,0) for k in ('Inteira','Litrinho','Litro'))))
    if not total:
        return '', None
    return ('Falta 1 SKU' if total==1 else f'Faltam {total} SKUs')+' · '+' | '.join(detalhes), total


def construir(setores, clientes, bees, filtros_bees, giro, cooler, aderencia, score, portfolio):
    cadastro = clientes.set_index('idPDV')
    agenda = {str(r['sector']): {} for r in setores.values()}
    permitidos = {k:{i['name'] for i in r['items']} for k,r in setores.items()}

    def incluir(k, codigo, indicador, tarefa, dia='', nome='', visita='', historico=False, detalhe='', gap=None):
        if indicador not in permitidos.get(k, ()) or pd.isna(codigo):
            return
        codigo = str(int(codigo))
        chave = k.split('_')[0]+'_'+codigo
        pdvs = agenda[str(setores[k]['sector'])]
        if codigo not in pdvs:
            cliente = cadastro.loc[chave] if chave in cadastro.index else {}
            if cliente.get('idSetor') != k:
                cliente = {}
            def texto(x):
                return '' if pd.isna(x) else str(x).strip()
            pdvs[codigo] = dict(nome=texto(cliente.get('nome')) or texto(nome) or 'Nome indisponível',
                                proxima=texto(cliente.get('proxima')), rota=texto(cliente.get('rota')) or texto(visita),
                                tarefas=[])
        pdvs[codigo]['tarefas'].append([indicador, tarefa, dia, bool(historico), detalhe, gap])

    for nome, mascara in filtros_bees.items():
        base = bees[mascara & bees.idSetor.isin(setores)].copy()
        base['texto'] = base['Texto da Tarefa'].fillna(nome).str.strip()
        # Uma ocorrência concluída depois da visita retira a sugestão da próxima rota.
        fechada = base.Completa.gt(0) | base.Validada.gt(0)
        ultima = base['Data Visita'].where(fechada).groupby([base.idPdv,base.texto]).transform('max')
        base['historico'] = base['Data Visita'].le(ultima)
        aberto = base[base.Validada.eq(0) & base.Completa.eq(0) & base['Effectiveness Result'].eq('OPEN')].copy()
        aberto['dia'] = pd.to_datetime(aberto['Data Visita'],errors='coerce').dt.strftime('%Y-%m-%d').fillna('')
        for k,pdv,tarefa,dia,h,meta,real in aberto[['idSetor','Pdv','texto','dia','historico','QTD Solicitada','QTD Já Comprada']].itertuples(index=False,name=None):
            detalhe,gap = saldo(meta,real)
            incluir(k,pdv,nome,tarefa,dia,historico=h,detalhe=detalhe,gap=gap)

    for _,r in giro[giro.Categoria.isin(['SOPI','VISA']) & giro['Quantidade de Giro OK'].eq(0)].iterrows():
        incluir(r.idSetor,r.PDV,'Giro','Giro pendente · '+str(r.Categoria),nome=r['Razão'],visita=r['Frequência visita'])
    for _,r in cooler[cooler['SKU >= 10'].eq(0)].iterrows():
        qtd=r['Quantidade SKUs']
        detalhe=f'{int(qtd)} de 10 SKUs' if pd.notna(qtd) else 'Conferir 10 SKUs'
        incluir(r.idSetor,r.PDV,'SKU Cooler',detalhe,nome=r['Razão'],visita=r['Frequência visita'])
    for _,r in aderencia[aderencia['PDV Aderido e Executado'].str.lower().eq('não')].iterrows():
        falta=[rotulo for campo,rotulo in [('PDV Aderido','adesão'),('PDV Executado','execução')]
               if str(r[campo]).lower()=='não']
        incluir(r.idSetor,r.PDV,'Aderência','Verificar '+(' e '.join(falta) or 'política comercial'),
                nome=r['Nome PDV'],visita=r['Frequência Visita'])
    for _,r in score[score['TASK FAT'].eq(0) & score['POSSUI TASK'].eq('S')].iterrows():
        detalhe,_ = saldo(r['META TASK'],r['REAL TASK'],True)
        incluir(r.idSetor,str(r['CHAVE PDV']).split('_')[-1],'Score 5 TT','Task de faturamento pendente',
                nome=r['NOME PDV'],visita=r.VISITA,detalhe=detalhe or 'Conferir meta e real')
    for _,r in portfolio[portfolio.Column11.eq(0)].iterrows():
        detalhe,gap = mix(r,portfolio.attrs['produtos'])
        incluir(r.idSetor,str(r.Column7).split('_')[-1],'Score 5 TT','Portfólio ideal pendente',
                nome=r.Column9,visita=r.Column10,detalhe=detalhe,gap=gap)
    return agenda
