# Liga Pau Brasil | Dezembro de 2026

Em uma nova instalação, instale as dependências conforme indicado abaixo e copie `config_exemplo.py` para `config_local.py`. Preencha o caminho de metas e os mapas de códigos das unidades, nomes de operação em maiúsculas e filiais para suas respectivas revendas. Mantenha a configuração e os dados fora do Git. A primeira carga exige acesso às bases internas.

Abra `Iniciar.cmd` e mantenha a janela aberta enquanto usar o site. O endereço local é http://127.0.0.1:8765.

O servidor verifica a unidade Z a cada 60 segundos. Quando um arquivo muda, `direto.py` lê as bases mapeadas em `bases.py` e as metas de `metas.py`. A página verifica a versão a cada 30 segundos. A leitura dos arquivos pode levar alguns minutos.

Se a rede cair ou a importação falhar, o servidor mantém a última versão publicada e tenta novamente. Consulte a janela do servidor para ver o erro. A data na página indica a alteração mais recente entre as fontes. Cada planilha pode ter uma data diferente.

As versões anteriores de `dados.js` ficam em `historico/202612`. A pasta contém dados internos da liga. O servidor não disponibiliza essa pasta.

## Conferência

Em **Oportunidades**, escolha vendedor, indicador e dia. **Registro BeesForce** usa a data da tarefa aberta na exportação. **Próxima no cadastro** agrupa por data prevista de visita e reúne textos iguais por PDV e indicador. Uma conclusão identificada no mesmo dia ou depois retira a sugestão anterior da rota. Confira a disponibilidade no BeesForce antes da visita.

SKU/PDV, Task MKT, Task NAB, Giro, SKU Cooler, Aderência e Score 5 têm detalhes por cliente. Os demais indicadores usam totais do setor. Os nomes, dias e tarefas ficam no arquivo local de dados e nas cópias de histórico. Não publique esses arquivos.

- `python direto.py --conferir dados.js` compara as bases atuais com a publicação local e salva uma prévia em `.tools/previa.js`. Mudanças nas bases podem gerar diferenças legítimas.
- `python validar.py` verifica as rotas, os pesos, os pontos e as posições da publicação local.
- `python direto.py` força uma atualização. Evite executar ao mesmo tempo que o servidor.

A temporada está configurada para dezembro, com 15 participantes em Patos, 17 em Sousa 11 no Segmentado, 14 em Guarabira ON e 3 em Guarabira OFF. Para mudar de mês, revise os arquivos, os participantes, as regras e os títulos das páginas.

## Guarabira

As ligas ON e OFF de Guarabira usam o PDF `Liga Pau Brasil Brejo - <Mês> - <Ano>.pdf` da pasta raiz das bases. O painel lê do PDF as metas e os nomes dos vendedores. Os realizados de Faturamento e Portfólio Score 5, Task de Cerveja, Task MKT, SKU/PDV TT, Task de Match, Task de LN e Loja Ideal são calculados pelas bases com as fórmulas da liga. A Task de LN conta as tarefas validadas com LN ou Long Neck no texto. Task NAB, as coberturas Stella PG, a Tri Multipack e a Distribuição de LN usam o realizado do PDF e aparecem marcadas com PDF. Atualize o PDF para renovar esses valores. Inclua `'PAU BRASIL GUARABIRA'` em `NOMES` no `config_local.py`.

A leitura da 03.02.37 fica guardada em `.tools` e só é refeita quando o arquivo muda.

Em uma nova instalação, use Python 3.11 e `python -m pip install --no-user --target .tools -r requirements.txt`. Apenas os scripts antigos de consulta ao Power BI e a comparação isolada de metas usam `pbixray==0.15.6`.
