// Cupons de combustível — 11/2026
// CONFERIDO NA IMAGEM em 28/12/2026 (litros × preço unitário = total em todos).
// NÃO regenerar com ocrFuelMonth.py: o OCR automático errou valor/data em vários destes cupons.

export const FUEL_OCR_BY_FILENAME = {
  "Digitalizado_20261104-1532 (1).pdf": {"doc_date": "2026-11-03", "doc_time": "17:24", "amount": 478.12, "station": "AVALLON COMBUSTIVEIS LTDA", "product": "Óleo Diesel B S10", "liters": 62.5, "plate": null, "payment": "Cartão de Crédito", "is_fuel": true, "nf": "102198"},
  "Digitalizado_20261104-1532.pdf": {"doc_date": "2026-11-03", "doc_time": "10:37", "amount": 400.0, "station": "PLANALTO PETROLEO BOLA LTDA", "product": "Diesel S10 Aditivado", "liters": 52.701, "plate": null, "payment": "Dinheiro", "is_fuel": true, "nf": "1101"},
  "Digitalizado_20261109-0733 (1).pdf": {"doc_date": "2026-11-06", "doc_time": "13:25", "amount": 213.73, "station": "AVALLON COMBUSTIVEIS LTDA", "product": "Gasolina Comum", "liters": 32.631, "plate": null, "payment": "Cartão de Crédito", "is_fuel": true, "nf": "90814"},
  "Digitalizado_20261109-0733.pdf": {"doc_date": "2026-11-06", "doc_time": "10:19", "amount": 325.0, "station": "POSTO MAXXI 03", "product": "Gasolina Comum", "liters": 48.58, "plate": null, "payment": "Dinheiro", "is_fuel": true, "nf": "371456"},
  "Digitalizado_20261111-1221.pdf": {"doc_date": "2026-11-10", "doc_time": "11:35", "amount": 133.16, "station": "AVALLON COMBUSTIVEIS LTDA", "product": "Gasolina Comum", "liters": 20.33, "plate": null, "payment": "Cartão de Crédito", "is_fuel": true, "nf": "103308"},
  "Digitalizado_20261116-1251.pdf": {"doc_date": "2026-11-13", "doc_time": "10:07", "amount": 200.0, "station": "PLANALTO PETROLEO UNIAO LTDA", "product": "Diesel S10 Comum", "liters": 26.35, "plate": "RSS1D29", "payment": "Dinheiro", "is_fuel": true, "nf": "533816"},
  "Digitalizado_20261119-0854.pdf": {"doc_date": "2026-11-17", "doc_time": "11:16", "amount": 329.26, "station": "PLANALTO PETROLEO BOLA LTDA", "product": "Diesel S10 Aditivado", "liters": 43.96, "plate": "RSS1D29", "payment": "Dinheiro", "is_fuel": true, "nf": "127267"},
  "Digitalizado_20261119-1415.pdf": {"doc_date": "2026-11-19", "doc_time": "12:42", "amount": 472.31, "station": "AVALLON COMBUSTIVEIS LTDA", "product": "Óleo Diesel B S10", "liters": 61.74, "plate": null, "payment": "Cartão de Crédito", "is_fuel": true, "nf": "13048"},
  "Digitalizado_20261127-1058.pdf": {"doc_date": "2026-11-25", "doc_time": "16:15", "amount": 238.12, "station": "MAXXI DM PETROLEO LTDA", "product": "Gasolina Comum", "liters": 36.691, "plate": null, "payment": "Cartão de Crédito", "is_fuel": true, "nf": "4454"},
  "Digitalizado_20261128-2014.pdf": {"doc_date": "2026-11-28", "doc_time": "19:30", "amount": 300.3, "station": "POSTO DRIVE", "product": "Gasolina C Comum", "liters": 44.227, "plate": null, "payment": "PIX", "is_fuel": true, "nf": "4091", "note": "Cupom emitido em contingência — pendente de autorização"},
  "Digitalizado_20261201-0747.pdf": {"doc_date": "2026-11-27", "doc_time": "11:02", "amount": 400.0, "station": "PLANALTO PETROLEO BOLA LTDA", "product": "Diesel S10 Aditivado", "liters": 54.87, "plate": "RSS1D29", "payment": "Dinheiro", "is_fuel": true, "nf": "127780"},
};

export function enrichFuelRecord(record) {
  const ocr = FUEL_OCR_BY_FILENAME[record.file_name];
  if (!ocr) return record;
  return {
    ...record,
    doc_date: ocr.doc_date || record.doc_date,
    doc_time: ocr.doc_time || record.doc_time,
    amount: ocr.amount ?? record.amount,
    station: ocr.station || record.station,
    product: ocr.product,
    liters: ocr.liters,
    plate: ocr.plate,
    payment: ocr.payment,
    is_fuel: ocr.is_fuel !== false,
    note: ocr.note,
    nf: ocr.nf,
    status: record.ledger_entry_id ? 'conciliado' : (ocr.amount != null ? 'documento' : record.status),
  };
}
