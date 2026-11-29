"""
estatistica_descritiva.py -- estatistica descritiva ampliada (EXPLORATORIA, fora do plano confirmatorio)

Entrada : resultados_por_bug.csv (gerado por extrair_resultados.py)
Saidas  : descritiva_todas_configs.csv, tabela2_descritiva_30K.csv, wilcoxon_exploratorio.csv,
          figura_distribuicao.png (+ impressao no terminal)

Variavel: n_plausiveis_de_10 = quantos dos 10 patches de um bug passaram nos testes (0 a 10).
ATENCAO: essa contagem mede a FREQUENCIA de patches plausiveis nas 10 amostras (e depende da diversidade
das saidas, pois patches repetidos contam varias vezes), nao a capacidade de corrigir o bug. A medida
principal do estudo continua sendo 'corrigido' (>= 1 patch plausivel), usada nos testes de McNemar.
"""
import numpy as np
import pandas as pd
from scipy import stats
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

SEMENTE = 2026
N_BOOT = 10000
FAMILIAS = ["CodeLlama-7b-Instruct-hf", "Meta-Llama-3.1-8B-Instruct", "deepseek-coder-6.7b-instruct"]
ROTULO = {"CodeLlama-7b-Instruct-hf": "CodeLlama", "Meta-Llama-3.1-8B-Instruct": "Llama 3.1",
          "deepseek-coder-6.7b-instruct": "DeepSeek"}
NOME_AJ = {"base": "base", "full": "completo", "lora": "LoRA"}


def nome(f, aj, tam=30):
    return f if aj == "base" else f"{f}__1epoch__{'lora__' if aj == 'lora' else ''}{tam}K"


def resumo(x):
    """Metricas descritivas de um vetor de contagens (0..10) por bug."""
    x = np.asarray(x, dtype=float)
    res = x[x > 0]
    q1, med, q3 = np.percentile(x, [25, 50, 75])
    rq1, rmed, rq3 = np.percentile(res, [25, 50, 75]) if len(res) else (np.nan,) * 3
    return dict(
        n=len(x), media=x.mean(), dp=x.std(ddof=1), mediana=med, q1=q1, q3=q3, iiq=q3 - q1,
        minimo=x.min(), maximo=x.max(), assimetria=stats.skew(x),
        pct_zero=100 * (x == 0).mean(), pct_corrigido=100 * (x > 0).mean(), pct_10de10=100 * (x == 10).mean(),
        n_corrigidos=int((x > 0).sum()),
        media_entre_corrigidos=res.mean() if len(res) else np.nan,
        mediana_entre_corrigidos=rmed, q1_entre_corrigidos=rq1, q3_entre_corrigidos=rq3,
    )


def wilcoxon_pareado(df, bench, a, b):
    d = df[df.benchmark == bench]
    pa = d[d.modelo == a].set_index("bug")["n_plausiveis_de_10"]
    pb = d[d.modelo == b].set_index("bug")["n_plausiveis_de_10"]
    bugs = pa.index.intersection(pb.index)
    x, y = pa.loc[bugs].to_numpy(float), pb.loc[bugs].to_numpy(float)
    dif = y - x
    nz = dif[dif != 0]
    if len(nz) == 0:
        return None
    w = stats.wilcoxon(x, y, zero_method="wilcox", alternative="two-sided")
    r = stats.rankdata(np.abs(nz))
    wp, wn = r[nz > 0].sum(), r[nz < 0].sum()
    rb = (wp - wn) / (wp + wn)                          # correlacao rank-biserial (pareada)
    rng = np.random.default_rng(SEMENTE)
    idx = rng.integers(0, len(dif), size=(N_BOOT, len(dif)))
    boots = dif[idx].mean(axis=1)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    sw_p = stats.shapiro(dif).pvalue if len(dif) >= 3 else np.nan
    return dict(n_bugs=len(bugs), media_ref=x.mean(), media_comp=y.mean(), dif_media=dif.mean(),
                ic95_inf=lo, ic95_sup=hi, pares_diferentes=len(nz), W=w.statistic, p_wilcoxon=w.pvalue,
                rank_biserial=rb, shapiro_p_diferencas=sw_p)


def main():
    df = pd.read_csv("resultados_por_bug.csv")

    # ---- 1) descritiva de TODAS as configuracoes (21 x 2 benchmarks)
    linhas = []
    for (bench, modelo), g in df.groupby(["benchmark", "modelo"]):
        r = resumo(g["n_plausiveis_de_10"])
        r.update(benchmark=bench, modelo=modelo, familia=g["familia"].iloc[0], ajuste=g["ajuste"].iloc[0],
                 tamanho_k=int(g["tamanho_k"].iloc[0]))
        linhas.append(r)
    todas = pd.DataFrame(linhas)
    cols = ["benchmark", "familia", "ajuste", "tamanho_k", "n", "n_corrigidos", "pct_corrigido", "media", "dp",
            "mediana", "q1", "q3", "iiq", "minimo", "maximo", "assimetria", "pct_zero", "pct_10de10",
            "media_entre_corrigidos", "mediana_entre_corrigidos", "q1_entre_corrigidos", "q3_entre_corrigidos"]
    todas[cols].round(2).to_csv("descritiva_todas_configs.csv", index=False)

    # ---- 2) Tabela 2: Defects4J, 30K (as mesmas 9 configuracoes do confirmatorio)
    t2 = []
    for f in FAMILIAS:
        for aj in ("base", "full", "lora"):
            g = df[(df.benchmark == "defects4j") & (df.modelo == nome(f, aj))]
            r = resumo(g["n_plausiveis_de_10"])
            t2.append(dict(familia=ROTULO[f], ajuste=NOME_AJ[aj], **r))
    t2 = pd.DataFrame(t2)
    t2.round(2).to_csv("tabela2_descritiva_30K.csv", index=False)
    pd.set_option("display.width", 250)
    print("\n=== DESCRITIVA (Defects4J, 30K) ===")
    print(t2[["familia", "ajuste", "n", "n_corrigidos", "pct_corrigido", "media", "dp", "mediana", "iiq",
              "pct_zero", "pct_10de10", "media_entre_corrigidos", "mediana_entre_corrigidos",
              "q1_entre_corrigidos", "q3_entre_corrigidos", "assimetria"]].round(2).to_string(index=False))

    # ---- 3) Wilcoxon pareado sobre a contagem (EXPLORATORIO, mesmos 9 pares do confirmatorio)
    wl = []
    for h, (ar, ac) in {"H1a": ("base", "full"), "H1b": ("base", "lora"), "H2": ("full", "lora")}.items():
        for f in FAMILIAS:
            r = wilcoxon_pareado(df, "defects4j", nome(f, ar), nome(f, ac))
            r.update(comparacao=h, familia=ROTULO[f])
            wl.append(r)
    wl = pd.DataFrame(wl)
    wl.round(4).to_csv("wilcoxon_exploratorio.csv", index=False)
    print("\n=== WILCOXON PAREADO sobre n_plausiveis_de_10 (exploratorio; dif = comparado - referencia) ===")
    print(wl[["comparacao", "familia", "n_bugs", "media_ref", "media_comp", "dif_media", "ic95_inf", "ic95_sup",
              "pares_diferentes", "p_wilcoxon", "rank_biserial", "shapiro_p_diferencas"]].round(4).to_string(index=False))

    # ---- 4) Figura: distribuicao de bugs por faixa de patches plausiveis (1 coluna do template)
    faixas = [("0 (não corrigido)", lambda v: v == 0, "white"), ("1 a 3", lambda v: (v >= 1) & (v <= 3), "#bdbdbd"),
              ("4 a 9", lambda v: (v >= 4) & (v <= 9), "#737373"), ("10 de 10", lambda v: v == 10, "black")]
    fig, ax = plt.subplots(figsize=(3.3, 3.0))
    pos, rot, y = [], [], 0
    for f in FAMILIAS:
        for aj in ("base", "full", "lora"):
            v = df[(df.benchmark == "defects4j") & (df.modelo == nome(f, aj))]["n_plausiveis_de_10"].to_numpy()
            esq = 0
            for k, (lab, fn, cor) in enumerate(faixas):
                p = 100 * fn(v).mean()
                ax.barh(y, p, left=esq, color=cor, edgecolor="black", linewidth=0.5,
                        label=lab if (f == FAMILIAS[0] and aj == "base") else None)
                esq += p
            pos.append(y)
            rot.append(f"{ROTULO[f]} {NOME_AJ[aj]}")
            y += 1
        y += 0.5
    ax.set_yticks(pos)
    ax.set_yticklabels(rot, fontsize=7)
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.tick_params(axis="x", labelsize=7)
    ax.set_xlabel("% dos bugs, por nº de patches plausíveis (de 10)", fontsize=7)
    ax.legend(fontsize=6, ncol=4, loc="upper center", bbox_to_anchor=(0.45, -0.17), frameon=False,
              handlelength=1, columnspacing=0.8)
    plt.tight_layout()
    plt.savefig("figura_distribuicao.png", dpi=300)
    print("\nfiguras e tabelas salvas")


if __name__ == "__main__":
    main()
