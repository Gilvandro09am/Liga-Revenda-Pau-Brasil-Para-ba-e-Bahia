# Liga Pau Brasil | Dezembro de 2026

Em uma nova instalação, instale as dependências conforme indicado abaixo e copie `config_exemplo.py` para `config_local.py`. Preencha o caminho de metas e os mapas de códigos das unidades, nomes de operação em maiúsculas e filiais para suas respectivas revendas. Mantenha a configuração e os dados fora do Git. A primeira carga exige acesso às bases internas.

Abra `Iniciar.cmd` e mantenha a janela aberta enquanto usar o site. O endereço local é http://127.0.0.1:8765.

O servidor verifica a unidade Z a cada 60 segundos. Quando um arquivo muda, `direto.py` lê as bases mapeadas em `bases.py` e as metas de `metas.py`. A página verifica a versão a cada 30 segundos. A leitura dos arquivos pode levar alguns minutos.

Se a rede cair ou a importação falhar, o servidor mantém a última versão publicada e tenta novamente. Consulte a janela do servidor para ver o erro. A data na página indica a alteração mais recente entre as fontes. Cada planilha pode ter uma data diferente.

As versões anteriores de `dados.js` ficam em `historico/202612`. A pasta contém dados internos da liga. O servidor não disponibiliza essa pasta.

## Conferência

Em **Oportunidades**, escolha vendedor, indicador e dia. **Registro BeesForce** usa a data da tarefa aberta na exportação. **Próxima no cadastro** agrupa por data prevista de visita e reúne textos iguais por PDV e indicador. Uma conclusão identificada no mesmo dia ou depois retira a sugestão anterior da rota. Confira a disponibilidade no BeesForce antes da visita.

SKU/PDV, Task MKT, Task NAB, Giro, SKU Cooler, Aderência, Score 5 e os indicadores de volume, cobertura e distribuição têm detalhes por cliente. Os demais indicadores usam totais do setor. Os nomes, dias e tarefas ficam no arquivo local de dados e nas cópias de histórico. Não publique esses arquivos.

- `python direto.py --conferir dados.js` compara as bases atuais com a publicação local e salva uma prévia em `.tools/previa.js`. Mudanças nas bases podem gerar diferenças legítimas.
- `python validar.py` verifica as rotas, os pesos, os pontos e as posições da publicação local.
- `python direto.py` força uma atualização. Evite executar ao mesmo tempo que o servidor.

A temporada está configurada para dezembro, com 15 participantes em Patos, 17 em Sousa 11 no Segmentado, 14 em Guarabira ON e 3 em Guarabira OFF. Para mudar de mês, revise os arquivos, os participantes, as regras e os títulos das páginas.

## Tasks de compra

Task de Cerveja, Task NAB, Task de Match, Task MKT e SKU/PDV usam as tasks validadas da planilha `fBeesForcePauBrasilTasksDeCompra<AAAAMM>.xlsx` da pasta Painel Digital, em todas as ligas. As metas continuam as mesmas. A planilha tem um bloco Meta, Valid e % por cesta, nesta ordem: Desenvolvimento Portfólio, Cerveja, NAB, Match, Volume, Marketplace, Cerveja Zero e SKU PDV. O painel confere os nomes das cestas e a soma das metas de Cerveja, NAB e Match. As oportunidades por PDV continuam vindo das tarefas abertas do relatório BeesForce.

## Guarabira

As ligas ON e OFF de Guarabira usam o PDF `Liga Pau Brasil Brejo - <Mês> - <Ano>.pdf` da pasta raiz das bases. O painel lê do PDF as metas e os nomes dos vendedores. Os realizados de Faturamento e Portfólio Score 5, Task de LN e Loja Ideal são calculados pelas bases com as fórmulas da liga. A Task de LN conta as tarefas validadas do relatório BeesForce com LN ou Long Neck no texto. Stella PG, Tri Multipack e Distribuição de LN saem da 03.02.37 (veja abaixo). As tasks de compra seguem a seção anterior. Inclua `'PAU BRASIL GUARABIRA'` em `NOMES` no `config_local.py`.

## Volumes, coberturas e distribuições

Não há planilha manual. `volumes.py` calcula pela 03.02.37 do mês as regras do BI Volumes Pau Brasil. Como no BI, o mês é o da data de emissão da nota e entram as operações 1, 2 e 60 sem motivo de cancelamento. O setor é o do cadastro do cliente (dClientes); sem cadastro, vale o setor da nota. As cestas são as do arquivo `Cesta de Produtos.xlsx` do Z somadas às da Cesta de Produtos gravada no BI (`Downloads\Volumes Pau Brasil.pbix`), que é mais nova. Sem o BI, o painel usa só o arquivo do Z e alguns produtos novos, como a Stella Pure Gold One Way 600, ficam de fora do RGB.

- **Volume**: hectolitros, Qtde × Fator Hecto da `01.11.CSV`, somados por cesta da `Cesta de Produtos.xlsx`. Volume RGB usa a cesta Cerveja RGB e NAB Zero usa a cesta Refri Zero.
- **Cobertura**: PDVs distintos com qualquer quantidade na cesta. Duas caixas de Brahma lata contam 1.
- **Distribuição**: pares PDV × SKU distintos. Stella PG 600 One Way e Stella PG 600 no mesmo PDV contam 2.

| Indicador | Grupo de produtos | Métrica |
|---|---|---|
| Volume RGB | Cerveja RGB | hl |
| NAB Zero | Refri Zero | hl |
| Pure Gold (todas as ligas) e Pure Gold OW (Segmentado) | Stella PG 600 + Corona Extra 600 | distribuição |
| Pure Gold OW (Guarabira OFF) | Stella PG 600 com One Way no nome | distribuição |
| Tri Multipack (Guarabira OFF) | Multipack Cerveja ∩ Cerveja LT 350 | distribuição |
| Distribuição LN (Guarabira OFF) | LN TT (Cerv+NAB) | distribuição |

Em Oportunidades, cada um desses indicadores lista os PDVs que compraram no mês e ainda não têm o grupo. Para grupos com até 6 SKUs vendidos no setor, lista também os PDVs com SKU faltando. O detalhe mostra o volume do PDV, os SKUs comprados e os mais vendidos no setor para colocar.

A leitura da 03.02.37 fica guardada em `.tools` e só é refeita quando o arquivo muda. A primeira leitura leva cerca de 8 minutos.

Em uma nova instalação, use Python 3.11 e `python -m pip install --no-user --target .tools -r requirements.txt`. Apenas os scripts antigos de consulta ao Power BI e a comparação isolada de metas usam `pbixray==0.15.6`.
