"""Volumes, coberturas e distribuições calculados direto da 03.02.37.

Substituem as planilhas manuais (fVolumesPatosSume e fCoberturaVerdes), com as
regras do BI Volumes Pau Brasil:
- Volume: hectolitros, Qtde × Fator Hecto da 01.11, somados por cesta.
- Cobertura: PDVs distintos com compra na cesta, qualquer quantidade.
- Distribuição: pares PDV × SKU distintos na cesta. Stella PG 600 One Way e
  Stella PG 600 no mesmo PDV contam 2.
Mês pela emissão, operações 1, 2 e 60 sem cancelamento; setor do cadastro do cliente.
"""
from io import BytesIO

from bases import CESTAS, PRODUTOS, numero_br, pd

# tipo: volume (hl) ou distribuicao (PDV × SKU). cestas: união; e: interseção; nome: filtro no nome do produto.
GRUPOS = {
    'rgb': dict(rotulo='Cerveja RGB', tipo='volume', cestas=['Cerveja RGB']),
    'nab_zero': dict(rotulo='Refri Zero', tipo='volume', cestas=['Refri Zero']),
    'pg_corona': dict(rotulo='Stella PG 600 e Corona 600', tipo='distribuicao',
                      cestas=['Stella PG 600', 'Corona Extra 600']),
    'pg_ow': dict(rotulo='Stella PG 600 One Way', tipo='distribuicao', cestas=['Stella PG 600'],
                  nome=r'ONE WAY|\bOW\b'),
    'tri_mp': dict(rotulo='Multipack de cerveja lata 350', tipo='distribuicao',
                   cestas=['Multipack Cerveja'], e=['Cerveja LT 350']),
    'ln': dict(rotulo='Long neck', tipo='distribuicao', cestas=['LN TT (Cerv+NAB)']),
}
# Indicador da liga -> grupo. Pure Gold OW das ligas Patos/Sousa/Segmentado repete a coluna
# "COB STE PG E COR 600" da planilha manual; em Guarabira OFF é só a Stella PG 600 One Way.
LIGAS = {'Volume RGB': 'rgb', 'NAB Zero': 'nab_zero', 'Pure Gold': 'pg_corona', 'Pure Gold OW': 'pg_corona'}
GUARABIRA = {'Pure Gold': 'pg_corona', 'Pure Gold OW': 'pg_ow', 'Tri Multipack': 'tri_mp', 'Distribuição LN': 'ln'}
# Sugestões de SKU por PDV. Long neck tem centenas de SKUs: só PDVs sem nenhum.
SUGESTOES = 6


def codigos(arquivo=CESTAS):
    """{grupo: {código: nome do produto}} pela Cesta de Produtos."""
    df = pd.read_excel(BytesIO(arquivo.read_bytes()), engine='calamine')
    df['cod'] = pd.to_numeric(df['Código Abreviado Produto'], errors='coerce')
    df = df.dropna(subset=['cod'])
    df['Nome Cesta'] = df['Nome Cesta'].astype(str).str.strip()
    nomes = df.groupby('cod')['Nome Produto'].first().astype(str).str.strip()
    resultado = {}
    for chave, g in GRUPOS.items():
        conjunto = set(df[df['Nome Cesta'].isin(g['cestas'])].cod)
        for outra in g.get('e', []):
            conjunto &= set(df[df['Nome Cesta'].eq(outra)].cod)
        if g.get('nome'):
            conjunto = {c for c in conjunto if pd.Series([nomes[c]]).str.contains(g['nome'], case=False).iloc[0]}
        if not conjunto:
            raise ValueError(f'Cesta sem produtos para {g["rotulo"]} em {arquivo.name}')
        resultado[chave] = {int(c): nomes[c] for c in conjunto}
    return resultado


def hecto(arquivo=PRODUTOS):
    df = pd.read_csv(arquivo, sep=';', encoding='cp1252', dtype=str, usecols=['Código', 'Fator Hecto'])
    fator = numero_br(df['Fator Hecto'])
    return fator.groupby(pd.to_numeric(df['Código'], errors='coerce')).first()


def preparar(vendas, grupos=None, fatores=None):
    """Acrescenta hl e uma coluna booleana por grupo às vendas do mês."""
    grupos = grupos or codigos()
    fatores = hecto() if fatores is None else fatores
    v = vendas.copy()
    v['hl'] = v.qtde * v.Produto.map(fatores).fillna(0)
    for chave, cods in grupos.items():
        v[chave] = v.Produto.isin(cods)
    v.attrs['grupos'] = grupos
    return v


def realizado(v, chave):
    """Valor por idSetor: hl (volume) ou PDV × SKU distintos (distribuição)."""
    x = v[v[chave]]
    if GRUPOS[chave]['tipo'] == 'volume':
        return x.groupby('setor').hl.sum()
    return x.drop_duplicates(['setor', 'pdv', 'Produto']).groupby('setor').size()


def hl(n):
    return f'{n:,.2f}'.translate(str.maketrans(',.', '.,')) + ' hl'


def oportunidades(v, setores):
    """Tarefas por PDV positivado no mês sem cobertura (ou com SKUs faltando) nos grupos dos indicadores.

    setores: {idSetor: grupo por indicador permitido}. Retorna (tarefas, sugestões por setor e grupo), com
    tarefas = [(idSetor, pdv, indicador, tarefa, detalhe, gap, extra)].
    """
    grupos = v.attrs['grupos']
    v = v[v.setor.isin(setores)]
    tarefas, sugestoes = [], {}
    total_pdv = v.groupby(['setor', 'pdv']).hl.sum()
    for setor, base in v.groupby('setor'):
        por_grupo = {}
        for indicador, chave in setores[setor].items():
            g = GRUPOS[chave]
            x = base[base[chave]]
            # SKUs mais vendidos no setor (número de PDVs), para sugerir onde falta.
            ranking = x.groupby('Produto').pdv.nunique().sort_values(ascending=False)
            opcoes = [int(c) for c in ranking.index]
            sugestoes.setdefault(setor, {})[chave] = [grupos[chave].get(c, '') or str(c) for c in opcoes[:SUGESTOES]]
            comprados = x.groupby('pdv').Produto.agg(lambda s: sorted(set(s)))
            completo = g['tipo'] == 'distribuicao' and 0 < len(opcoes) <= SUGESTOES
            for pdv in base.pdv.unique():
                tem = comprados.get(pdv, [])
                falta = [c for c in opcoes[:SUGESTOES] if c not in tem]
                if tem and not (completo and falta):
                    continue
                volume = float(x.loc[x.pdv.eq(pdv), 'hl'].sum())
                if g['tipo'] == 'volume':
                    tarefa = f'Sem compra de {g["rotulo"]} no mês'
                    detalhe = f'PDV comprou {hl(total_pdv[(setor, pdv)])} no mês'
                    gap = None
                elif tem:
                    tarefa = f'Ampliar distribuição de {g["rotulo"]}'
                    detalhe = ('Falta 1 SKU' if len(falta) == 1 else f'Faltam {len(falta)} SKUs') + f' · Tem {len(tem)}'
                    gap = len(falta)
                else:
                    tarefa = f'Sem distribuição de {g["rotulo"]}'
                    detalhe = 'Nenhum SKU no mês'
                    gap = len(falta) if completo else None
                itens = [['Volume na cesta', hl(volume)], ['Volume do PDV no mês', hl(total_pdv[(setor, pdv)])]]
                if g['tipo'] == 'distribuicao':
                    itens.insert(0, ['Distribuição', str(len(tem))])
                extra = dict(tipo='mix', g=chave, itens=itens,
                             comprados=[grupos[chave].get(c, str(c)) for c in tem])
                tarefas.append((setor, pdv.split('_')[1], indicador, tarefa, detalhe, gap, extra))
    return tarefas, sugestoes
