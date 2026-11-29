# An observational reanalysis of the impact of Full Fine-Tuning vs. LoRA vs. PTM (preliminary results)

Reanálise pareada de resultados públicos (MCEQ 12576, PUC-Campinas, 2026/2). Não há coleta própria nem execução de modelos ou benchmarks.

## Como reexecutar (passo a passo)

**Requisitos:** Python 3 com `pip`. Não é necessária GPU, e nenhum modelo ou benchmark é executado: os scripts apenas leem resultados já publicados.

### 1. Baixar os dados (sem alterá-los)
1. Acesse o pacote de replicação: DOI [10.5281/zenodo.15294695](https://doi.org/10.5281/zenodo.15294695) (licença CC BY 4.0).
2. Baixe somente o arquivo `The_Art_of_Repair_-_code_data_results.zip` (cerca de 212 MB). Os arquivos de modelos, de vários GB, **não** são necessários.
3. Descompacte. Dentro da pasta `The Art of Repair` devem existir `results/` e `benchmarks/`.
4. Copie para essa mesma pasta os scripts deste repositório: `extrair_resultados.py`, `analise.py` e `estatistica_descritiva.py`. **Não edite nenhum arquivo dos dados brutos.**

### 2. Instalar as dependências
```
pip install -r requirements.txt
```

### 3. Extrair os resultados por bug
Abra o terminal **dentro** da pasta `The Art of Repair` e rode:
```
python extrair_resultados.py --results results --subset benchmarks/defects4j_subset.txt
```
No Windows, se `python` não funcionar, use `py`. Use caminhos relativos como acima: caminhos com espaços (como `The Art of Repair`) precisam estar entre aspas.

- **Saída:** `resultados_por_bug.csv`, com uma linha por (benchmark, bug, configuração), e uma tabela impressa com os bugs corrigidos por modelo.
- **Conferência:** os 42 totais impressos (21 configurações × 2 benchmarks) devem ser idênticos aos da tabela final do notebook `analysis/Tables.ipynb` dos autores. Exemplos: CodeLlama sem fine-tuning corrige 31 bugs no Defects4J e 60 no HumanEval-Java.
- **Regra usada:** um bug conta como corrigido se ao menos 1 dos 10 patches da iteração 0 foi plausível, a mesma regra da "estratégia A" do notebook.

### 4. Análise confirmatória e exploratória
Na pasta onde está o `resultados_por_bug.csv`:
```
python analise.py
```
- **Saídas:** `tabela_confirmatoria.csv` (9 testes: H1a, H1b e H2), `tabela_exploratoria.csv` (45 testes) e `figura_diferencas.png`.
- **Método:** McNemar exato pareado por bug; IC 95% por bootstrap percentil sobre os bugs (10.000 reamostragens, semente 2026); Bonferroni (α = 0,05/6 em H1 e 0,05/3 em H2).
- **Conferência:** H1a no CodeLlama deve dar +25,2 pp (IC 18,2 a 32,2); H2 no DeepSeek deve dar −13,1 pp (IC −19,2 a −7,0, p < 0,001).

### 5. Estatística descritiva (exploratória, sem inferência)
```
python estatistica_descritiva.py
```
- **Saídas:** `tabela2_descritiva_30K.csv` (a Tabela 2 do artigo), `descritiva_todas_configs.csv`, `wilcoxon_exploratorio.csv` e `figura_distribuicao.png`.
- **Conferência:** a primeira linha da Tabela 2 (CodeLlama, base) deve ser média 1,03, DP 2,78 e mediana 0 [0; 0].

### 6. Reprodutibilidade
- Os resultados são determinísticos: a única aleatoriedade é o bootstrap, com semente fixa (2026), então duas execuções dão os mesmos números.
- Registre as versões usadas com `pip freeze > requirements-lock.txt`.
- Teste final: peça a alguém de fora da equipe para clonar o repositório e seguir estes passos até obter os mesmos números do artigo.

### Problemas comuns
| Sintoma | Causa provável | Solução |
|---|---|---|
| `unrecognized arguments` | espaço no caminho sem aspas | usar caminhos relativos ou aspas |
| `FileNotFoundError` em `benchmarks/...` | terminal em outra pasta | rodar dentro de `The Art of Repair` |
| `[aviso] arquivo ausente` | configuração sem o JSON validado | conferir se o zip foi baixado por completo |
| totais zerados | estrutura dos JSON diferente da esperada | revisar `tem_plausivel()` em `extrair_resultados.py` |
| `ModuleNotFoundError` | dependências não instaladas | `pip install -r requirements.txt` |

### Observação sobre os dados
O bug `Gson-10` está ausente em 7 configurações e é excluído apenas dos pares afetados (n = 214 em vez de 215). O HumanEval-Java tem 163 bugs nos arquivos.



## Pergunta e hipóteses
- H0: π_ajustado ≤ π_base; **H1 (unilateral)**: π_ajustado > π_base, testada separadamente para fine-tuning completo (H1a) e LoRA (H1b).
- H0′: π_completo = π_LoRA; **H2 (bilateral)**: π_completo ≠ π_LoRA.
- π = proporção de bugs corrigidos (≥ 1 de 10 patches plausíveis), mesmos bugs em todas as configurações.

## Origem dos dados
- Pacote de replicação de *The Art of Repair* (Vallecillos Ruiz, Hort e Moonen, EASE 2025).
- Zenodo, DOI 10.5281/zenodo.15294695. Licença: código MIT; dados e resultados CC BY 4.0.
- Data de acesso: 25/11/2026. **Os dados brutos não são alterados.**

## Como reexecutar
1. Baixe o zip `The_Art_of_Repair_-_code_data_results.zip` (sem os modelos) e descompacte. Não altere nenhum arquivo.
2. `pip install -r requirements.txt`
3. Dentro da pasta descompactada (onde estão `results/` e `benchmarks/`):
   `python extrair_resultados.py --results results --subset benchmarks/defects4j_subset.txt`
   - Gera `resultados_por_bug.csv` e imprime os totais por modelo. Eles devem coincidir com a tabela do notebook `analysis/Tables.ipynb` dos autores (42 totais).
4. `python analise.py` (na pasta com `resultados_por_bug.csv`)
   - Gera `tabela_confirmatoria.csv`, `tabela_exploratoria.csv` e `figura_diferencas.png`. Semente do bootstrap: 2026.

## Plano (cabeçalho de `analise.py`)
- Confirmatório: Defects4J, tamanho de treino 30K, uma comparação por família (H1a, H1b, H2); McNemar exato; α = 0,05/6 por teste em H1 e 0,05/3 em H2.
- Histórico: a 1ª versão testava H1 só com o completo; base × LoRA foi movida do exploratório para o confirmatório depois de vista (alteração pós-hoc, declarada no artigo).
- Efeito: diferença pareada de proporções (pp) com IC 95% bootstrap sobre os bugs (10.000 reamostragens).
- Todo o resto (1K, 65K, HumanEval-Java, LoRA × base) é **exploratório** (54 testes contando a robustez com Wilcoxon, sem correção).
- Bug `Gson-10` ausente em 7 configurações: excluído dos pares afetados (n = 214).

## Arquivos
`extrair_resultados.py`, `analise.py`, `estatistica_descritiva.py`, `resultados_por_bug.csv`, `tabela_confirmatoria.csv`, `tabela_exploratoria.csv`, `figura_diferencas.png`.

## Estatística descritiva e robustez (exploratório)
- `python estatistica_descritiva.py` (na pasta com `resultados_por_bug.csv`) gera `descritiva_todas_configs.csv`, `tabela2_descritiva_30K.csv`, `wilcoxon_exploratorio.csv` e `figura_distribuicao.png`.
- Variável: nº de patches plausíveis entre os 10 por bug (0 a 10). Mede frequência, não capacidade de corrigir o bug.
- Wilcoxon pareado nos mesmos 9 pares do confirmatório: **exploratório, sem correção** (soma 9 testes aos 45 exploratórios: 54).
