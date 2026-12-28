# -*- coding: utf-8 -*-
"""Lê "demonstrativo-vendas-AAAAMM.pdf" (CrediShop) e imprime as vendas em JSON (ASCII)."""
import json
import re
import sys

try:
    import fitz
except ImportError:
    import pymupdf as fitz

# Nº RV / data / histórico / qtde CVs / valor bruto — um campo por linha
SALE_RE = re.compile(
    r"^(\d{3}\.\d{3}\.\d{3})\n(\d{2})\.(\d{2})\.(\d{4})\n(.+)\n(\d+)\n([\d.]+,\d{2})$", re.M
)

doc = fitz.open(sys.argv[1])
text = "\n".join(
    ln.strip() for page in doc for ln in page.get_text("text").splitlines() if ln.strip()
)
doc.close()
print(json.dumps([
    {
        "rv": rv,
        "date": f"{y}-{m}-{d}",
        "forma": hist.strip(),
        "qty": int(qty),
        "value": float(value.replace(".", "").replace(",", ".")),
    }
    for rv, d, m, y, hist, qty, value in SALE_RE.findall(text)
]))
