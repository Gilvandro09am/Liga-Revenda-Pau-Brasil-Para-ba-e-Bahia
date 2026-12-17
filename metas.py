"""Leitura direta das metas e comparação opcional com a temporada de referência."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / '.tools'))
import pandas as pd

from config_local import FONTE
INTEIRAS = ['AMBEV TRI', 'TASK MARKETPLACE', 'TASK NAB', 'sku/pdv cerveja',
            'FSCORE CUPONS', 'FSCORE FATURAMENTO', 'VOL NAB ZERO', 'TASK FAT']
CAMPOS = INTEIRAS + ['VOL RGB', 'DESAFIO COMPLETO', 'DESAFIO CAMPANHA',
                    'Tasks Faixas', 'LOJA IDEAL', 'sku foco', 'tarefa digitalização']


def ler_metas(mes, arquivo=FONTE):
    dados = pd.read_csv(arquivo, sep=';', encoding='cp1252', dtype=str,
                        usecols=['idData', 'idSetor', *CAMPOS])
    metas = dados.loc[dados.idData == str(mes)].copy()
    if metas.empty or metas.idSetor.isna().any():
        raise ValueError(f'Metas ausentes ou sem setor em {mes}')
    for campo in CAMPOS:
        valores = metas[campo].str.strip()
        metas[campo] = pd.to_numeric(valores.str.replace(',', '.', regex=False))
        if campo in INTEIRAS:
            metas[campo] = metas[campo].round()
    return metas


if __name__ == '__main__':
    from pbixray import PBIXRay
    referencia = PBIXRay('temporada.pbix').get_table('fMetas')
    mes, = referencia.idData.astype(str).unique()
    def por_setor(tabela):
        return tabela.groupby(tabela.idSetor.astype(str))[CAMPOS].sum().sort_index().astype(float)
    direto = por_setor(ler_metas(mes))
    pd.testing.assert_frame_equal(direto, por_setor(referencia), check_dtype=False,
                                  rtol=1e-10, atol=1e-10)
    print(mes, len(direto), 'setores com', len(CAMPOS), 'metas equivalentes')
