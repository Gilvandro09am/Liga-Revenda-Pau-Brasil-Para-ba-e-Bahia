"""Ligas ON e OFF de Guarabira (Pau Brasil Brejo).

O BI dessa liga não está disponível. As metas existem apenas no PDF publicado
na pasta raiz das bases. Os realizados com fonte conhecida são calculados pelas
mesmas bases das outras ligas, com as fórmulas do PBIX da liga. Pure Gold, Pure
Gold OW, Tri Multipack e Distribuição LN saem da 03.02.37 (módulo volumes). Os
demais (sem base ou com regra desconhecida) usam o realizado do PDF e ficam marcados.
"""
import datetime
import re

from bases import ROOT, MES, PAINEL, pd
import volumes

REVENDA = 103658
MESES = ['Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho', 'Julho',
         'Agosto', 'Setembro', 'Outubro', 'Novembro', 'Dezembro']
PDF = ROOT / f'Liga Pau Brasil Brejo - {MESES[int(MES[4:]) - 1]} - {MES[:4]}.pdf'
BEES = PAINEL / f'fBeesForce{MES}Guarabira.xlsx'

# Colunas na ordem do PDF: (nome no painel, peso, fonte do realizado).
LIGAS = {
    'Guarabira ON': [('Faturamento Score 5', 15, 'fat'), ('Portfólio Ideal', 15, 'port'),
                     ('Task de Cerveja', 20, 'cerveja'), ('Task NAB', 10, 'pdf'),
                     ('Marketplace', 10, 'mkt'), ('SKU/PDV', 15, 'sku'),
                     ('Task de LN', 15, 'ln'), ('Pure Gold', 15, 'vendas')],
    'Guarabira OFF': [('Task de Cerveja', 15, 'cerveja'), ('Task NAB', 10, 'pdf'),
                      ('Marketplace', 10, 'mkt'), ('SKU/PDV', 10, 'sku'),
                      ('Task de Match', 15, 'match'), ('Pure Gold OW', 10, 'vendas'),
                      ('Tri Multipack', 15, 'vendas'), ('Loja Ideal', 15, 'loja'),
                      ('Distribuição LN', 15, 'vendas')],
}
# Desempate do PDF: %Atg do Score 5 (ON) e da Cobertura Tri Multipack (OFF).
DESEMPATE = {'Guarabira ON': ('Faturamento Score 5', 'Portfólio Ideal'), 'Guarabira OFF': ('Tri Multipack',)}
NUMERO = r'-?[\d.]+(?:,\d+)?'


def numero(texto):
    return float(texto.replace('.', '').replace(',', '.'))


def ler_pdf(arquivo=PDF):
    """Metas, realizados e pontos por setor, na ordem das colunas de LIGAS."""
    from pypdf import PdfReader
    paginas = [p.extract_text() for p in PdfReader(str(arquivo)).pages]
    linha = re.compile(rf'^(\d+) 5_(\d+) (.+?) (\d+) +((?:{NUMERO} {NUMERO} {NUMERO} {NUMERO}% *)+)$')
    resultado = {}
    for liga, texto in zip(LIGAS, paginas):
        assert ('LIGA ON' if liga.endswith('ON') else 'LIGA OFF') in texto, 'Confira a ordem das páginas do PDF'
        colunas = len(LIGAS[liga])
        setores = {}
        for bruto in texto.splitlines():
            m = linha.match(bruto.strip())
            if not m:
                continue
            valores = re.findall(rf'({NUMERO}) ({NUMERO}) ({NUMERO}) ({NUMERO})%', m[5])
            if len(valores) != colunas:
                raise ValueError(f'Colunas inesperadas no PDF de Guarabira: setor {m[2]}')
            setores[int(m[2])] = dict(nome=m[3].strip().title(), pontos=int(m[4]),
                                      kpis=[(numero(meta), numero(real)) for meta, real, _, _ in valores])
        if not setores:
            raise ValueError(f'{liga} sem vendedores no PDF')
        resultado[liga] = setores
    return resultado


def realizados(bees, score, portfolio, loja, vendas):
    """Realizado por setor (número do setor) com as fórmulas do PBIX da liga."""
    b = bees[bees.idPdv.str.startswith(f'{REVENDA}_', na=False)].copy()
    setor = pd.to_numeric(b.Setor, errors='coerce').astype('Int64')
    valida = b.Validada.gt(0)
    portfolio_dp = b['Cluster Primário'].str.contains('Desenvolvimento de Portfólio', na=False)
    categoria = b.Categoria.fillna('')
    texto = b['Texto da Tarefa'].fillna('')
    conta = lambda m: b[m].groupby(setor[m]).size()

    def da_revenda(df):
        return df[df.idSetor.str.startswith(f'{REVENDA}_', na=False)]

    def da_setor(serie):
        serie = serie[serie.index.str.startswith(f'{REVENDA}_')]
        return serie.groupby(serie.index.str.split('_').str[1].astype(int)).sum()

    def por_setor(df, coluna):
        df = da_revenda(df)
        return pd.to_numeric(df[coluna], errors='coerce').groupby(df.idSetor.str.split('_').str[1].astype(int)).sum()

    sku = b['Cluster Secundário'].eq('SKU/PDV') & texto.str.contains(
        'SKUs distintos de (?:CERVEJA|NAB|MATCH|MARKETPLACE)', case=False)
    return {
        'cerveja': conta(valida & portfolio_dp & categoria.str.contains('beer', case=False)),
        'match': conta(valida & portfolio_dp & categoria.str.contains('match', case=False)),
        'mkt': conta(valida & b['Cluster Primário'].eq('Marketplace')),
        'sku': b[sku].Validada.groupby(setor[sku]).sum(),
        # Task de LN: tasks validadas com Long Neck no texto da tarefa.
        'ln': conta(valida & texto.str.contains(r'\bLN\b|LONG ?NECK', case=False)),
        'fat': por_setor(score, 'TASK FAT'),
        'port': por_setor(portfolio, 'Column11'),
        'loja': por_setor(loja, 'Nº Lojas Ideal'),
        # Coberturas e distribuições da 03.02.37, pelo setor da venda.
        **{nome: da_setor(volumes.realizado(vendas, grupo)) for nome, grupo in volumes.GUARABIRA.items()},
    }


def construir(bees, score, portfolio, loja, vendas, arquivo=PDF):
    """Retorna {liga: [vendedores]} no formato das outras ligas e a data do PDF."""
    pdf = ler_pdf(arquivo)
    real = realizados(bees, score, portfolio, loja, vendas)
    ligas = {}
    for liga, colunas in LIGAS.items():
        linhas = []
        for setor, dados in pdf[liga].items():
            itens = []
            for (nome, peso, fonte), (meta, real_pdf) in zip(colunas, dados['kpis']):
                valor = real_pdf if fonte == 'pdf' else float(real[nome if fonte == 'vendas' else fonte].get(setor, 0))
                item = dict(name=nome, value=valor, goal=meta, w=peso, won=meta > 0 and valor >= meta)
                if fonte == 'pdf':
                    item['src'] = 'PDF'
                itens.append(item)
            if any(i['goal'] <= 0 for i in itens):
                raise ValueError(f'Confira as metas de Guarabira no setor {setor}')
            pontos = sum(i['w'] for i in itens if i['won'])
            chave = [i for i in itens if i['name'] in DESEMPATE[liga]]
            desempate = sum(i['value'] for i in chave) / sum(i['goal'] for i in chave)
            linhas.append(dict(name=dados['nome'], sector=setor, items=itens, points=pontos,
                               score=float(pontos + desempate / 1000), idSetor=f'{REVENDA}_{setor}'))
        ligas[liga] = linhas
    data = datetime.datetime.fromtimestamp(arquivo.stat().st_mtime).strftime('%d/%m/%Y às %H:%M')
    return ligas, data
