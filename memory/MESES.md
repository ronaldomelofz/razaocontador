# MESES

Competências na rede: **2026-05 … 2026-11**.  
Reprocessamento completo de 05–11 com o código corrigido: **28/12/2026**.

| Mês | Lanç. | OK | Pend. | % | Cartão 57563 | Outros pend. | Boletos (compr.) | Combustível | SIAT entrada | Fiscal conc. |
|-----|------:|---:|------:|--:|-------------:|-------------:|------------------:|------------:|-------------:|-------------:|
| 05 | 146 | 130 | 16 | 11% | 0 | 16 | 68 (40) | 14 docs · 0 val. | — | 399/634 |
| 06 | 583 | 314 | 269 | 46% | 256 | 13 | 70 (61) | 12 · R$ 3.500 | 19 NF · R$ 165.688 | 537/730 |
| 07 | 570 | 325 | 245 | 43% | 239 | 6 | 78 (72) | 15 · R$ 4.245 | 23 NF · R$ 194.509 | 627/802 |
| 08 | 692 | 341 | 351 | 51% | 339 | 12 | 70 (69) | 14 · R$ 4.142 | 19 NF · R$ 177.484 | 512/618 |
| 09 | 461 | 282 | 179 | 39% | 176 | 3 | 77 (65) | 11/12 · R$ 2.412 | 19 NF · R$ 193.630 | 469/605 |
| 10 | 606 | 317 | 289 | 48% | 284 | 5 | 74 (27) | 7 · R$ 1.808 | 10 NF · R$ 110.138 | 406/554 |
| 11 | 410 | 215 | 195 | 48% | 193 | 2 | 51 (2) | 11 · R$ 3.490 | 10 NF · R$ 156.744 | 377/511 |

## Reprocessamento de 28/12/2026

- Saíram 19 lançamentos falsos do XLSX do Itaú (06: 3; 07–10: 4 cada) e as notas canceladas/repetidas.
- Nenhum lançamento legítimo saiu (comparado com os JSONs antes publicados).
- Ago fiscal: Cielo só veio em XLSX; agora é lido (40 → 512 conciliados).
- Combustível: cupom só vincula a lançamento de mesmo valor.
- **IDs dos lançamentos mudam a cada reprocessamento** → reclassificação feita no site (Blobs `ledger-overrides`, por ID) deixa de valer. Ver [[GAPS]].

## Novembro/2026

- Lançamentos: BB 59 · Inter 2 · Itaú 29660 131 · Itaú 57563 218. Itaú 29660 fecha com o PDF (saldo 39.247,62).
- Pendências fora do cartão: Pix devolvido R$ 20,00 (BB 10/11) e SISDEB REDECARD R$ 49,00 (Itaú 16/11).
- SIAT: relatório tem 18 NF; 8 estão **sem data de recebimento** e não entram na competência (R$ 18.901,82).
- Comprovantes: só TIM e ALELO são de novembro; os demais avulsos da pasta são de dezembro.

## Regras

- Não deploy Netlify sem pedido explícito.
- Filtrar UI: excluir `itau-57563-6` para ver pendências de conta corrente.
- `findSiatFile` aceita `NOTAS FISCAL` e `FISCAIS`; `parseSiatEntrada` detecta colunas por cabeçalho.
- Fiscal × pagamento: ver [[FISCAL-PAGAMENTOS]].

Atualizado: 2026-12-28.
