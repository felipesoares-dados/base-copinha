# Potencial da base: o que os garotos que chegaram longe já mostravam na Copinha

Projeto de ciência de dados sobre **como identificar cedo os garotos da base que vão chegar longe**, usando a Copa São Paulo de Futebol Júnior (Copinha) como vitrine comum a todos os clubes.

**Pergunta de mercado:** olhando só o que se via na Copinha (idade, minutos, time, fase, gols, seleção de base), dá para separar quem depois virou titular na elite? E quem da Copinha 2027 tem esse perfil?

| Frente | Situação (21/12/2026) |
|---|---|
| **Copinha de todos os clubes** | **Pronto:** 2.293 jogos de 2015 a 2026 (todas as fases), 17.310 garotos, modelo validado no tempo |
| **Base do Cruzeiro** (estudo de caso) | Pronto: contratados para a base x formados no clube; seleção de base |
| **Pré-lista 2027** | **Pronta:** 3.575 garotos com nota e o "por quê" (planilha e painel de observação locais); teste ao vivo na Copinha (2 a 25/01/2027) |

> **Projetos irmãos:** o scouting por perfil do profissional (Artur Jorge, contratações, API-Football) fica em [contratacoes-cruzeiro](https://github.com/felipesoares-dados/contratacoes-cruzeiro). Os métodos testados em dados de evento (xA, modelo de jogo, ranking por posição) ficam em [statsbomb-analise](https://github.com/felipesoares-dados/statsbomb-analise).

**Critério de "chegou longe":** titular (15+ jogos numa temporada) num clube da Série A ou de um país forte da Europa. Japão, Ucrânia e mercados parecidos **não** contam como sucesso. A definição é ajustável e está no código.

## Painel da Copinha

**[Painel interativo](https://felipesoares-dados.github.io/base-copinha/painel/)**, em linguagem simples e sem nome de garoto. Abre direto no navegador.

| Aba | O que dá para fazer |
|---|---|
| Quem chega longe | Ver nove fatores (fase, clube, minutos, gols, idade...) e montar um perfil de garoto |
| Procurar um clube | Ver a campanha de 345 clubes de 2017 a 2026 e comparar dois |
| Seleção de base | Comparar quem jogou e quem não jogou pela seleção, entre os garotos que passaram pela base do Cruzeiro |
| Base do Cruzeiro | Comparar quem já estava no clube com os contratados para a base |

- **Só totais:** o painel não cita nenhum garoto pelo nome.
- **Correção de fase (23/12/2026):** em 19 campanhas de 2017 e 2018 falta a escalação de um jogo no ogol, e o estudo registrava uma fase menor que a real (116 dos 9.867 garotos). Agora a fase vem dos títulos dos jogos, no painel, no Passo 04 e no modelo. O resultado quase não mudou: nenhuma nota da pré-lista variou mais de 0,8 ponto.

## Resultado principal: o modelo ampliado e a pré-lista 2027

**Copinha ampliada** ([Passo_04](notebooks/Passo_04_copinha_modelo_ampliado.ipynb))
- **Alvo:** chegar longe **em até 3 temporadas** depois da última Copinha (mesma janela para todas as edições, para as recentes não saírem prejudicadas).
- **Validação no tempo:** treino nas Copinhas de 2017–2020 (6.095 garotos), teste em 2022–2023 (3.772 garotos, 4,3% chegaram longe).
- **Um garoto = um número do ogol:** o ogol muda o apelido no link de jogo para jogo (o mesmo garoto aparecia com 2 ou 3 apelidos diferentes); a tabela junta tudo pelo número do jogador (corrigido em 21/12: eram 19.182 linhas para 17.310 garotos).

| Modelo (teste 2022–2023) | AUC | AUPRC | Chegaram longe entre os 10% mais indicados |
|---|---|---|---|
| Modelo burro (todos com a mesma chance) | 0,500 | 0,043 | 4,3% |
| Só a força recente do clube na Copinha | 0,765 | 0,153 | 19,0% |
| Logística com os sinais do Passo 01 | 0,797 | 0,331 | 23,3% |
| **Logística com os sinais novos** | **0,811** | **0,306** | **23,5% (5,5x a média)** |
| Árvores com reforço, sinais novos | 0,800 | 0,312 | 23,3% |

- Os sinais novos (força do clube, % dos minutos do time, assistências, jogos profissionais antes) somam **+0,014 de AUC** (intervalo de 95%: −0,002 a +0,031; ganham em 94% das reamostragens). No topo da lista os dois acertam quase igual.
- **AUPRC** (só olha para quem chegou longe): o modelo faz 0,306, 7 vezes o sorteio. Por ela, os sinais do Passo 01 ficam um pouco à frente, mas a diferença cabe na sorte (intervalo de 95%: −0,077 a +0,027).
- **Balancear as classes não ajudou:** com `class_weight`, oversampling e SMOTE o acerto fica igual, e com undersampling cai. Todos exageram a chance: dizem de 81% a 89% para os 10% mais indicados, quando chegam de 20% a 25%. O modelo ficou sem balancear.
- **Não é sorte:** 200 modelos treinados com o desfecho embaralhado não passaram de 0,75.
- **Calibração boa:** no grupo de maior nota o modelo previa 24,1% e chegaram 21,2% (um pouco otimista no topo).
- **O clube pesa muito:** de 1% (clube que não jogou as 2 Copinhas anteriores) a 18% (clube que costuma ir longe). Por isso a pré-lista tem uma aba só com garotos **de fora da Série A**.

![Copinha: taxas por sinal](relatorios/imagens/copinha_ampliada_taxas.png)

![Pré-lista 2027: fora da Série A](relatorios/imagens/copinha_pre_lista_garimpo.png)

## Resultados anteriores

**Copinha, primeira versão: fases finais de 2018 a 2023** ([Passo_01](notebooks/Passo_01_copinha_quem_chega_longe.ipynb))
- *Versão antiga, mantida como registro:* ela ainda conta parte dos garotos duas vezes (o mesmo número do ogol com apelidos diferentes no link); o Passo 04 já corrige isso.
- 4.439 garotos das fases finais de 2018 a 2023; 13% viraram titular (15+ jogos numa temporada) na Série A ou na Europa forte.
- Só com o que se via no torneio (idade, minutos, time, fase), o modelo separa quem chega longe com AUC **0,78** (modelo burro 0,50).
- **Validação no tempo:** treinado em 2018–2020, prevê 2022–2023 com AUC 0,77; os 10% mais indicados chegaram longe 4 vezes mais (41,5% x 10,4%).
- **Vazamento achado e retirado:** a altura vem do perfil atual e está vazia em 45% de quem não chegou x 6% de quem chegou; usar o vazio "melhorava" o AUC para 0,83 com informação do futuro.

**Base do Cruzeiro: os contratados avançam?** ([Passo_02](notebooks/Passo_02_base_do_cruzeiro_contratados_x_formados.ipynb))
- Grupo A, contratados para a base na gestão Pedrinho (49): 32 chegaram para o sub-17 e nenhum estreou; dos 17 que chegaram para o sub-20, 2 estrearam.
- Grupo B, já estavam no clube com 10+ jogos no sub-20 (83): 4 viraram titular, 9 estrearam e 11 foram relacionados.
- Os grupos não são iguais (idade, categoria, tempo de exposição: mediana de 19 meses x 31), por isso a comparação é separada por categoria.

**Seleção de base é sinal de sucesso?** ([Passo_03](notebooks/Passo_03_selecao_de_base.ipynb))
- Dos garotos que saíram da base do Cruzeiro até 2023 e **jogaram por seleção de base**, **38%** (5 de 13) estão hoje na Série A ou numa liga forte da Europa com 5+ jogos, contra **7%** (21 de 286) dos que não foram à seleção (teste exato de Fisher, p = 0,003).
- Na geração 2024–2026 o padrão se repete: 16% contra 3% (p = 0,036).

![Seleção de base x onde está hoje](relatorios/imagens/base_selecao_de_base.png)

## Próximos passos

1. Conferir a regra de idade de 2027 no regulamento da FPF (nos dados, toda edição aceitou nascidos a partir de ano − 21: para 2027, 2006).
2. Durante a Copinha 2027: atualizar a pré-lista com os garotos realmente inscritos.
3. Nas temporadas 2027–2029: medir quantos da pré-lista chegaram longe (o teste de verdade).

**Painel de observação (local):** `scripts/painel_observacao.py` gera uma página HTML que abre com dois cliques: filtros por setor, posição, ano de nascimento e "fora da Série A", busca por nome ou clube, cartões ordenados pela chance com o "por quê", ficha de cada Copinha do garoto e uma lista ★ que vira CSV. Tem nomes, por isso fica fora do repositório.

## Estrutura

```
├── README.md                 <- este arquivo (visão de portfólio)
├── requirements.txt
├── dados/                    <- fora do repositório público
│   ├── brutos/
│   │   ├── copinha/          <- jogos, escalações e perfis da Copinha (ogol; caches .jsonl retomáveis)
│   │   ├── historico/        <- base do Cruzeiro 2018–2023 (elenco, transferências, perfis, carreira)
│   │   ├── ogol_jogos_base/  <- jogo a jogo dos garotos da base 2024–2026
│   │   └── selecoes/         <- jogos por seleção (página "equipes" do ogol)
│   ├── manuais/              <- grupos da base, contratados para a base, sucessos conferidos
│   └── tratados/             <- tabelas prontas para os notebooks (copinha_jogadores.csv...)
├── notebooks/
│   ├── Passo_01 ... Passo_04 <- análises numeradas (gerados por scripts/construir_notebooks.py)
│   └── src/                  <- config, auxiliares, graficos e copinha_modelo (variáveis, modelos, pré-lista)
├── referencias/
│   └── diario_do_projeto.md  <- decisões da base e da Copinha
├── relatorios/               <- planilhas de resultado; imagens/ com as figuras do README
└── scripts/                  <- coleta (ogol_*.py) e cálculo (copinha_onde_esta.py, calcular_base.py...)
```

| Notebook | O que mostra |
|---|---|
| Passo_01 | Copinha 2018–2023: nulos, vazamento da altura, modelo x modelo burro, validação no tempo |
| Passo_02 | Base do Cruzeiro: contratados para o sub-17/sub-20 x formados no clube, escada até o profissional, com nomes |
| Passo_03 | Seleção de base x onde os garotos estão hoje |
| **Passo_04** | **Copinha ampliada 2015–2026: modelo validado no tempo, teste de sorte, calibração e pré-lista 2027** |

`calcular_metricas.py`, `ogol_jogos.py` e `ogol_valor_mercado.py` são **cópias** dos scripts do projeto irmão, usadas só pelas funções que os scripts da base importam. O `ogol_selecoes.py` lê os contratados e os elencos do Artur no projeto irmão e copia o resultado para lá.
A régua de "Série A" vem de `jogos_serie_a.parquet`, do meu projeto de previsão do Brasileirão (repositório privado).

## Como rodar

```powershell
pip install -r requirements.txt
python -X utf8 scripts\construir_notebooks.py          # recria os notebooks
python -X utf8 -E scripts\executar_notebooks.py        # executa e salva as saídas
python -X utf8 scripts\ogol_copinha.py tudo            # coleta incremental (pode parar e retomar)
python -X utf8 scripts\copinha_onde_esta.py            # (Passo 01, só fases finais) não rodar de novo sem filtrar as fases: ver diário 20/12
python -X utf8 scripts\copinha_tabela_ampliada.py      # tabela ampliada: todas as fases 2015-2026, gols, assistências, placar no gol
python -X utf8 scripts\painel_observacao.py            # painel de observação 2027 (HTML local com nomes; não vai para o GitHub)
```

## Fontes e limites

- Coleta só do ogol (páginas públicas, respeitando o robots.txt, pausa de 3 s). A API-Football quase não tem a Copinha (2025: 304 jogadores).
- Na base não existe estatística individual pública (passes, duelos). O modelo usa trajetória, idade, seleção, minutos, fase e time.
- Garotos de 2024 a 2026 ainda são novos demais para o desfecho: entram como lista de observação, não como teste.
- O modelo diz **onde olhar primeiro**, não quem é bom: mesmo entre os 10% mais indicados, 3 de cada 4 não chegam em 3 temporadas.

Autor: Felipe (estudos de ciência de dados).
