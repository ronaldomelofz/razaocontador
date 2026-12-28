// server/src/parsers/bankStatement.js
// Parsers para os 3 formatos de extrato encontrados no Drive do cliente:
//   - Itaú: XLSX/TXT/OFX (padrão "Data,Lançamento,Razão Social,CPF/CNPJ,Valor,Saldo")
//   - BB: CSV/TXT/XLSX (padrão agência;conta;...;data;...;historico;valor;D/C;detalhamento)
//   - Inter: CSV (padrão "Data;Descrição;Valor;Saldo")
// Cada parser retorna um array de { tx_date, description, counterparty, counterparty_doc, amount, external_ref }

import xlsx from 'xlsx';
import fs from 'node:fs';
import dayjs from 'dayjs';

function toNumber(v) {
  if (typeof v === 'number') return v;
  if (!v) return 0;
  const s = String(v).trim();
  // "27.55" (ponto decimal, sem vírgula) não pode virar 2755
  if (/^-?\d+\.\d{1,2}$/.test(s)) return parseFloat(s);
  return parseFloat(s.replace(/\./g, '').replace(',', '.'));
}

/** Lê texto em UTF-8; se houver bytes inválidos, assume Windows-1252/latin1. */
function readText(filePath) {
  const buf = fs.readFileSync(filePath);
  const utf8 = buf.toString('utf8');
  return (utf8.includes('\uFFFD') ? buf.toString('latin1') : utf8).replace(/^\uFEFF/, '');
}

/** Divide uma linha CSV respeitando campos entre aspas. */
function splitQuotedCsv(line) {
  return [...line.matchAll(/"((?:[^"]|"")*)"|([^,]+)|(?<=,)(?=,|$)/g)]
    .map((m) => (m[1] ?? m[2] ?? '').replace(/""/g, '"').trim());
}

function toISODate(d) {
  // aceita DD/MM/YYYY ou DD.MM.YYYY
  const m = String(d).trim().match(/(\d{2})[./](\d{2})[./](\d{4})/);
  if (!m) return null;
  return `${m[3]}-${m[2]}-${m[1]}`;
}

/** Itaú — linhas tipo: Data,Lançamento,Razão Social,CPF/CNPJ,Valor,Saldo */
export function parseItauCSV(filePath, { sep = ',' } = {}) {
  const raw = fs.readFileSync(filePath, 'utf-8');
  const lines = raw.split('\n').map((l) => l.trim()).filter(Boolean);
  const out = [];
  for (const line of lines) {
    const parts = line.split(sep);
    if (parts.length < 3) continue;
    const dateStr = parts[0];
    const iso = toISODate(dateStr);
    if (!iso) continue;
    const historico = (parts[1] || '').trim();
    if (/SALDO/i.test(historico)) continue;
    let counterparty = '', doc = '', valueRaw = '';
    if (parts.length >= 5) {
      counterparty = (parts[2] || '').trim();
      doc = (parts[3] || '').trim();
      valueRaw = parts[4];
    } else {
      valueRaw = parts[2];
    }
    const amount = toNumber(valueRaw);
    if (!valueRaw || Number.isNaN(amount)) continue;
    out.push({
      tx_date: iso,
      description: historico,
      counterparty,
      counterparty_doc: doc,
      amount,
      external_ref: null,
    });
  }
  return out;
}

/**
 * BB — dois formatos:
 *  - legado: agencia;conta;;data;databalancete;...;historico;documento;valor;D/C;detalhamento
 *  - novo (nov/2026): "Data","Lançamento","Detalhes","N° documento","Valor","Tipo Lançamento"
 */
export function parseBBCSV(filePath) {
  const raw = readText(filePath);
  const lines = raw.split('\n').map((l) => l.trim()).filter(Boolean);
  const out = [];
  for (const line of lines) {
    if (/^"\d{2}\/\d{2}\/\d{4}",/.test(line)) {
      const [dateStr, historico, detalhes, documento, valor] = splitQuotedCsv(line);
      if (/Saldo Anterior|Saldo do dia|S A L D O/i.test(historico)) continue;
      const amount = toNumber(valor);
      if (!valor || Number.isNaN(amount)) continue;
      out.push({
        tx_date: toISODate(dateStr),
        description: `${historico} ${detalhes}`.trim(),
        counterparty: detalhes,
        counterparty_doc: null,
        amount,
        external_ref: documento || null,
      });
      continue;
    }
    const parts = line.split(';');
    if (parts.length < 10) continue;
    const dateStr = parts[3];
    const iso = toISODate(dateStr);
    if (!iso) continue;
    const historico = (parts[9] || '').trim();
    if (/Saldo Anterior|S A L D O/i.test(historico)) continue;
    const valueRaw = parts[10];
    const dc = (parts[11] || '').trim();
    let amount = toNumber(valueRaw);
    if (dc === 'D') amount = -Math.abs(amount);
    const detalhamento = (parts[12] || '').trim();
    out.push({
      tx_date: iso,
      description: `${historico} ${detalhamento}`.trim(),
      counterparty: detalhamento,
      counterparty_doc: null,
      amount,
      external_ref: parts[7] || null,
    });
  }
  return out;
}

/**
 * Inter — dois formatos observados:
 *  - DD/MM/YYYY;Descrição: "Cp :xxx-NOME";Valor;Saldo  (4 colunas)
 *  - DD/MM/YYYY;Histórico;Descrição;Valor;Saldo         (5 colunas, formato novo)
 */
export function parseInterCSV(filePath) {
  const raw = fs.readFileSync(filePath, 'utf-8');
  const lines = raw.split('\n').map((l) => l.trim()).filter(Boolean);
  const out = [];
  for (const line of lines) {
    const parts = line.split(';');
    if (parts.length < 4) continue;
    const iso = toISODate(parts[0]);
    if (!iso) continue;

    let description, valueRaw;
    if (parts.length >= 5) {
      const historico = (parts[1] || '').replace(/"/g, '').trim();
      const detalhe = (parts[2] || '').replace(/"/g, '').trim();
      description = `${historico} ${detalhe}`.trim();
      valueRaw = parts[3];
    } else {
      description = (parts[1] || '').replace(/"/g, '').trim();
      valueRaw = parts[2];
    }

    const amount = toNumber(valueRaw);
    if (Number.isNaN(amount)) continue;
    const nameMatch = description.match(/-([A-ZÀ-Ú][^"]+)$/i);
    out.push({
      tx_date: iso,
      description,
      counterparty: nameMatch ? nameMatch[1].trim() : null,
      counterparty_doc: null,
      amount,
      external_ref: null,
    });
  }
  return out;
}

/** XLSX genérico no padrão Itaú (Data,Lançamento,Razão Social,CPF/CNPJ,Valor,Saldo) */
export function parseItauXLSX(filePath) {
  const wb = xlsx.readFile(filePath);
  const sheet = wb.Sheets[wb.SheetNames[0]];
  // O Itaú grava um intervalo (!ref) menor que o conteúdo — recalcula pelas células reais
  const cells = Object.keys(sheet).filter((k) => /^[A-Z]+\d+$/.test(k)).map((k) => xlsx.utils.decode_cell(k));
  if (cells.length) {
    sheet['!ref'] = xlsx.utils.encode_range({
      s: { r: 0, c: 0 },
      e: { r: Math.max(...cells.map((c) => c.r)), c: Math.max(...cells.map((c) => c.c)) },
    });
  }
  const rows = xlsx.utils.sheet_to_json(sheet, { header: 1, raw: false });
  const out = [];
  for (const row of rows) {
    const [dateStr, historico, counterparty, doc, valueRaw] = row;
    const iso = toISODate(dateStr);
    if (!iso || !historico) continue;
    if (/SALDO/i.test(historico)) continue;
    const amount = toNumber(valueRaw);
    if (!valueRaw || Number.isNaN(amount)) continue;
    out.push({
      tx_date: iso,
      description: String(historico).trim(),
      counterparty: counterparty ? String(counterparty).trim() : '',
      counterparty_doc: doc ? String(doc).trim() : '',
      amount,
      external_ref: null,
    });
  }
  return out;
}

/** Detecta o parser certo pelo bank_account_id + extensão do arquivo */
export function parseStatement(filePath, bankAccountId) {
  const ext = filePath.split('.').pop().toLowerCase();
  if (bankAccountId.startsWith('itau')) {
    if (ext === 'xlsx') return parseItauXLSX(filePath);
    return parseItauCSV(filePath, { sep: ext === 'txt' ? ';' : ',' });
  }
  if (bankAccountId.startsWith('bb')) {
    return parseBBCSV(filePath);
  }
  if (bankAccountId.startsWith('inter')) {
    return parseInterCSV(filePath);
  }
  throw new Error(`Sem parser definido para ${bankAccountId} (${filePath})`);
}
