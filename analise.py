"""
analise.py  --  analise do protocolo (Art of Repair: base x fine-tuning completo x LoRA)

Entrada : resultados_por_bug.csv (gerado por extrair_resultados.py)
Saidas  : tabela_confirmatoria.csv, tabela_exploratoria.csv, figura_diferencas.png (+ impressao no terminal)

Plano (registrar no protocolo):
  Benchmark principal : Defects4J (subconjunto dos autores)
  Tamanho de treino   : 30K (o do meio, regra fixa; 1K e 65K sao exploratorios)
  H1a (unilateral) : fine-tuning COMPLETO corrige MAIS bugs que o modelo base (mesma familia)
  H1b (unilateral) : fine-tuning LoRA corrige MAIS bugs que o modelo base (mesma familia)
  H2  (bilateral)  : fine-tuning completo e LoRA (mesmo tamanho) corrigem proporcoes DIFERENTES
  Teste           : McNemar exato (binomial sobre os pares discordantes), pareado por bug
  Alfa            : H1 = 0,05 / 6 testes (3 familias x 2 tipos) ; H2 = 0,05 / 3 testes (3 familias)
  Efeito e IC     : diferenca de proporcoes (pontos percentuais) + IC95% bootstrap sobre os bugs, semente 2026
  Bugs ausentes em um dos dois arquivos do par sao excluidos daquele par (caso completo).

Historico (declarar no artigo): a 1a versao deste script testava H1 apenas com o fine-tuning completo;
base x LoRA (30K) estava no bloco exploratorio e foi movida para o confirmatorio para refletir H1 como
formulada pela equipe ("modelos com fine-tuning"). Alteracao feita depois de ver os resultados.
"""
import numpy as np
import pandas as pd
from scipy.stats import binomtest
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

SEMENTE = 2026
N_BOOT = 10000
ALFA_GLOBAL = 0.05
FAMILIAS = ["CodeLlama-7b-Instruct-hf", "Meta-Llama-3.1-8B-Instruct", "deepseek-coder-6.7b-instruct"]


def nome(familia, ajuste, tam):
    if ajuste == "base":
        return familia
    return f"{familia}__1epoch__{'lora__' if ajuste == 'lora' else ''}{tam}K"


def compara(df, bench, a, b, alternativa):
    """Compara configuracao a (referencia) com b. Retorna dict com resultado (dif = b - a)."""
    d = df[df.benchmark == bench]
    pa = d[d.modelo == a].set_index("bug")["corrigido"]
    pb = d[d.modelo == b].set_index("bug")["corrigido"]
    bugs = pa.index.intersection(pb.index)
    x, y = pa.loc[bugs].to_numpy(), pb.loc[bugs].to_numpy()
    n = len(bugs)
    so_b = int(((y == 1) & (x == 0)).sum())   # corrigidos so por b
    so_a = int(((x == 1) & (y == 0)).sum())   # corrigidos so por a
    disc = so_a + so_b
    p = binomtest(so_b, disc, 0.5, alternative=alternativa).pvalue if disc > 0 else 1.0
    dif = (y.mean() - x.mean()) * 100
    rng = np.random.default_rng(SEMENTE)
    idx = rng.integers(0, n, size=(N_BOOT, n))
    boots = (y[idx].mean(axis=1) - x[idx].mean(axis=1)) * 100
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return dict(benchmark=bench, referencia=a, comparado=b, n_bugs=n,
                corrigidos_ref=int(x.sum()), corrigidos_comp=int(y.sum()),
                so_comparado=so_b, so_referencia=so_a, dif_pp=round(dif, 1),
                ic95_inf=round(lo, 1), ic95_sup=round(hi, 1),
                p_valor=p, alternativa=alternativa)


def main():
    df = pd.read_csv("resultados_por_bug.csv")
    alfa = {"H1a": ALFA_GLOBAL / 6, "H1b": ALFA_GLOBAL / 6, "H2": ALFA_GLOBAL / 3}

    # ---------- CONFIRMATORIO (definido no protocolo) ----------
    linhas = []
    for h, (aj_ref, aj_comp, alt) in {"H1a": ("base", "full", "greater"),
                                      "H1b": ("base", "lora", "greater"),
                                      "H2": ("full", "lora", "two-sided")}.items():
        for f in FAMILIAS:
            r = compara(df, "defects4j", nome(f, aj_ref, 30 if aj_ref != "base" else 0),
                        nome(f, aj_comp, 30), alt)
            r.update(hipotese=h, familia=f, alfa=alfa[h])
            linhas.append(r)
    conf = pd.DataFrame(linhas)
    conf["rejeita_H0"] = conf["p_valor"] < conf["alfa"]
    conf["p_valor"] = conf["p_valor"].map(lambda v: float(f"{v:.3g}"))
    conf["alfa"] = conf["alfa"].round(4)
    conf.to_csv("tabela_confirmatoria.csv", index=False)
    print("\n=== CONFIRMATORIO (Defects4J, 30K) | alfa: H1a/H1b = 0,0083 ; H2 = 0,0167 ===")
    print(conf[["hipotese", "familia", "n_bugs", "corrigidos_ref", "corrigidos_comp",
                "so_referencia", "so_comparado", "dif_pp", "ic95_inf", "ic95_sup",
                "p_valor", "rejeita_H0"]].to_string(index=False))

    # ---------- EXPLORATORIO (fora do protocolo) ----------
    exp = []
    for bench in ("defects4j", "humaneval"):
        for f in FAMILIAS:
            for tam in (1, 30, 65):
                if bench == "defects4j" and tam == 30:
                    continue  # ja no confirmatorio
                for ajuste in ("full", "lora"):
                    r = compara(df, bench, nome(f, "base", 0), nome(f, ajuste, tam), "greater")
                    r.update(hipotese=f"EXP base<{ajuste}{tam}K", familia=f)
                    exp.append(r)
                r = compara(df, bench, nome(f, "full", tam), nome(f, "lora", tam), "two-sided")
                r.update(hipotese=f"EXP completo!=LoRA {tam}K", familia=f)
                exp.append(r)
    expdf = pd.DataFrame(exp)
    expdf["p_valor"] = expdf["p_valor"].map(lambda v: float(f"{v:.3g}"))
    expdf.to_csv("tabela_exploratoria.csv", index=False)
    print(f"\n[exploratorio] {len(expdf)} testes adicionais salvos em tabela_exploratoria.csv "
          f"(sem correcao; reportar quantos foram feitos e ler como descritivos)")

    # ---------- FIGURA (1 coluna do template ACM): diferencas pareadas com IC95% ----------
    # H1a: completo - base ; H1b: LoRA - base ; H2: LoRA - completo (positivo = 2o grupo melhor)
    rotulo = {"CodeLlama-7b-Instruct-hf": "CodeLlama", "Meta-Llama-3.1-8B-Instruct": "Llama 3.1",
              "deepseek-coder-6.7b-instruct": "DeepSeek"}
    marcador = {"H1a": "o", "H1b": "^", "H2": "s"}
    fig, ax = plt.subplots(figsize=(3.3, 3.1))
    pos, rot = [], []
    y = 0
    for h in ("H1a", "H1b", "H2"):
        for _, r in conf[conf.hipotese == h].iterrows():
            ax.errorbar(r.dif_pp, y, xerr=[[r.dif_pp - r.ic95_inf], [r.ic95_sup - r.dif_pp]],
                        fmt=marcador[h], color="black", capsize=3, ms=4, lw=1)
            pos.append(y)
            rot.append(f"{h} {rotulo[r.familia]}")
            y += 1
        y += 0.6
    ax.axvline(0, color="gray", lw=0.8)
    ax.set_yticks(pos)
    ax.set_yticklabels(rot, fontsize=7)
    ax.tick_params(axis="x", labelsize=7)
    ax.invert_yaxis()
    ax.set_xlabel("diferença pareada (pp de bugs corrigidos)", fontsize=7)
    plt.tight_layout()
    plt.savefig("figura_diferencas.png", dpi=300)
    print("figura_diferencas.png salva")


if __name__ == "__main__":
    main()
