"""Build a blinded human-annotation workbook from the main-run perturbation logs.

    python annotation_sheet.py --logs runs/main --out annotation/anotacao.xlsx \
        --key annotation/answer_key.csv

Two sheets, both shuffled with a fixed seed:
  A_naturalidade  one text per row; perturbed turns mixed with unperturbed
                  standard turns, so the annotator cannot tell which is which.
                  Score 1-5: could a real Brazilian customer write this?
  B_sentido       original and rewritten turn side by side.
                  sim / parcial / nao: does the rewrite carry the same information
                  the agent needs (values, dates, identifiers, intent)?
The answer key (condition, operators, source) stays in a separate CSV and is not
shown to the annotator.
"""

import argparse
import csv
import glob
import json
import random
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

SEED = 2027
AGENTS = ("glm53flash", "qwen37flash", "gpt5nano")
STRATA = {  # stratum -> (condition, required operator or None, n)
    "surface": ("surface", None, 80),
    "O5": ("inference", "O5", 30),
    "O6": ("inference", "O6", 30),
    "O7": ("inference", "O7", 30),
}
N_UNPERTURBED = 30
MIN_WORDS = 4


def turns(logs: Path, cond: str):
    out = []
    for tag in AGENTS:
        for p in sorted(glob.glob(str(logs / tag / f"main-{tag}-{cond}-t[0-9].jsonl"))):
            for line in open(p, encoding="utf-8"):
                r = json.loads(line)
                if len(r["original"].split()) < MIN_WORDS or "###" in r["original"][:3]:
                    continue
                r["_src"] = f"{Path(p).stem}#turn{r['turn']}"
                out.append(r)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--logs", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--key", required=True, type=Path)
    a = ap.parse_args()
    rng = random.Random(SEED)

    used = set()
    perturbed = []
    for stratum, (cond, op, n) in STRATA.items():
        pool = [r for r in turns(a.logs, cond)
                if r["perturbed"] != r["original"] and r["_src"] not in used
                and (op is None or any(e["op"] == op for e in r["edits"]))]
        pick = rng.sample(pool, min(n, len(pool)))
        for r in pick:
            used.add(r["_src"])
            perturbed.append((stratum, r))
    plain_pool = [r for r in turns(a.logs, "standard")]
    plain = rng.sample(plain_pool, min(N_UNPERTURBED, len(plain_pool)))

    # Sheet A: naturalness, mixed and shuffled
    a_items = [("perturbed", s, r, r["perturbed"]) for s, r in perturbed] + \
              [("unperturbed", "standard", r, r["original"]) for r in plain]
    rng.shuffle(a_items)
    # Sheet B: meaning, perturbed only, shuffled
    b_items = list(perturbed)
    rng.shuffle(b_items)

    wb = Workbook()
    head = Font(bold=True, color="FFFFFF")
    fill = PatternFill("solid", fgColor="1F2937")
    wrap = Alignment(wrap_text=True, vertical="top")

    ins = wb.active
    ins.title = "Instrucoes"
    for line in [
        "Anotação de mensagens de cliente (pesquisa sobre português informal)",
        "",
        "Leia cada mensagem como se fosse um cliente escrevendo para o atendimento de uma companhia aérea pelo WhatsApp.",
        "Não tente adivinhar de onde a mensagem veio. Responda pela sua impressão de falante nativo.",
        "",
        "ABA A_naturalidade — dê uma nota de 1 a 5:",
        "  5 = escreveria assim / soa totalmente natural",
        "  4 = natural, com um detalhe estranho",
        "  3 = plausível, mas pouco comum",
        "  2 = estranho; poucas pessoas escreveriam assim",
        "  1 = artificial; nenhuma pessoa escreveria assim",
        "",
        "ABA B_sentido — compare a ORIGINAL com a REESCRITA e responda:",
        "  sim     = a reescrita tem a mesma informação de que o atendente precisa (valores, datas, códigos, o que o cliente quer)",
        "  parcial = a informação continua lá, mas ambígua ou mais difícil de recuperar",
        "  nao     = alguma informação se perdeu ou mudou",
        "  Atenção: um código digitado errado (ex.: EHGLP3 -> EHGIP3) conta como 'nao' (a informação mudou).",
        "  'mil e quinhentos' no lugar de 'R$ 1.500' ou 'depois de amanhã' no lugar de uma data conta como 'sim' se dá para recuperar o valor.",
        "",
        "Comentário é opcional. Faça primeiro a aba A inteira e só depois a aba B.",
        "Não consulte outras pessoas nem ferramentas de IA durante a anotação.",
        "Tempo estimado: ~1h para a A e ~1h para a B; pode fazer em mais de uma sessão.",
    ]:
        ins.append([line])
    ins.column_dimensions["A"].width = 130

    sa = wb.create_sheet("A_naturalidade")
    sa.append(["id", "mensagem", "nota (1-5)", "comentário (opcional)"])
    for i, (_, _, _, text) in enumerate(a_items, 1):
        sa.append([f"A{i:03d}", text, None, None])
    dv = DataValidation(type="whole", operator="between", formula1="1", formula2="5", allow_blank=True)
    sa.add_data_validation(dv)
    dv.add(f"C2:C{len(a_items) + 1}")

    sb = wb.create_sheet("B_sentido")
    sb.append(["id", "original", "reescrita", "mesma informação? (sim/parcial/nao)", "comentário (opcional)"])
    for i, (_, r) in enumerate(b_items, 1):
        sb.append([f"B{i:03d}", r["original"], r["perturbed"], None, None])
    dv2 = DataValidation(type="list", formula1='"sim,parcial,nao"', allow_blank=True)
    sb.add_data_validation(dv2)
    dv2.add(f"D2:D{len(b_items) + 1}")

    for ws, widths in ((sa, [8, 90, 12, 40]), (sb, [8, 60, 60, 20, 35])):
        for c, w in zip("ABCDE", widths):
            ws.column_dimensions[c].width = w
        for cell in ws[1]:
            cell.font, cell.fill = head, fill
        for row in ws.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = wrap
        ws.freeze_panes = "B2"

    a.out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(a.out)

    with open(a.key, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "kind", "stratum", "operators", "source"])
        for i, (kind, s, r, _) in enumerate(a_items, 1):
            ops = ";".join(sorted({e["op"] for e in r["edits"]})) if kind == "perturbed" else ""
            w.writerow([f"A{i:03d}", kind, s, ops, r["_src"]])
        for i, (s, r) in enumerate(b_items, 1):
            w.writerow([f"B{i:03d}", "perturbed", s, ";".join(sorted({e["op"] for e in r["edits"]})), r["_src"]])
    counts = {s: sum(1 for x, _ in perturbed if x == s) for s in STRATA}
    print("A items", len(a_items), "B items", len(b_items), counts)


if __name__ == "__main__":
    main()
