# GAPS

Fila permanente (atualizar ao resolver).

## Aberto

0. **Deps** — auditoria CI **falha** desde 28/12/2026: `vite` (critical, só dev/build), `semver`, `exceljs`, `unzipper` fora da allowlist. Atualizar ou documentar — ver [[SEGURANCA]]
1. **DAR ago/mai** — pasta tem guias; sem `taxAssessment` → valores “—” ([[APURACAO-DAR]])
2. **manual_review** concentrado em **itau-57563-6** (06–11) — fatura cartão
3. **Reclassificações do site perdidas** — 10 feitas em jul–ago/2026 (9 de 06, 1 de 07) ficaram presas a IDs antigos em `ledger-overrides`. Reaplicar por data+valor+histórico e deixar de depender do ID
4. **Combustível** — maioria dos cupons sem lançamento de mesmo valor no extrato; set tem 1 cupom sem valor (`…0718.pdf`)
5. **Comprovantes** — out 27/74 e nov 2/51
6. **Mai combustível** — 14 docs sem OCR de valor
7. **Nov SIAT** — 8 NF sem data de recebimento
8. **Token GitHub** `GITtk` (Netlify) apareceu em claro em 21/11 — revogar e gerar outro
9. **Anexos DANFE** — `/anexos` não publica no Netlify

## Fechado recentemente

- Reprocessamento **05–11** sem lançamentos falsos do XLSX nem notas canceladas (28/12/2026)
- Cielo só em XLSX (ago) · vínculo de combustível por valor (28/12/2026)
- Parser SIAT multi-layout + pasta `NOTAS FISCAL`
- Deploy só sob pedido
