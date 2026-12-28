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
    'fCoberturaPureGold': ('fCoberturaVerdes', 'Revendas', 'Setor', 'COB STE PG E COR 600', 'Cob STE PG 600 OW'),
    'fVolumesNabZero': ('fVolumesPatosSume', 'Operação', 'Setor', 'Volume TT NAB ZERO', 'Volume TT RGB'),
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


def cervejas(arquivo=CESTAS):
    # Cesta oficial de cervejas sem Match (Beats, Mike's, Isla e similares).
    df = pd.read_excel(BytesIO(arquivo.read_bytes()), engine='calamine')
    df = df[df['Nome Cesta'].astype(str).str.strip().eq('Cerveja S/Match')]
    if df.empty:
        raise ValueError('Cesta Cerveja S/Match ausente em '+arquivo.name)
    codigos = pd.to_numeric(df['Código Abreviado Produto'], errors='coerce')
    return {int(c): str(n).strip() for c, n in zip(codigos, df['Nome Produto']) if pd.notna(c)}


def vendas_mes(arquivo=VENDAS):
    """PDV, produto e descrição vendidos no mês da liga (03.02.37), com cópia local por versão do arquivo."""
    st = arquivo.stat()
    cache = Path(__file__).parent / '.tools' / f'vendas_{MES}.pkl'
    if cache.exists():
        dados = pd.read_pickle(cache)
        if dados.attrs.get('origem') == (st.st_mtime_ns, st.st_size):
            return dados
    campos = ['Filial','Operacao .','Dt. Operacao','Status','Cliente','Produto','Descrição','Qtde','Status NF-e']
    partes = []
    for bloco in pd.read_csv(BytesIO(arquivo.read_bytes()), sep=';', encoding='cp1252', dtype={'Qtde': str},
                             quoting=3, usecols=campos, chunksize=50000, decimal=','):
        vendas = bloco[bloco['Dt. Operacao'].str.endswith('/'+MES[4:]+'/'+MES[:4], na=False)
                       & bloco['Operacao .'].eq(1) & bloco.Status.str.strip().eq('A')
                       & bloco['Status NF-e'].str.strip().isin(['Autorizada','Contingen/ Autorizada'])
                       & pd.to_numeric(bloco.Qtde.astype(str).str.strip().str.replace(',','.'),errors='coerce').gt(0)].copy()
        vendas['pdv'] = chave(vendas.Filial.map(FILIAIS), vendas.Cliente)
        partes.append(vendas[['pdv','Produto','Descrição']].dropna().drop_duplicates())
    dados = pd.concat(partes, ignore_index=True).drop_duplicates()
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
    for pdv, codigo, nome in vendas[vendas.pdv.isin(alvos)].itertuples(index=False, name=None):
        if int(codigo) in nomes:
            produtos.setdefault(pdv,{})[int(codigo)] = nomes[int(codigo)] or nome.strip()
    return produtos


def versao():
    from guarabira import PDF
    arquivos = [FONTE,*BEES,*ARQUIVOS.values(),VENDAS,CESTAS,PDF]
    estados = [(p.name,st.st_mtime_ns,st.st_size) for p in arquivos for st in [p.stat()]]
    return hashlib.sha256(repr(('agenda-v5', estados)).encode()).hexdigest(), max(e[1] for e in estados)/1e9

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
    aba='Planilha1' if nome in ('fVolumesNabZero','fCoberturaPureGold') else 'Export'
    df=excel(ARQUIVOS[nome],aba)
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


