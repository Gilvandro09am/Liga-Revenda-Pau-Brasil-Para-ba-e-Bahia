from metas import pd, FONTE, ler_metas
import hashlib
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
BEES = [PAINEL / f'fBeesForce{MES}{nome}.xlsx' for nome in ('Patos_Sumé','Sousa_Itaporanga','Brumado_Cacule_Barra')]
ARQUIVOS = {t:PAINEL / f'{campos[0]}{MES}.xlsx' for t,campos in PLANILHAS.items()}
for nome in ('dClientes','dSetores'):
    ARQUIVOS[nome] = ROOT / 'Dimensão' / nome / (nome+'.csv')

def versao():
    arquivos = [FONTE,*BEES,*ARQUIVOS.values()]
    estados = [(p.name,st.st_mtime_ns,st.st_size) for p in arquivos for st in [p.stat()]]
    return hashlib.sha256(repr(('agenda-v2', estados)).encode()).hexdigest(), max(e[1] for e in estados)/1e9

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


