# -*- coding: utf-8 -*-
"""
Gera boletos-fornecedores-YYYY-MM.json para todos os meses do ledger.
Varre TODAS as contas bancárias: boletos, PIX a fornecedores, SISPAG, títulos Inter.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

try:
    import fitz
except ImportError:
    import pymupdf as fitz

ROOT = Path(r"E:\PROJETOS-CURSOR\RAZAO-CONTADOR")
DATA = ROOT / "client" / "public" / "data"
COMPROV_DIR = DATA / "comprovantes"
TMP_TITLES = ROOT / "tmp_ocr_work"

BANK_SHORT = {
    "bb-847-8": "Banco do Brasil",
    "inter-9908006-0": "Banco Inter",
    "bnb-119424-3": "BNB",
    "itau-29660-2": "Itaú 29660-2",
    "itau-57563-6": "Itaú 57563-6",
    "itau-31689-7": "Itaú 31689-7",
    "itau-05068-7": "Itaú 05068-7",
    "itau-33489-0": "Itaú 33489-0",
    "mercadopago": "Mercado Pago",
}

NON_SUPPLIER = re.compile(
    r"ALELO|EQUATORIAL|VIRTEX|ALTERDATA|HOME CONTABILIDADE|IMOVEIS VENEZA|"
    r"LUIZ CARLOS|BANCO DO BRASIL S/A|BANCO INTER SA|TELECOM|G3 TELECOM|"
    r"RECEITA FEDERAL|AGUAS (?:DE )?TERESINA|TIM S/A|FGTS|GOV PI|DARF|"
    r"ROGERIO SILVA|RONALDO LEAO|PRO-LABORE|PENSAO|ALLIANZ|SEGUROS",
    re.I,
)

PAYEE_ALIASES = [
    ("ATHENA SECURITIZADORA", "IBRAP"),
    ("HD FERRAGENS E MADEIRAS", "HD FERRAGENS PARA MOVEIS"),
    ("LAGE E RENZETTI", "LAGE RENZETTI"),
    ("KITSUL", "KITSUL"),
    ("METALFIXE", "METALFIXE"),
    ("METALSUL", "METALSUL"),
    ("ROMETAL", "ROMETAL"),
    ("PLACAS DO BRASIL", "PLACAS DO BRASIL"),
    ("EUCATEX", "EUCATEX"),
    ("STARRETT", "STARRETT"),
    ("AFO MOVEIS", "AFO"),
]

KNOWN_SUPPLIERS = re.compile(
    r"PLACAS|UNA LTDA|HD FERRAGENS|KITSUL|LAGE|RENZETTI|METALFIXE|METALSUL|"
    r"ROMETAL|STARRETT|EUCATEX|AFO MOVEIS|IBRAP|ATHENA|TABONE|IBYTE|"
    r"SISPAG FORNECEDORES|FORNECEDOR",
    re.I,
)

DATE_RE = re.compile(r"^\d{2}/\d{2}/\d{4}$")
MONEY_RE = re.compile(r"^\d{1,3}(?:\.\d{3})*,\d{2}$")
NUM_RE = re.compile(r"^\d+[/\-]?\d*$")

SKIP_ALTERDATA = {
    "Alterdata Tecnologia em Informática", "Alterdata Tecnologia em Inform�tica",
    "Relatório Geral de contas a Receber / Pagar", "Relat�rio Geral de contas a Receber / Pagar",
    "Emissão:", "Emiss�o:", "Página", "P�gina", "Título", "T�tulo", "Forma Pagto",
    "Emissão", "Emiss�o", "Número", "N�mero", "Vencimento", "Valor", "Outros*",
    "Valor da", "Baixa", "Diferença Tipo Prev.", "Diferen�a Tipo Prev.", "Dt. Baixa", "Emp.",
    "Pagar", "Receber", "Total Aberto (Previsão)", "Total Aberto (Previs�o)", "Total Aberto",
    "Total Baixado", "Total Bruto dos Títulos Baixados", "Total Bruto dos T�tulos Baixados",
    "Total Diferença dos Títulos Baixados", "Total Diferen�a dos T�tulos Baixados", "Total Geral",
    "BANCO DO BRASI", "BANCO DO BRASIL",
}


def parse_br(s):
    return float(str(s).strip().replace(".", "").replace(",", "."))


def parse_date_br(s):
    d, m, y = s.split("/")
    return f"{y}-{m}-{d}"


def norm_name(s):
    s = (s or "").upper()
    for a, b in [
        ("Á", "A"), ("À", "A"), ("Â", "A"), ("Ã", "A"), ("É", "E"), ("Ê", "E"),
        ("Í", "I"), ("Ó", "O"), ("Ô", "O"), ("Õ", "O"), ("Ú", "U"), ("Ç", "C"),
    ]:
        s = s.replace(a, b)
    s = re.sub(r"[^A-Z0-9 ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def name_tokens(s):
    stops = {"DE", "DA", "DO", "DOS", "DAS", "E", "PARA", "LTDA", "S", "A", "ME", "SA"}
    return [t for t in norm_name(s).split() if len(t) >= 3 and t not in stops]


def names_match(a, b):
    ta, tb = set(name_tokens(a)), set(name_tokens(b))
    if not ta or not tb:
        return False
    if ta & tb:
        return True
    na, nb = norm_name(a), norm_name(b)
    return na[:8] in nb or nb[:8] in na


def effective_payee(payee):
    u = (payee or "").upper()
    for needle, alias in PAYEE_ALIASES:
        if needle in u:
            return alias
    return payee


def classify_tipo(payee, forma, desc=""):
    blob = f"{payee or ''} {desc or ''}"
    if re.search(r"MADEPINUS|FALCAO\s*&?\s*FRAZAO|10\.876\.822", blob, re.I):
        return "transferencia"
    if re.search(r"RONALDO MELO|LILIA MARIA|VIVIANE RODRIGUES|ROGERIO SILVA", blob, re.I):
        return "pessoal"
    if re.search(r"ALLIANZ|SEGUROS", blob, re.I):
        return "seguro"
    if re.search(r"ICMS|RECEITA FEDERAL|CEF MATRIZ|FGTS|DARF|GOV PI|IMPOSTO", blob, re.I):
        return "imposto"
    if NON_SUPPLIER.search(blob):
        return "consumo"
    if forma in ("boleto", "sispag") or KNOWN_SUPPLIERS.search(blob):
        return "fornecedor"
    if forma == "pix":
        return "pix_diversos"
    return "outros"


def detect_forma(desc):
    d = (desc or "").lower()
    if "sispag" in d and "fornecedor" in d:
        return "boleto"  # SISPAG FORNECEDORES = boleto via SISPAG
    if "sispag" in d:
        return "sispag"
    if "pix" in d:
        return "pix"
    if "boleto" in d or "titulo" in d or "título" in d:
        return "boleto"
    if "pagto conta" in d or "pgto conta" in d or "pagamento conta" in d or d.startswith("pagamentos aguas"):
        return "conta_consumo"
    if "imposto" in d or "arrec" in d or re.match(r"pagamentos\s+(sefaz|receita fed|cef matriz)", d):
        return "imposto"
    if "ted" in d or "doc " in d:
        return "ted"
    return "outro"


def extract_payee(entry):
    if entry.get("counterparty"):
        return entry["counterparty"].strip()
    desc = entry.get("description") or ""
    for pat in [
        r"Pagamento de Boleto\s+(.+)$",
        r"Pagamento de Titulo\s*-?\s*(?:Inter:\s*)?(.+)$",
        r"Pix - Enviado\s+\d{2}/\d{2}\s+\d{2}:\d{2}\s+(.+)$",
        r"Pix - Enviado\s+(.+)$",
        r"PIX ENVIADO\s+(.+)$",
        r"Pix enviado\s+(.+)$",
        r"SISPAG FORNECEDORES\s*-?\s*(.+)$",
        r"SISPAG\s+(.+)$",
        r"Pagto conta telefone\s+(.+)$",
        r"Impostos\s+(.+)$",
    ]:
        m = re.match(pat, desc, re.I)
        if m:
            return m.group(1).strip()
    return desc.strip()


def is_diverse_payment(entry):
    """Boletos, PIX enviados, SISPAG, contas de consumo e impostos pagos."""
    desc = entry.get("description") or ""
    dl = desc.lower()
    if re.search(r"recebido|recebida|recebimento cielo|recebimento rede", dl):
        return False
    if re.search(
        r"pagamento de boleto|pagamento de titulos?|sispag|"
        r"pix\s*-?\s*enviado|pix enviado|"
        r"pagto conta|pgto conta|impostos\s+gov|arrec\s+icms|pagamento de impostos|"
        r"^pagamentos\s+(sefaz|receita fed|cef matriz|aguas)",
        dl,
    ):
        return True
    cat = (entry.get("category") or "").lower()
    if "pagamento a fornecedor" in cat:
        return True
    return False


def load_ledger(month):
    p = DATA / f"ledger-{month}.json"
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def collect_payments(ledger):
    pays = []
    for e in ledger.get("entries", []):
        if not e.get("bank_account_id"):
            continue
        if not is_diverse_payment(e):
            continue
        payee = extract_payee(e)
        forma = detect_forma(e.get("description") or "")
        tipo = classify_tipo(payee, forma, e.get("description") or "")
        bank_id = e.get("bank_account_id")
        pays.append(
            {
                "id": e.get("id"),
                "date": e.get("entry_date") or e.get("date"),
                "description": e.get("description"),
                "payee": payee,
                "amount": round(float(e.get("amount") or 0), 2),
                "category": e.get("category"),
                "debit_account": e.get("debit_account"),
                "debit_name": e.get("debit_name"),
                "credit_name": e.get("credit_name"),
                "bank_account_id": bank_id,
                "banco_curto": BANK_SHORT.get(bank_id, bank_id),
                "banco": e.get("credit_name") or BANK_SHORT.get(bank_id, bank_id),
                "forma": forma,
                "tipo": tipo,
            }
        )
    pays.sort(key=lambda x: (x["date"] or "", x["bank_account_id"] or "", x["amount"]))
    return pays


def parse_alterdata(text, source):
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    titles = []
    i = 0
    while i < len(lines):
        ln = lines[i]
        if re.match(r"^\d{2}/\d{2}/\d{4}\s+\d", ln) or ln in SKIP_ALTERDATA or re.match(r"^\d+$", ln):
            i += 1
            continue
        if (
            not DATE_RE.match(ln)
            and not MONEY_RE.match(ln)
            and ln not in ("P", "N", "002", "0,00")
            and ln not in SKIP_ALTERDATA
            and len(ln) > 3
        ):
            j = i + 1
            if j < len(lines) and DATE_RE.match(lines[j]):
                emissao = lines[j]
                j += 1
                if j < len(lines) and (NUM_RE.match(lines[j]) or "/" in lines[j]):
                    numero = lines[j]
                    j += 1
                    if j < len(lines) and DATE_RE.match(lines[j]):
                        venc = lines[j]
                        j += 1
                        if j < len(lines) and MONEY_RE.match(lines[j]):
                            valor = parse_br(lines[j])
                            j += 1
                            fields = []
                            while j < len(lines) and lines[j] not in ("P",):
                                fields.append(lines[j])
                                j += 1
                            while j < len(lines) and lines[j] in ("P", "N", "002"):
                                j += 1
                            baixa = 0.0
                            diff = 0.0
                            dt_baixa = None
                            fm = []
                            for f in fields:
                                if MONEY_RE.match(f):
                                    fm.append(("m", parse_br(f)))
                                elif DATE_RE.match(f):
                                    fm.append(("d", f))
                            if fm and fm[0][0] == "m":
                                baixa = fm[0][1]
                                for idx in range(1, len(fm)):
                                    if fm[idx][0] == "d":
                                        dt_baixa = parse_date_br(fm[idx][1])
                                        if idx + 1 < len(fm) and fm[idx + 1][0] == "m":
                                            diff = fm[idx + 1][1]
                                        break
                            status = "baixado" if (baixa > 0 or dt_baixa) else "aberto"
                            if status == "aberto":
                                baixa = 0.0
                                diff = 0.0
                            titles.append(
                                {
                                    "fornecedor": ln,
                                    "emissao": parse_date_br(emissao),
                                    "numero": numero,
                                    "vencimento": parse_date_br(venc),
                                    "valor_original": round(valor, 2),
                                    "valor_baixa": round(baixa, 2),
                                    "juros_multa": round(diff, 2),
                                    "dt_baixa": dt_baixa,
                                    "status_relatorio": status,
                                    "fonte": source,
                                }
                            )
                            i = j
                            continue
        i += 1
    return titles


def load_titles_for_month(month):
    """Load Alterdata titles from local OCR copies when available."""
    titles = []
    seen = set()
    candidates = []
    if month == "2026-07":
        candidates = [
            (TMP_TITLES / "relatorios-sistema-2026-07" / "Report.pdf", "Report 07"),
            (TMP_TITLES / "contas-pagar-ref" / "06_CONTAS A PAGAR TOTAL.pdf", "CP TOTAL 06"),
            (TMP_TITLES / "contas-pagar-ref" / "06_CONTAS A PAGAR 062026.pdf", "CP 06"),
            (TMP_TITLES / "contas-pagar-ref" / "05_CONTAS A PAGAR.pdf", "CP 05"),
        ]
        # synthetic
        extras = [
            {
                "fornecedor": "AFO MOVEIS E ARTEFATOS LTDA",
                "emissao": "2026-06-26",
                "numero": "26098/001",
                "vencimento": "2026-07-21",
                "valor_original": 1316.66,
                "valor_baixa": 0.0,
                "juros_multa": 0.0,
                "dt_baixa": None,
                "status_relatorio": "aberto",
                "fonte": "Inferido NF 26098",
            },
            {
                "fornecedor": "EUCATEX IND E COMERCIO LTDA",
                "emissao": "2026-06-25",
                "numero": "460076/001",
                "vencimento": "2026-07-29",
                "valor_original": 5241.73,
                "valor_baixa": 0.0,
                "juros_multa": 0.0,
                "dt_baixa": None,
                "status_relatorio": "aberto",
                "fonte": "Inferido NF 460076",
            },
        ]
    elif month == "2026-06":
        candidates = [
            (TMP_TITLES / "contas-pagar-ref" / "06_CONTAS A PAGAR TOTAL.pdf", "CP TOTAL 06"),
            (TMP_TITLES / "contas-pagar-ref" / "05_CONTAS A PAGAR.pdf", "CP 05"),
        ]
        extras = []
    elif month == "2026-05":
        candidates = [
            (TMP_TITLES / "contas-pagar-ref" / "05_CONTAS A PAGAR.pdf", "CP 05"),
            (TMP_TITLES / "contas-pagar-ref" / "05_CONTAS A PAGAR 05-2026.pdf", "CP 05b"),
        ]
        extras = []
    else:
        extras = []

    for path, src in candidates:
        if not path.exists():
            continue
        doc = fitz.open(path)
        text = "\n".join(page.get_text("text") for page in doc)
        doc.close()
        for t in parse_alterdata(text, src):
            key = (t["numero"], t["valor_original"], t["vencimento"], t["fornecedor"][:20])
            if key in seen:
                continue
            seen.add(key)
            titles.append(t)
    for t in extras:
        key = (t["numero"], t["valor_original"], t["vencimento"], t["fornecedor"][:20])
        if key not in seen:
            seen.add(key)
            titles.append(t)
    return titles


def reconcile(titles, pays, month):
    open_pool = []
    for t in titles:
        if t["status_relatorio"] == "aberto":
            open_pool.append(dict(t, _used=False))
        elif t.get("dt_baixa") and str(t["dt_baixa"]).startswith(month):
            open_pool.append(dict(t, _used=False))

    amount_index = defaultdict(list)
    for t in open_pool:
        amount_index[round(t["valor_original"], 2)].append(t)

    results = []
    for pay in pays:
        payee = pay["payee"]
        payee_eff = effective_payee(payee)
        best = None
        best_score = 0
        for t in open_pool:
            if t["_used"]:
                continue
            score = 0
            if abs(t["valor_original"] - pay["amount"]) < 0.01:
                score += 50
            elif t["valor_baixa"] and abs(t["valor_baixa"] - pay["amount"]) < 0.01:
                score += 45
            elif pay["amount"] > t["valor_original"]:
                delta = pay["amount"] - t["valor_original"]
                if delta <= max(500, t["valor_original"] * 0.05) + 0.01:
                    score += 35
                else:
                    continue
            else:
                continue

            if names_match(payee_eff, t["fornecedor"]) or names_match(payee, t["fornecedor"]):
                score += 40
            else:
                same = [x for x in amount_index[round(pay["amount"], 2)] if not x["_used"]]
                if len(same) == 1 and abs(t["valor_original"] - pay["amount"]) < 0.01:
                    score += 30
                else:
                    score -= 20

            if pay["date"] and t["vencimento"]:
                try:
                    pd = date.fromisoformat(pay["date"])
                    vd = date.fromisoformat(t["vencimento"])
                    days = abs((pd - vd).days)
                    if days <= 5:
                        score += 20
                    elif days <= 15:
                        score += 10
                    elif days <= 45:
                        score += 5
                    else:
                        score -= 5
                except Exception:
                    pass

            if score > best_score:
                best_score = score
                best = t

        base = {
            "data_pagamento": pay["date"],
            "fornecedor": payee,
            "beneficiario_banco": payee,
            "titulo": None,
            "vencimento": None,
            "emissao": None,
            "valor_original": None,
            "juros_multa": None,
            "valor_total": pay["amount"],
            "status": "sem_titulo",
            "tipo": pay["tipo"],
            "forma": pay["forma"],
            "match_score": 0,
            "fonte_titulo": None,
            "bank_id": pay["id"],
            "bank_account_id": pay["bank_account_id"],
            "banco": pay["banco"],
            "banco_curto": pay["banco_curto"],
            "bank_description": pay["description"],
            "categoria": pay.get("category"),
            "obs": None,
            "comprovante": None,
        }

        if best and best_score >= 55:
            best["_used"] = True
            original = best["valor_original"]
            total = pay["amount"]
            juros = (
                best["juros_multa"]
                if best["status_relatorio"] == "baixado" and best["juros_multa"]
                else round(max(0.0, total - original), 2)
            )
            note = None
            if not names_match(payee, best["fornecedor"]):
                note = f"Beneficiário no extrato: {payee}"
            base.update(
                {
                    "fornecedor": best["fornecedor"],
                    "titulo": best["numero"],
                    "vencimento": best["vencimento"],
                    "emissao": best["emissao"],
                    "valor_original": original,
                    "juros_multa": juros,
                    "valor_total": total,
                    "status": "conciliado",
                    "match_score": best_score,
                    "fonte_titulo": best["fonte"],
                    "obs": note,
                }
            )
        else:
            base["valor_original"] = pay["amount"]
            base["juros_multa"] = 0.0
            if pay["tipo"] == "transferencia":
                base["obs"] = "Transferência entre contas próprias / mesma empresa"
                base["status"] = "transferencia"
            elif pay["tipo"] == "pessoal":
                base["obs"] = "PIX / pagamento a pessoa física (sócio/folha)"
            elif pay["tipo"] == "imposto":
                base["obs"] = "Pagamento de imposto / obrigação fiscal"
            elif pay["tipo"] == "seguro":
                base["obs"] = "Pagamento de seguro"
            elif pay["tipo"] == "consumo":
                base["obs"] = "Consumo / aluguel / serviço"
            elif pay["forma"] == "pix":
                base["obs"] = "PIX enviado"
            else:
                base["obs"] = "Sem título no Contas a Pagar / não conciliado"

        results.append(base)

    results.sort(key=lambda r: (r["data_pagamento"] or "", r["banco_curto"] or "", r["fornecedor"] or ""))
    return results


def parse_bb_comprovantes(pdf_path):
    doc = fitz.open(pdf_path)
    pages = []
    for i in range(len(doc)):
        t = doc[i].get_text("text")
        # Layout do App BB: "Comprovante BB / R$ valor / dd/mm/aaaa às hh:mm:ss / tipo"
        app = re.search(r"Comprovante BB\s*\n\s*R\$\s*([\d.]+,\d{2})\s*\n\s*(\d{2}/\d{2}/\d{4}) às", t)
        if app:
            ben = re.search(r"(?:Bene(?:fi|ﬁ)ciário|Convênio|Recebedor)\s*\n(.+)", t)
            aut = re.search(r"Autenticação SISBB:\s*([0-9A-F.]+)", t)
            valor = parse_br(app.group(1))
            pages.append(
                {
                    "page": i + 1,
                    "page_index": i,
                    "beneficiario": ben.group(1).strip() if ben else "",
                    "data_pagamento": parse_date_br(app.group(2)),
                    "valor_documento": valor,
                    "valor_cobrado": valor,
                    "juros_multa": 0.0,
                    "autenticacao": aut.group(1) if aut else None,
                    "agencia": "3219-0",
                    "conta": "847-8",
                    "is_pix": "Pix Enviado" in t,
                }
            )
            continue
        # Convênio (água, telefone, DARF): "Convenio  NOME ... Data do pagamento ... Valor Total"
        conv = re.search(r"^Convenio\s+(.+)", t, re.M)
        conv_val = re.search(r"^Valor Total\s+([\d.]+,\d{2})", t, re.M)
        if conv and conv_val:
            dt = re.search(r"^Data do pagamento\s+(\d{2}/\d{2}/\d{4})", t, re.M)
            aut = re.search(r"AUTENTICACAO SISBB:\s*([0-9A-F.]+)", t)
            valor = parse_br(conv_val.group(1))
            pages.append(
                {
                    "page": i + 1,
                    "page_index": i,
                    "beneficiario": conv.group(1).strip(),
                    "data_pagamento": parse_date_br(dt.group(1)) if dt else None,
                    "valor_documento": valor,
                    "valor_cobrado": valor,
                    "juros_multa": 0.0,
                    "autenticacao": aut.group(1) if aut else None,
                    "agencia": "3219-0",
                    "conta": "847-8",
                    "is_pix": False,
                }
            )
            continue
        is_pix = "Comprovante Pix" in t
        is_pay = "COMPROVANTE DE PAGAMENTO" in t or is_pix
        if not is_pay:
            continue
        ben = re.search(r"BENEFICIARIO:\s*\n(.+)", t)
        if not ben and is_pix:
            ben = re.search(r"PAGO PARA:\s*(.+)", t) or re.search(r"NOME:\s*(.+)", t)
        doc_val = re.search(r"VALOR DO DOCUMENTO\s+([\d.]+,\d{2})", t)
        cob_val = re.search(r"VALOR COBRADO\s+([\d.]+,\d{2})", t)
        pix_val = re.search(r"VALOR:\s*R\$\s*([\d.]+,\d{2})", t)
        dt_pag = re.search(r"DATA DO PAGAMENTO\s+(\d{2}/\d{2}/\d{4})", t)
        if not dt_pag and is_pix:
            dt_pag = re.search(r"DATA:\s+(\d{2}/\d{2}/\d{4})", t)
        autent = re.search(r"(?:NR\.AUTENTICACAO|AUTENTICACAO SISBB:)\s+([0-9A-F.]+)", t)
        ag = re.search(r"AGENCIA:\s*([\d-]+)", t)
        cc = re.search(r"CONTA:\s*([\d-]+)", t)
        if is_pix:
            amount = parse_br(pix_val.group(1)) if pix_val else None
            original, cobrado = amount, amount
        else:
            original = parse_br(doc_val.group(1)) if doc_val else None
            cobrado = parse_br(cob_val.group(1)) if cob_val else original
        if cobrado is None:
            continue
        juros = round((cobrado or 0) - (original or 0), 2) if original is not None else 0.0
        pages.append(
            {
                "page": i + 1,
                "page_index": i,
                "beneficiario": (ben.group(1).strip() if ben else ""),
                "data_pagamento": parse_date_br(dt_pag.group(1)) if dt_pag else None,
                "valor_documento": original,
                "valor_cobrado": cobrado,
                "juros_multa": max(0.0, juros),
                "autenticacao": autent.group(1) if autent else None,
                "agencia": ag.group(1) if ag else "3219-0",
                "conta": (cc.group(1).strip() if cc else "847-8"),
                "is_pix": is_pix,
            }
        )
    return doc, pages


def slug(s, n=24):
    s = re.sub(r"[^A-Za-z0-9]+", "-", (s or "").upper()).strip("-")
    return (s[:n] or "X")


NETWORK_BASE = Path(r"\\192.168.1.190\f\ALAINE - CONTADORA")


def month_folder(month: str) -> str:
    y, m = month.split("-")
    return f"{m}-{y}"


def discover_comprovante_pdfs(month: str) -> dict[str, list[Path]]:
    """Localiza PDFs de comprovantes BB/Itaú na pasta UNC do mês (+ companion -R) e fallbacks locais."""
    found: dict[str, list[Path]] = {"bb": [], "itau": [], "other": []}
    roots = [
        NETWORK_BASE / month_folder(month),
        NETWORK_BASE / f"{month_folder(month)}-R",
    ]
    for root in roots:
        if not root.exists():
            continue
        for p in root.rglob("*.pdf"):
            up = str(p).upper()
            name = p.name.upper()
            # Escaneados de cartão (imagem) — não são comprovantes bancários digitais
            if "COMPROVANTES CART" in up or "CARTÃO" in up or "CARTAO" in up:
                if "BANCO DO BRASIL" not in up and "ITAU" not in up and "ITAÚ" not in up:
                    continue
            is_comp = "COMPROVANTE" in up or "COMPROVANTE" in name
            if not is_comp:
                continue
            if "BANCO DO BRASIL" in up or "COMPROVANTES-BB" in name or re.search(r"COMPROVANTES[_\s-]*BB", name):
                found["bb"].append(p)
            elif "ITAU" in up or "ITAÚ" in up:
                found["itau"].append(p)
            else:
                found["other"].append(p)

    # Fallbacks históricos (tmp local) — não sobrescrevem se a rede já trouxe
    tmp = ROOT / "tmp_ocr_work"
    if month == "2026-07":
        bb_legacy = tmp / "bb-comprovantes-07" / "04082026 123025-Comprovantes-BB.pdf"
        itau_legacy = tmp / "itau-sispag-186" / "comprovante-2026-08-04T17-20-38-383768748Z.pdf"
        if bb_legacy.exists() and not found["bb"]:
            found["bb"].append(bb_legacy)
        if itau_legacy.exists() and not any("sispag" in str(p).lower() or "186" in p.name for p in found["itau"]):
            found["itau"].append(itau_legacy)

    # Dedup por caminho resolvido
    for k in found:
        seen = set()
        uniq = []
        for p in found[k]:
            key = str(p).lower()
            if key in seen:
                continue
            seen.add(key)
            uniq.append(p)
        found[k] = uniq
    return found


def parse_itau_comprovantes(pdf_path):
    doc = fitz.open(pdf_path)
    pages = []
    for i in range(len(doc)):
        t = doc[i].get_text("text")
        if "comprovante de pagamento de concession" in t.lower():
            ben = re.search(r"dados da concession\S*\s+nome\s+(?:\d+\s*-\s*)?(.+)", t, re.I)
            val = re.search(r"valor do documento\s+R\$\s*([\d.]+,\d{2})", t, re.I)
            dt = re.search(r"efetuada em\s+(\d{2}/\d{2}/\d{4})", t, re.I)
            aut = re.search(r"autentica\S+ digital Ita\S*\s+([0-9A-F]{20,})", t, re.I)
            if val:
                valor = parse_br(val.group(1))
                pages.append(
                    {
                        "page": i + 1,
                        "page_index": i,
                        "beneficiario": ben.group(1).strip() if ben else "",
                        "data_pagamento": parse_date_br(dt.group(1)) if dt else None,
                        "valor_documento": valor,
                        "valor_cobrado": valor,
                        "juros_multa": 0.0,
                        "autenticacao": aut.group(1) if aut else None,
                        "agencia": "4826",
                        "conta": "29660-2",
                        "is_pix": False,
                        "bank": "itau-29660-2",
                    }
                )
            continue
        tl = t.lower()
        # DARF, tributo com código de barras (ICMS) e Pix por QR Code
        if "comprovante de pagamento - darf" in tl or "pagamento com código de barras" in tl or "comprovante de pagamento qr code" in tl:
            is_qr = "qr code" in tl
            if "darf" in tl:
                ben = "RECEITA FEDERAL - DARF"
            elif is_qr:
                m = re.search(r"nome do recebedor\s*\n(.+)", t, re.I)
                ben = m.group(1).strip() if m else ""
            else:
                m = re.search(r"descrição\s*\n(.+)", t, re.I)
                ben = m.group(1).strip() if m else ""
            val = re.search(r"valor d[ao] (?:pagamento|transação)\s*\nR\$\s*([\d.]+,\d{2})", t, re.I)
            dt = re.search(r"data do pagamento\s*\n(\d{2}/\d{2}/\d{4})", t, re.I) or re.search(
                r"(?:efetuada|efetuado) em\s+(\d{2}/\d{2}/\d{4})", t, re.I
            )
            aut = re.search(r"autenticação digital Itaú:\s*\n?\s*([0-9A-F]{20,})", t, re.I) or re.search(
                r"autenticação no comprovante\s*\n([0-9A-F]+)", t, re.I
            )
            if val:
                valor = parse_br(val.group(1))
                pages.append(
                    {
                        "page": i + 1,
                        "page_index": i,
                        "beneficiario": ben,
                        "data_pagamento": parse_date_br(dt.group(1)) if dt else None,
                        "valor_documento": valor,
                        "valor_cobrado": valor,
                        "juros_multa": 0.0,
                        "autenticacao": aut.group(1) if aut else None,
                        "agencia": "4826",
                        "conta": "29660-2",
                        "is_pix": is_qr,
                        "bank": "itau-29660-2",
                    }
                )
            continue
        is_boleto = "comprovante de pagamento de boleto" in tl
        is_pix = "comprovante de transferência" in tl or "pix transferencia" in tl
        if not is_boleto and not is_pix:
            continue
        if is_boleto:
            ben = re.search(r"dados do beneficiário\s*\nnome\s*\n(.+)", t, re.I)
            if not ben:
                ben = re.search(r"razão social\s*\n(.+)", t, re.I)
            doc_val = re.search(r"valor do documento\s*\nR\$\s*([\d.]+,\d{2})", t, re.I)
            cob_val = re.search(r"valor do pagamento\s*\nR\$\s*([\d.]+,\d{2})", t, re.I)
            dt_pag = re.search(r"data do pagamento\s*\n(\d{2}/\d{2}/\d{4})", t, re.I)
            autent = re.search(r"autenticação mecânica\s*\n([0-9A-F]+)", t, re.I)
            mora = re.search(r"mora\s*\nR\$\s*([\d.]+,\d{2})", t, re.I)
            multa = re.search(r"multa\s*\nR\$\s*([\d.]+,\d{2})", t, re.I)
            original = parse_br(doc_val.group(1)) if doc_val else None
            cobrado = parse_br(cob_val.group(1)) if cob_val else original
            juros = 0.0
            if mora:
                juros += parse_br(mora.group(1))
            if multa:
                juros += parse_br(multa.group(1))
            pages.append(
                {
                    "page": i + 1,
                    "page_index": i,
                    "beneficiario": (ben.group(1).strip() if ben else ""),
                    "data_pagamento": parse_date_br(dt_pag.group(1)) if dt_pag else None,
                    "valor_documento": original,
                    "valor_cobrado": cobrado,
                    "juros_multa": round(juros, 2),
                    "autenticacao": autent.group(1) if autent else None,
                    "agencia": "4826",
                    "conta": "29660-2",
                    "is_pix": False,
                    "bank": "itau-29660-2",
                }
            )
        else:
            ben = re.search(r"nome do recebedor\s*\n(.+)", t, re.I)
            pix_val = re.search(r"valor\s*\nR\$\s*([\d.]+,\d{2})", t, re.I)
            dt_pag = re.search(r"data da transferência\s*\n(\d{2}/\d{2}/\d{4})", t, re.I)
            autent = re.search(r"autenticação no comprovante\s*\n([0-9A-F]+)", t, re.I)
            amount = parse_br(pix_val.group(1)) if pix_val else None
            if amount is None:
                continue
            pages.append(
                {
                    "page": i + 1,
                    "page_index": i,
                    "beneficiario": (ben.group(1).strip() if ben else ""),
                    "data_pagamento": parse_date_br(dt_pag.group(1)) if dt_pag else None,
                    "valor_documento": amount,
                    "valor_cobrado": amount,
                    "juros_multa": 0.0,
                    "autenticacao": autent.group(1) if autent else None,
                    "agencia": "4826",
                    "conta": "29660-2",
                    "is_pix": True,
                    "bank": "itau-29660-2",
                }
            )
    return doc, pages


def _match_and_attach(doc, pages, items, month, bank_filter=None):
    dest_dir = COMPROV_DIR / month
    dest_dir.mkdir(parents=True, exist_ok=True)
    used = set()
    for item in items:
        if item.get("comprovante"):
            continue
        if bank_filter and item.get("bank_account_id") != bank_filter:
            continue
        best = None
        best_score = 0
        payee = item.get("beneficiario_banco") or item.get("fornecedor") or ""
        amount = item.get("valor_total")
        dt = item.get("data_pagamento")
        for p in pages:
            if p["page"] in used:
                continue
            score = 0
            if amount is not None and abs((p["valor_cobrado"] or 0) - amount) < 0.02:
                score += 50
            else:
                continue
            if dt and p["data_pagamento"] == dt:
                score += 25
            if names_match(payee, p["beneficiario"]) or names_match(item.get("fornecedor"), p["beneficiario"]):
                score += 30
            if item.get("forma") == "pix" and p["is_pix"]:
                score += 15
            if item.get("forma") == "boleto" and not p["is_pix"]:
                score += 10
            if score > best_score:
                best_score = score
                best = p
        if best and best_score >= 50:
            used.add(best["page"])
            h = hashlib.sha1(f"{best.get('bank','x')}-{best['page']}-{amount}".encode()).hexdigest()[:8]
            fname = f"{best['data_pagamento'] or 'x'}_{h}_{slug(best['beneficiario'])}.pdf"
            dest = dest_dir / fname
            if not dest.exists():
                single = fitz.open()
                single.insert_pdf(doc, from_page=best["page_index"], to_page=best["page_index"])
                single.save(dest)
                single.close()
            item["comprovante"] = {
                "url": f"/data/comprovantes/{month}/{fname}",
                "file_name": fname,
                "page": best["page"],
                "autenticacao": best["autenticacao"],
                "agencia": best["agencia"],
                "conta": best["conta"],
            }
            if best["valor_documento"] is not None:
                item["valor_original"] = best["valor_documento"]
            if best.get("juros_multa"):
                item["juros_multa"] = best["juros_multa"]
            if best.get("beneficiario") and (
                item.get("status") != "conciliado" or "SISPAG" in (item.get("fornecedor") or "").upper()
            ):
                # enrich payee from receipt when extrato was opaque
                if "SISPAG" in (item.get("bank_description") or "").upper() or "SISPAG" in (
                    item.get("fornecedor") or ""
                ).upper():
                    item["fornecedor"] = best["beneficiario"]
                    item["beneficiario_banco"] = best["beneficiario"]
                    item["status"] = "conciliado"
                    item["tipo"] = classify_tipo(best["beneficiario"], item.get("forma"), "")
                    item["obs"] = f"Identificado no comprovante: {best['beneficiario']}"
    return items


def link_comprovantes(month, items):
    """Vincula comprovantes BB/Itaú da pasta de rede (todas as competências)."""
    sources = discover_comprovante_pdfs(month)
    print(
        f"comprovantes {month}: BB={len(sources['bb'])} Itaú={len(sources['itau'])} outros={len(sources['other'])}"
    )

    for pdf in sources["bb"]:
        try:
            doc, pages = parse_bb_comprovantes(pdf)
            print(f"  BB {pdf.name}: {len(pages)} páginas úteis")
            items = _match_and_attach(doc, pages, items, month, bank_filter="bb-847-8")
            doc.close()
        except Exception as err:
            print(f"  ⚠️ BB {pdf}: {err}")

    # Comprovantes BB avulsos (contas de consumo, notas diversas). A pasta também guarda
    # pagamentos do mês seguinte com o mesmo valor: exige a mesma data do extrato.
    for pdf in sources["other"]:
        try:
            doc, pages = parse_bb_comprovantes(pdf)
            for item in items:
                same_day = [p for p in pages if p["data_pagamento"] == item.get("data_pagamento")]
                if same_day:
                    _match_and_attach(doc, same_day, [item], month, bank_filter="bb-847-8")
            doc.close()
        except Exception as err:
            print(f"  ⚠️ avulso {pdf}: {err}")

    itau_banks = sorted({
        i.get("bank_account_id")
        for i in items
        if str(i.get("bank_account_id") or "").startswith("itau")
    })
    for pdf in sources["itau"]:
        try:
            doc, pages = parse_itau_comprovantes(pdf)
            print(f"  Itaú {pdf.name}: {len(pages)} páginas úteis")
            for bank_id in itau_banks or ["itau-29660-2"]:
                items = _match_and_attach(doc, pages, items, month, bank_filter=bank_id)
            doc.close()
        except Exception as err:
            print(f"  ⚠️ Itaú {pdf}: {err}")

    with_c = sum(1 for i in items if i.get("comprovante"))
    print(f"  OK comprovantes vinculados: {with_c}/{len(items)}")
    return items


def summarize(items):
    conc = [i for i in items if i.get("status") == "conciliado"]
    with_comp = [i for i in items if i.get("comprovante")]
    by_bank = defaultdict(lambda: {"qtd": 0, "total": 0.0})
    by_forma = defaultdict(lambda: {"qtd": 0, "total": 0.0})
    by_tipo = defaultdict(lambda: {"qtd": 0, "total": 0.0})
    for i in items:
        by_bank[i.get("banco_curto") or "?"]["qtd"] += 1
        by_bank[i.get("banco_curto") or "?"]["total"] += i.get("valor_total") or 0
        by_forma[i.get("forma") or "?"]["qtd"] += 1
        by_forma[i.get("forma") or "?"]["total"] += i.get("valor_total") or 0
        by_tipo[i.get("tipo") or "?"]["qtd"] += 1
        by_tipo[i.get("tipo") or "?"]["total"] += i.get("valor_total") or 0
    return {
        "qtd_total": len(items),
        "qtd_fornecedor": sum(1 for i in items if i.get("tipo") == "fornecedor"),
        "qtd_conciliados": len(conc),
        "qtd_sem_titulo": sum(1 for i in items if i.get("status") == "sem_titulo"),
        "qtd_com_juros": sum(1 for i in items if (i.get("juros_multa") or 0) > 0),
        "qtd_com_comprovante": len(with_comp),
        "qtd_pix": sum(1 for i in items if i.get("forma") == "pix"),
        "qtd_boleto": sum(1 for i in items if i.get("forma") == "boleto"),
        "total_original": round(sum(i.get("valor_original") or 0 for i in items), 2),
        "total_juros_multa": round(sum(i.get("juros_multa") or 0 for i in items), 2),
        "total_pago_geral": round(sum(i.get("valor_total") or 0 for i in items), 2),
        # aliases for UI antiga
        "total_pago_fornecedor": round(sum(i.get("valor_total") or 0 for i in items if i.get("tipo") == "fornecedor"), 2),
        "qtd_outros": sum(1 for i in items if i.get("tipo") != "fornecedor"),
        "total_pago_outros": round(sum(i.get("valor_total") or 0 for i in items if i.get("tipo") != "fornecedor"), 2),
        "por_banco": {k: {"qtd": v["qtd"], "total": round(v["total"], 2)} for k, v in by_bank.items()},
        "por_forma": {k: {"qtd": v["qtd"], "total": round(v["total"], 2)} for k, v in by_forma.items()},
        "por_tipo": {k: {"qtd": v["qtd"], "total": round(v["total"], 2)} for k, v in by_tipo.items()},
    }


def build_month(month):
    ledger = load_ledger(month)
    if not ledger:
        print("skip missing", month)
        return None
    pays = collect_payments(ledger)
    titles = load_titles_for_month(month)
    items = reconcile(titles, pays, month)
    items = link_comprovantes(month, items)
    summary = summarize(items)
    payload = {
        "month": month,
        "generatedAt": datetime.now().isoformat(timespec="seconds"),
        "sources": [
            f"Extratos ledger-{month}.json (todas as contas)",
            "Contas a Pagar Alterdata (quando disponível)",
            "Comprovantes BB/Itaú da pasta de rede (quando disponíveis)",
        ],
        "notes": [
            "Aba: boletos, PIX enviados, SISPAG, contas de consumo e impostos — todas as contas.",
            "Comprovantes vinculados quando disponíveis (BB e Itaú).",
            "Juros/multa = valor cobrado − valor do documento (quando houver diferença).",
        ],
        "summary": summary,
        "items": items,
    }
    out = DATA / f"boletos-fornecedores-{month}.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(month, "pays", len(pays), "items", len(items), "summary", summary)
    return payload


def main():
    month_arg = None
    for a in sys.argv[1:]:
        if a.startswith("--month="):
            month_arg = a.split("=", 1)[1]
    if month_arg:
        months = [month_arg]
    else:
        months = []
        for p in sorted(DATA.glob("ledger-*.json")):
            m = re.match(r"ledger-(\d{4}-\d{2})\.json$", p.name)
            if m:
                months.append(m.group(1))
    all_data = {}
    # Preserve months already in JS module when building a single month
    existing_js = ROOT / "server" / "src" / "data" / "boletosFornecedores.js"
    if month_arg and existing_js.exists():
        for p in sorted(DATA.glob("boletos-fornecedores-*.json")):
            m = re.match(r"boletos-fornecedores-(\d{4}-\d{2})\.json$", p.name)
            if m and m.group(1) != month_arg:
                try:
                    all_data[m.group(1)] = json.loads(p.read_text(encoding="utf-8"))
                except Exception:
                    pass
    for month in months:
        payload = build_month(month)
        if payload:
            all_data[month] = payload

    # JS module for Express (latest months)
    js_parts = ["// Gerado por buildBoletosFornecedores.py\n"]
    for month, payload in sorted(all_data.items()):
        const = "BOLETOS_FORNECEDORES_" + month.replace("-", "_")
        js_parts.append(f"export const {const} = {json.dumps(payload, ensure_ascii=False, indent=2)};\n")
    js_parts.append(
        "export const BOLETOS_FORNECEDORES_BY_MONTH = {\n"
        + ",\n".join(
            f'  "{m}": BOLETOS_FORNECEDORES_{m.replace("-", "_")}' for m in sorted(all_data)
        )
        + "\n};\n"
    )
    (ROOT / "server" / "src" / "data" / "boletosFornecedores.js").write_text(
        "".join(js_parts), encoding="utf-8"
    )
    print("Wrote boletosFornecedores.js months=", list(sorted(all_data)))


if __name__ == "__main__":
    main()
