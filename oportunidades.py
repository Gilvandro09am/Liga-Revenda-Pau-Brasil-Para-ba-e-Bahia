"""Detalhes locais de visitas. Não alteram a classificação."""
from metas import pd


def sku_pdv(b):
    texto = b['Texto da Tarefa'].str.replace(r'\s+', ' ', regex=True).str.strip()
    return b['Cluster Secundário'].eq('SKU/PDV') & texto.str.contains(
        r'\bSKUs distintos de (?:MARKETPLACE|(?:MATCH|CERVEJA|NAB) no mês)[.!]?$',
        case=False, na=False)


def filtros(b):
    return {
        'Marketplace': b['Cluster Primário'].eq('Marketplace'),
        'Task NAB': b.Categoria.str.contains('NAB', case=False, na=False) &
                    b['Cluster Primário'].str.contains('Desenvolvimento de Portfólio', case=False, na=False),
        'SKU/PDV': sku_pdv(b),
        # Indicadores da liga de Guarabira, com as fórmulas do PBIX da liga.
        'Task de Cerveja': portfolio_dp(b) & b.Categoria.str.contains('beer', case=False, na=False),
        'Task de Match': portfolio_dp(b) & b.Categoria.str.contains('match', case=False, na=False),
        'Task de LN': b['Texto da Tarefa'].str.contains(r'\bLN\b|LONG ?NECK', case=False, na=False)
    }


def portfolio_dp(b):
    return b['Cluster Primário'].str.contains('Desenvolvimento de Portfólio', case=False, na=False)


def numero(n):
    return f'{n:,.2f}'.rstrip('0').rstrip('.').translate(str.maketrans(',.','.,'))


def reais(x):
    return 'R$ ' + f'{float(x):,.2f}'.translate(str.maketrans(',.','.,'))


def faturamento(meta, real):
    # Meta, real e o que falta para fechar a task de faturamento do PDV.
    if pd.isna(meta) or pd.isna(real):
        return 'Conferir meta e real', None
    gap = max(0, round(float(meta)-float(real), 2))
    return (f'Falta {reais(gap)} para fechar',
            dict(tipo='valores', itens=[['Meta', reais(meta)], ['Real', reais(real)], ['Falta', reais(gap)]]))


def saldo(meta, real):
    if pd.isna(meta) or pd.isna(real):
        return '', None
    gap = max(0, round(float(meta)-float(real), 2))
    return f'Falta{"m" if gap != 1 else ""} {numero(gap)} · Solicitado {numero(meta)} · Comprado {numero(real)}', gap


def mix(r, produtos):
    # Colunas numeradas a partir de 1. LN inclui Zero e RGB inclui as três embalagens.
    grupos = [(14,'LN Zero',34,36), (13,'LN',27,36), (12,'600 ml',20,26),
              (15,'Litrinho',46,51), (16,'Inteira',37,45), (17,'Litro',52,57),
              (18,'RGB',37,57)]
    # Por cesta: meta, SKUs marcados como comprados e opções ainda sem compra.
    faltas = {}
    cestas = []
    for col, nome, inicio, fim in grupos:
        meta = r[f'Column{col}']
        if pd.isna(meta):
            continue
        itens = [(produtos[i-1],r[f'Column{i}']) for i in range(inicio,fim+1)]
        real = sum(int(v) for _,v in itens if pd.notna(v))
        gap = max(0, int(meta)-real)
        if gap:
            faltas[nome] = gap
        comprados = [sku for sku,v in itens if pd.notna(v) and v>0]
        opcoes = [sku for sku,v in itens if pd.notna(v) and v==0 and not sku.startswith('OUTROS')] if gap else []
        cestas.append([nome, int(meta), real, gap, comprados, opcoes])
    total = (faltas.get('600 ml',0) + max(faltas.get('LN',0),faltas.get('LN Zero',0))
             + max(faltas.get('RGB',0), sum(faltas.get(k,0) for k in ('Inteira','Litrinho','Litro'))))
    if not total:
        return '', None, None
    cestas.sort(key=lambda c: (c[3]==0, c[3]))
    return ('Falta 1 SKU' if total==1 else f'Faltam {total} SKUs'), total, dict(tipo='cestas', itens=cestas)


def reais(v):
    return 'R$ '+f'{v:,.2f}'.replace(',','X').replace('.',',').replace('X','.')


def construir(setores, clientes, bees, filtros_bees, giro, cooler, aderencia, score, portfolio, compras, vendas=()):
    cadastro = clientes.set_index('idPDV')
    agenda = {str(r['sector']): {} for r in setores.values()}
    permitidos = {k:{i['name'] for i in r['items']} for k,r in setores.items()}

    def incluir(k, codigo, indicador, tarefa, dia='', nome='', visita='', historico=False, detalhe='', gap=None, extra=None):
        # Um indicador pode ter outro nome em cada liga, ex.: Score 5 TT ou Faturamento Score 5.
        opcoes = [indicador] if isinstance(indicador, str) else indicador
        indicador = next((i for i in opcoes if i in permitidos.get(k, ())), None)
        if indicador is None or pd.isna(codigo):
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
        pdvs[codigo]['tarefas'].append([indicador, tarefa, dia, bool(historico), detalhe, gap, extra])

    for nome, mascara in filtros_bees.items():
        # Só os setores que têm o indicador na liga. Evita percorrer tarefas de outras revendas.
        alvo = [k for k, nomes in permitidos.items() if nome in nomes]
        base = bees[mascara & bees.idSetor.isin(alvo)].copy()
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

    # Giro SOPI: cada equipamento pede R$ 2.000 de faturamento no mês; cada faixa batida conta 1 giro.
    for _,r in giro[giro.Categoria.isin(['SOPI','VISA'])].iterrows():
        equip=int(r.Equipamentos) if pd.notna(r.Equipamentos) else 0
        ok=int(r['Quantidade de Giro OK']) if pd.notna(r['Quantidade de Giro OK']) else 0
        esperado=float(r['Faturamento Esperado'] or 0); fat=float(r['Faturamento PDV']) if pd.notna(r['Faturamento PDV']) else 0.0
        if equip<=0 or ok>=equip or fat>=esperado:
            continue
        faixa=esperado/equip
        proximo=round(faixa*(ok+1)-max(fat,0),2)
        total_falta=round(esperado-fat,2)
        detalhe=f'Falta {reais(proximo)} para o próximo giro'
        tarefa=f'Giro {ok} de {equip} · faturar {reais(esperado)} no mês ({reais(faixa)} por equipamento)'
        itens=[['Equipamentos',str(equip)],['Giros OK',f'{ok} de {equip}'],['Faturamento esperado',reais(esperado)],
               ['Faturamento PDV',reais(fat)],['Falta',reais(total_falta)]]
        incluir(r.idSetor,r.PDV,'Giro',tarefa,nome=r['Razão'],visita=r['Frequência visita'],
                detalhe=detalhe,gap=proximo,extra={'tipo':'valores','itens':itens})
    for _,r in cooler[cooler['SKU >= 10'].eq(0)].iterrows():
        qtd=r['Quantidade SKUs']
        progresso=f'{int(qtd)} de 10 SKUs' if pd.notna(qtd) else 'Conferir 10 SKUs'
        falta=max(0,10-int(qtd)) if pd.notna(qtd) else None
        detalhe=('Falta 1 SKU' if falta==1 else f'Faltam {falta} SKUs') if falta is not None else 'Saldo indisponível'
        produtos=compras.get(r.idSetor.split('_')[0]+'_'+str(int(r.PDV)),{})
        lista=[f'{nome} ({cod})' for cod,nome in sorted(produtos.items(),key=lambda par:par[1])]
        incluir(r.idSetor,r.PDV,'SKU Cooler',progresso,nome=r['Razão'],visita=r['Frequência visita'],
                detalhe=detalhe,gap=falta,extra=dict(tipo='lista',titulo='Cervejas compradas no mês · 03.02.37',itens=lista))
    for _,r in aderencia[aderencia['PDV Aderido e Executado'].str.lower().eq('não')].iterrows():
        falta=[rotulo for campo,rotulo in [('PDV Aderido','adesão'),('PDV Executado','execução')]
               if str(r[campo]).lower()=='não']
        prioritaria = (str(r['PDV Aderido']).strip().lower()=='sim' and
                       str(r['PDV Executado']).strip().lower()=='não')
        incluir(r.idSetor,r.PDV,'Aderência','Aderido: Sim · Executado: Não' if prioritaria else 'Verificar '+(' e '.join(falta) or 'política comercial'),
                nome=r['Nome PDV'],visita=r['Frequência Visita'])
    for _,r in score[score['TASK FAT'].eq(0) & score['POSSUI TASK'].eq('S')].iterrows():
        detalhe,extra = faturamento(r['META TASK'],r['REAL TASK'])
        incluir(r.idSetor,str(r['CHAVE PDV']).split('_')[-1],('Score 5 TT','Faturamento Score 5'),'Task de faturamento pendente',
                nome=r['NOME PDV'],visita=r.VISITA,detalhe=detalhe,extra=extra)
    for _,r in portfolio[portfolio.Column11.eq(0)].iterrows():
        detalhe,gap,extra = mix(r,portfolio.attrs['produtos'])
        incluir(r.idSetor,str(r.Column7).split('_')[-1],('Score 5 TT','Portfólio Ideal'),'Portfólio ideal pendente',
                nome=r.Column9,visita=r.Column10,detalhe=detalhe,gap=gap,extra=extra)
    # Volumes, coberturas e distribuições da 03.02.37: PDVs positivados sem cobertura ou com SKUs faltando.
    for k, pdv, indicador, tarefa, detalhe, gap, extra in vendas:
        incluir(k, pdv, indicador, tarefa, detalhe=detalhe, gap=gap, extra=extra)
    return agenda
