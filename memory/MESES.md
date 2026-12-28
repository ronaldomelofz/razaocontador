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
| 10 | 606 | 606 | 0 | 0% | 0 | 0 | 75 (28) | 7 · R$ 1.808 | 10 NF · R$ 110.138 | 406/554 |
| 11 | 410 | 410 | 0 | 0% | 0 | 0 | 51 (51) | 11 · R$ 3.490 | 10 NF · R$ 156.744 | 377/511 |

## Reprocessamento de 28/12/2026

- Saíram 19 lançamentos falsos do XLSX do Itaú (06: 3; 07–10: 4 cada) e as notas canceladas/repetidas.
- Nenhum lançamento legítimo saiu (comparado com os JSONs antes publicados).
- Ago fiscal: Cielo só veio em XLSX; agora é lido (40 → 512 conciliados).
- Combustível: cupom só vincula a lançamento de mesmo valor.
- **IDs dos lançamentos mudam a cada reprocessamento** → reclassificação feita no site (Blobs `ledger-overrides`, por ID) deixa de valer. Ver [[GAPS]].

## Novembro/2026

- Lançamentos: BB 59 · Inter 2 · Itaú 29660 131 · Itaú 57563 218. Itaú 29660 fecha com o PDF (saldo 39.247,62).
- SIAT: relatório tem 18 NF; 8 estão **sem data de recebimento** e não entram na competência (R$ 18.901,82).
- Comprovantes: **51/51** (BB 14, Itaú 37). Itaú pelo PDF `BANCO ITAU/COMPROVANTES` (28/12, 11:41); o leitor passou a aceitar DARF, ICMS e Pix QR Code. As 5 páginas de débito automático (parcelas e REDECARD) ficam fora da aba.
- Comprovantes BB: 14/14 vinculados pelo PDF `BANCO DO BRASIL/COMPROVANTES` (28/12, 11:06). Avulsos da pasta, fora TIM e ALELO, são de dezembro.

## Outubro e novembro — 2ª passada (28/12/2026)

- Transferências 57563-6 → 29660-2 usam `1.01.03.01.02.0003` nas duas pontas; a transitória zera nos dois meses.
- Pagamento da fatura Inter (R$ 471,10) é `2.01.01.15.02.0001`, não movimentação do sócio.
- Decisões do usuário (28/12): recebimentos Cielo em `1.01.03.01.02.0004` (conta criada no sistema; confirmar o código no Alterdata); SISDEB REDECARD R$ 49,00 em `4.02.02.01.03.0007`; MUNDO DIGITAL R$ 190,00 é certificado digital, em `4.02.01.01.05.0001`; cashback BB em `3.01.06.01.01.0002`.
- Publicado no Netlify em 28/12/2026 (commit `94f5274`, deploy `6b3279a4557f7dad761bdbe7`). Outubro e novembro com 0 pendências; comprovantes nov 51/51.
- Documentos faltantes out: comprovantes Itaú (47), energia da matriz R$ 2.981,64 (26/10), fatura Virtex R$ 249,80 (16/10).
- Documentos faltantes nov: data de recebimento de 8 NF no SIAT; notas de entrada digitalizadas (`11-2026-R/NOTAS DIVERSAS` só tem compras miúdas, não serve).
- Recebida em 28/12 a NFCom Virtex nº 657138, R$ 249,80, vencimento 16/11/2026 (competência 10/2026).
- Nov recebidos (conferido 28/12, 10:40): Mercado Pago sem movimento (saldo 0,00); CrediShop em "créditos/débitos efetuados em conta" (faz o papel do "créditos a efetuar"), R$ 6.065,39 = extrato BB.
- **Rede encerrada** (informado pelo usuário em 28/12/2026): não cobrar relatório da Rede. Mesmo assim o Itaú debitou SISDEB REDECARD R$ 49,00 em 14/08, 16/10 e 16/11: verificar cobrança.

## Regras

- Não deploy Netlify sem pedido explícito.
- Filtrar UI: excluir `itau-57563-6` para ver pendências de conta corrente.
- `findSiatFile` aceita `NOTAS FISCAL` e `FISCAIS`; `parseSiatEntrada` detecta colunas por cabeçalho.
- Fiscal × pagamento: ver [[FISCAL-PAGAMENTOS]].

Atualizado: 2026-12-28.
