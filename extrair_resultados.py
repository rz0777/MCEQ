"""
extrair_resultados.py

Le os JSON *_validated.json do pacote "The Art of Repair" (Zenodo 10.5281/zenodo.15294695)
e gera UMA tabela compacta: uma linha por (benchmark, bug, configuracao de modelo).

Regra de "bug corrigido" (a mesma do notebook Tables.ipynb dos autores, estrategia A):
um bug conta como corrigido se ao menos 1 dos 10 patches gerados na iteracao 0
foi marcado como 'plausible' pela validacao (passou nos testes).

Nao roda nenhum modelo nem benchmark: so le resultados ja publicados.

Uso:
    python extrair_resultados.py --results CAMINHO/results --subset CAMINHO/benchmarks/defects4j_subset.txt
"""
import argparse
import json
import os
import re

import pandas as pd


def parse_modelo(nome):
    """Separa familia, tipo de ajuste e tamanho do conjunto de treino a partir do nome da pasta."""
    partes = nome.split("__")
    familia = partes[0]
    lora = any("lora" in p for p in partes[1:])
    tamanho = 0
    for p in partes[1:]:
        if p.endswith("K") and re.search(r"\d+", p):
            tamanho = int(re.search(r"\d+", p).group())
    if tamanho == 0:
        ajuste = "base"          # sem fine-tuning
    elif lora:
        ajuste = "lora"
    else:
        ajuste = "full"          # fine-tuning completo (sem 'lora' no nome)
    return familia, ajuste, tamanho


def tem_plausivel(entrada):
    """True se algum dos patches numerados ('0'..'9') da entrada foi 'plausible'."""
    if entrada.get("correctness") == "plausible":
        return True
    for chave, valor in entrada.items():
        if chave.isdigit() and isinstance(valor, dict):
            if valor.get("correctness") == "plausible":
                return True
    return False


def n_plausiveis(entrada):
    return sum(
        1
        for chave, valor in entrada.items()
        if chave.isdigit() and isinstance(valor, dict) and valor.get("correctness") == "plausible"
    )


def caminho_json(raiz, modelo, benchmark):
    if benchmark == "humaneval":
        return os.path.join(raiz, modelo, benchmark, f"{modelo}_results_O10_it0_validated.json")
    return os.path.join(raiz, modelo, benchmark, f"{modelo}_{benchmark}_results_FULL_it0_validated.json")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="results")
    ap.add_argument("--subset", default=None, help="benchmarks/defects4j_subset.txt (recomendado)")
    ap.add_argument("--saida", default="resultados_por_bug.csv")
    args = ap.parse_args()

    subset = None
    if args.subset:
        with open(args.subset) as f:
            subset = set(x.strip() for x in f.read().split("\n") if x.strip())

    linhas = []
    modelos = sorted(d for d in os.listdir(args.results) if os.path.isdir(os.path.join(args.results, d)))
    for modelo in modelos:
        familia, ajuste, tamanho = parse_modelo(modelo)
        for bench in ("humaneval", "defects4j"):
            p = caminho_json(args.results, modelo, bench)
            if not os.path.exists(p):
                print(f"[aviso] arquivo ausente, ignorado: {p}")
                continue
            with open(p, encoding="utf-8") as fh:
                dados = json.load(fh)["data"]
            for bug, entrada in dados.items():
                if bench == "defects4j" and subset is not None and bug not in subset:
                    continue
                linhas.append(
                    {
                        "benchmark": bench,
                        "bug": bug,
                        "modelo": modelo,
                        "familia": familia,
                        "ajuste": ajuste,
                        "tamanho_k": tamanho,
                        "corrigido": int(tem_plausivel(entrada)),
                        "n_plausiveis_de_10": n_plausiveis(entrada),
                    }
                )

    df = pd.DataFrame(linhas)
    df.to_csv(args.saida, index=False)
    print(f"\nSalvo: {args.saida}  ({len(df)} linhas)")

    # Conferencia com a tabela publicada pelos autores (Tables.ipynb, estrategia A)
    conf = (
        df.groupby(["benchmark", "modelo"])
        .agg(bugs=("bug", "nunique"), corrigidos=("corrigido", "sum"))
        .reset_index()
    )
    print("\nBugs corrigidos por modelo (compare com a tabela do notebook):")
    print(conf.to_string(index=False))


if __name__ == "__main__":
    main()
