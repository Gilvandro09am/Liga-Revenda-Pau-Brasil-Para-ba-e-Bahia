from metas import pd, FONTE, ler_metas
import hashlib
from pathlib import Path
from io import BytesIO

MES = '202612'
ROOT = FONTE.parents[2]
PAINEL = ROOT / 'Fato' / 'Painel Digital'
PLANILHAS = {
    'fLojaIdeal': ('fLojaIdeal', 'Operação', 'RN', 'Nº Lojas Ideal'),
    'fPortifolioIdeal': ('fPortifolioIdeal', 'Column4', 'Column6', 'Column11'),
    'Fscore': ('fScore', 'OPERAÇÃO', 'RN', 'TASK FAT'),
    'fGiro': ('fGiroSOPI', 'UNB', 'COD RN', 'Quantidade de Giro OK'),
    'fVendendoComBees': ('fVendabees', 'UNB', 'RN', 'Visitas Efetivas', 'Aba Presentinho'),
    'fScoreIndependente': ('fScore100Independente_', 'OPERAÇÃO', 'SETOR', 'Pontos Total'),
    'fOfertaDePontos': ('fOfertaDePontosConcluidas', 'Operação', 'Cód RN', 'ofertas completas'),
    'fAderencia': ('fAderencia', 'UNB', 'Setor'),
    'fSkuPdvColler': ('fGiroSOPI_SKUPDVCOLLER_', 'Operação', 'COD RN', 'SKU >= 10'),
}
from config_local import UNB, NOMES, FILIAIS
BEES = [PAINEL / f'fBeesForce{MES}{nome}.xlsx' for nome in ('Patos_Sumé','Sousa_Itaporanga','Brumado_Cacule_Barra','Guarabira')]
ARQUIVOS = {t:PAINEL / f'{campos[0]}{MES}.xlsx' for t,campos in PLANILHAS.items()}
for nome in ('dClientes','dSetores'):
    ARQUIVOS[nome] = ROOT / 'Dimensão' / nome / (nome+'.csv')

VENDAS = ROOT / 'Fato' / '03.02.37' / '03.02.37.csv'
CESTAS = ROOT / 'Dimensão' / 'dProdutos' / 'Cesta de Produtos.xlsx'
# O BI Volumes Pau Brasil traz uma Cesta de Produtos mais nova que a do Z (pasta de rede sem acesso daqui).
BI_VOLUMES = Path.home() / 'Downloads' / 'Volumes Pau Brasil.pbix'
PRODUTOS = ROOT / 'Dimensão' / 'dProdutos' / '01.11.CSV'
PLANIFICADOR = PAINEL / f'fLojaIdealPlanificador{MES}.xlsx'
TASKS_COMPRA = PAINEL / f'fBeesForcePauBrasilTasksDeCompra{MES}.xlsx'


def cervejas():
    # Cesta oficial de cervejas sem Match (Beats, Mike's, Isla e similares).
    df = cestas()
    df = df[df['Nome Cesta'].eq('Cerveja S/Match')]
    if df.empty:
        raise ValueError('Cesta Cerveja S/Match ausente')
    return {int(c): str(n).strip() for c, n in zip(df.cod, df['Nome Produto'])}


def cestas(arquivo=CESTAS, bi=BI_VOLUMES):
    """Cesta de Produtos do Z somada à do BI Volumes Pau Brasil, quando o .pbix existe.

    Colunas: Código Abreviado Produto, Nome Cesta, Nome Produto. A leitura do .pbix leva
    um minuto; a cópia local vale enquanto o arquivo não mudar.
    """
    campos = ['Código Abreviado Produto','Nome Cesta','Nome Produto']
    partes = [pd.read_excel(BytesIO(arquivo.read_bytes()), engine='calamine')[campos]]
    if bi.exists():
        st = bi.stat()
        cache = Path(__file__).parent / '.tools' / 'cesta_bi.pkl'
        dados = pd.read_pickle(cache) if cache.exists() else None
        if dados is None or dados.attrs.get('origem') != (st.st_mtime_ns, st.st_size):
            from pbixray import PBIXRay
            dados = PBIXRay(str(bi)).get_table('Cesta')[campos]
            dados.attrs['origem'] = (st.st_mtime_ns, st.st_size)
            cache.parent.mkdir(exist_ok=True)
            dados.to_pickle(cache)
        partes.append(dados)
    df = pd.concat(partes, ignore_index=True)
    df['Nome Cesta'] = df['Nome Cesta'].astype(str).str.strip()
    df['cod'] = pd.to_numeric(df['Código Abreviado Produto'], errors='coerce')
    return df.dropna(subset=['cod']).drop_duplicates(['cod','Nome Cesta'])


def numero_br(serie):
    return pd.to_numeric(serie.astype(str).str.strip().str.replace('.', '', regex=False).str.replace(',', '.'), errors='coerce')


def vendas_mes(arquivo=VENDAS):
    """Vendas do mês da liga na 03.02.37: uma linha por setor da venda, PDV e produto, com a quantidade.

    Mesmas regras do BI Volumes Pau Brasil: mês pela data de emissão, operações 1, 2 e 60,
    sem motivo de cancelamento e quantidade diferente de zero.
    A leitura completa leva alguns minutos; a cópia local vale enquanto o arquivo não mudar.
    """
    st = arquivo.stat()
    cache = Path(__file__).parent / '.tools' / f'vendas_v3_{MES}.pkl'
    if cache.exists():
        dados = pd.read_pickle(cache)
        if dados.attrs.get('origem') == (st.st_mtime_ns, st.st_size):
            return dados
    campos = ['Filial','Operacao .','Emissao','Mot. Cancelamento','Cliente','Produto','Descrição','Qtde','Setor']
    partes = []
    for bloco in pd.read_csv(BytesIO(arquivo.read_bytes()), sep=';', encoding='cp1252', dtype=str,
                             quoting=3, usecols=lambda c: c.strip() in campos, chunksize=50000):
        bloco.columns = bloco.columns.str.strip()
        qtde = numero_br(bloco.Qtde)
        vendas = bloco[bloco['Emissao'].str.strip().str.endswith('/'+MES[4:]+'/'+MES[:4], na=False)
                       & pd.to_numeric(bloco['Operacao .'], errors='coerce').isin([1, 2, 60])
                       & bloco['Mot. Cancelamento'].fillna('').str.strip().eq('')
                       & qtde.ne(0) & qtde.notna()]
        revenda = pd.to_numeric(vendas.Filial, errors='coerce').map(FILIAIS)
        partes.append(pd.DataFrame({'setor': chave(revenda, vendas.Setor), 'pdv': chave(revenda, vendas.Cliente),
                                    'Produto': pd.to_numeric(vendas.Produto, errors='coerce'),
                                    'Descrição': vendas['Descrição'].str.strip(), 'qtde': qtde[vendas.index]}))
    dados = pd.concat(partes, ignore_index=True).dropna(subset=['setor','pdv','Produto'])
    dados['Produto'] = dados.Produto.astype(int)
    dados = dados.groupby(['setor','pdv','Produto'], as_index=False).agg({'Descrição':'first','qtde':'sum'})
    dados.attrs['origem'] = (st.st_mtime_ns, st.st_size)
    cache.parent.mkdir(exist_ok=True)
    dados.to_pickle(cache)
    return dados


def compras_cooler(cooler, arquivo=VENDAS):
    # Mesma chave por revenda e PDV usada no cadastro. Somente o mês da liga e somente cervejas.
    nomes = cervejas()
    pendentes = cooler[cooler['SKU >= 10'].eq(0)]
    alvos = set(chave(pd.to_numeric(pendentes.idSetor.str.split('_').str[0]), pendentes.PDV))
    produtos = {}
    if not alvos:
        return produtos
    vendas = vendas_mes(arquivo)
    for pdv, codigo, nome in vendas.loc[vendas.pdv.isin(alvos), ['pdv','Produto','Descrição']].itertuples(index=False, name=None):
        if int(codigo) in nomes:
            produtos.setdefault(pdv,{})[int(codigo)] = nomes[int(codigo)] or nome.strip()
    return produtos


def versao():
    from guarabira import PDF
    arquivos = [FONTE,*BEES,*ARQUIVOS.values(),VENDAS,CESTAS,PRODUTOS,PLANIFICADOR,TASKS_COMPRA,PDF]+([BI_VOLUMES] if BI_VOLUMES.exists() else [])
    estados = [(p.name,st.st_mtime_ns,st.st_size) for p in arquivos for st in [p.stat()]]
    return hashlib.sha256(repr(('agenda-v9', estados)).encode()).hexdigest(), max(e[1] for e in estados)/1e9

def loja_planificador(arquivo=PLANIFICADOR):
    """Planificador de loja ideal por PDV: sortimento, execução e faturamento (Task Cerveja)."""
    df = excel(arquivo)
    df = df[pd.to_numeric(df['Cód. PDV'], errors='coerce').notna()].copy()
    rev = pd.to_numeric(df['Unb Pdv'].astype(str).str.split('_').str[0], errors='coerce').map(UNB)
    df['idSetor'] = chave(rev, df['Setor Rn'])
    df['idPDV'] = chave(rev, df['Cód. PDV'])
    return df.dropna(subset=['idSetor'])


# Blocos Meta/Valid/% da planilha de tasks de compra, na ordem das colunas do relatório.
CESTAS_COMPRA = {'DESENVOLVIMENTO PORTIFÓLIO':'desenvolvimento','CERVEJA':'cerveja','NAB':'nab','MATCH':'match',
                 'VOLUME':'volume','MARKETPLACE':'mkt','CERVEJA ZERO':'cerveja_zero','SKU PDV':'sku'}


def tasks_compra(arquivo=TASKS_COMPRA):
    """Tasks de compra validadas por setor (BeesForce Pau Brasil), uma coluna por cesta."""
    df = pd.read_excel(BytesIO(arquivo.read_bytes()), sheet_name='Export', header=None, engine='calamine')
    linha = df.index[df[0].astype(str).str.strip().eq('Operação')]
    if not len(linha):
        raise ValueError('Cabeçalho Operação ausente em '+arquivo.name)
    linha = linha[0]
    cab = [str(x).strip() for x in df.loc[linha]]
    if cab[:3] != ['Operação','Setor','|'] or cab[3:] != ['Meta','Valid','%']*len(CESTAS_COMPRA):
        raise ValueError('Layout inesperado em '+arquivo.name)
    # Nomes das cestas na linha de cima (células mescladas); sem ela, vale a ordem padrão.
    titulos = [str(df.loc[linha-1, 3+3*i]).strip().upper() for i in range(len(CESTAS_COMPRA))] if linha > 0 else []
    if any(t != 'NAN' for t in titulos):
        if titulos != list(CESTAS_COMPRA):
            raise ValueError('Cestas inesperadas em '+arquivo.name+': '+', '.join(titulos))
    df = df.loc[linha+1:]
    df = df[pd.to_numeric(df[1], errors='coerce').notna()]
    rev = pd.to_numeric(df[0].astype(str).str.split(' ').str[0], errors='coerce').map(UNB)
    meta = lambda i: pd.to_numeric(df[3+3*i], errors='coerce').fillna(0)
    # Conferência: a meta de desenvolvimento é a soma das metas de cerveja, NAB e match.
    if ((meta(0)-meta(1)-meta(2)-meta(3)).abs() > 0.5).any():
        raise ValueError('Confira a ordem das cestas em '+arquivo.name)
    out = pd.DataFrame({nome: pd.to_numeric(df[4+3*i], errors='coerce').fillna(0).values
                        for i, nome in enumerate(CESTAS_COMPRA.values())}, index=chave(rev, df[1]).values)
    out = out[out.index.notna()]
    return out.groupby(level=0).sum()


def chave(revenda, codigo):
    return revenda.astype('Int64').astype('string')+'_'+pd.to_numeric(codigo,errors='coerce').astype('Int64').astype('string')

def excel(path, aba='Export'):
    df = pd.read_excel(BytesIO(path.read_bytes()), sheet_name=aba, engine='calamine')
    df = df.rename(columns={'Completa ':'ofertas completas'})
    df.columns = df.columns.astype(str).str.strip()
    if df.empty:
        raise ValueError(f'Planilha vazia em {path}')
    return df

def tabela(nome):
    if nome=='fMetas':
        return ler_metas(MES)
    if nome=='dSetores':
        df=pd.read_csv(ARQUIVOS[nome],sep=';',encoding='cp1252')
        return df[~df.Setor.isin([991,992,997])]
    if nome=='dClientes':
        df=pd.read_csv(ARQUIVOS[nome],sep=';',encoding='cp1252',quoting=3,
                       usecols=['Filial','Cód PDV','Setor VDE','Nome Fantasia','Dia de Visita do VDE','Data da Prox Visita VDE'])
        rev=df.Filial.map(FILIAIS)
        proxima=pd.to_datetime(df['Data da Prox Visita VDE'],format='%d/%m/%Y',errors='coerce')
        return pd.DataFrame({'nome':df['Nome Fantasia'],'rota':df['Dia de Visita do VDE'],
                             'proxima':proxima.dt.strftime('%Y-%m-%d'),'idPDV':chave(rev,df['Cód PDV']),'idSetor':chave(rev,df['Setor VDE'])}).dropna(subset=['idPDV']).drop_duplicates('idPDV')
    if nome=='fBeesForce':
        df=pd.concat([excel(p) for p in BEES],ignore_index=True)
        df['idPdv']=chave(df.Unb.map(UNB),df.Pdv)
        df['Validada']=pd.to_numeric(df.Validada)
        return df
    _,origem,setor,*valores=PLANILHAS[nome]
    df=excel(ARQUIVOS[nome])
    if nome=='fPortifolioIdeal':
        df.attrs['produtos']=list(df.columns)
        df.columns=[f'Column{i+1}' for i in range(len(df.columns))]
    rev=df[origem].map(UNB) if origem=='UNB' else df[origem].str.upper().map(NOMES)
    df['idSetor']=chave(rev,df[setor])
    df=df.dropna(subset=['idSetor']).copy()
    if df.empty:
        raise ValueError(f'Sem setores em {nome}')
    for campo in valores:
        df[campo]=pd.to_numeric(df[campo])
    if nome=='fScoreIndependente':
        if 'UNB PDV' not in df:
            df['UNB PDV']=pd.NA
        if df.loc[df['Pontos Total']>=100,'UNB PDV'].isna().any():
            raise ValueError('Score independente sem identificação do PDV')
    return df


