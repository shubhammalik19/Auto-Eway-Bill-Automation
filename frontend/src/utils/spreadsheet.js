/**
 * Zero-dependency CSV and XLSX parser for client-side spreadsheet imports.
 */

export function parseCsvText(text) {
  const rows = []
  let row = []
  let cell = ''
  let inQuotes = false
  const clean = String(text || '').replace(/^\uFEFF/, '')

  for (let i = 0; i < clean.length; i += 1) {
    const ch = clean[i]
    const next = clean[i + 1]
    if (inQuotes) {
      if (ch === '"' && next === '"') {
        cell += '"'
        i += 1
      } else if (ch === '"') {
        inQuotes = false
      } else {
        cell += ch
      }
    } else if (ch === '"') {
      inQuotes = true
    } else if (ch === ',') {
      row.push(cell.trim())
      cell = ''
    } else if (ch === '\r' && next === '\n') {
      row.push(cell.trim())
      rows.push(row)
      row = []
      cell = ''
      i += 1
    } else if (ch === '\n' || ch === '\r') {
      row.push(cell.trim())
      rows.push(row)
      row = []
      cell = ''
    } else {
      cell += ch
    }
  }
  if (cell.length > 0 || row.length > 0) {
    row.push(cell.trim())
    rows.push(row)
  }
  return rows.filter((r) => r.some((v) => v !== ''))
}

async function inflateRaw(bytes) {
  const ds = new DecompressionStream('deflate-raw')
  const writer = ds.writable.getWriter()
  writer.write(bytes)
  writer.close()
  const buf = await new Response(ds.readable).arrayBuffer()
  return new TextDecoder('utf-8').decode(buf)
}

async function readZipEntries(arrayBuffer) {
  const view = new DataView(arrayBuffer)
  const bytes = new Uint8Array(arrayBuffer)
  const entries = new Map()
  let offset = 0

  while (offset + 30 <= bytes.length) {
    const sig = view.getUint32(offset, true)
    if (sig !== 0x04034b50) break
    const method = view.getUint16(offset + 8, true)
    const compSize = view.getUint32(offset + 18, true)
    const nameLen = view.getUint16(offset + 26, true)
    const extraLen = view.getUint16(offset + 28, true)
    const nameStart = offset + 30
    const name = new TextDecoder('utf-8').decode(bytes.slice(nameStart, nameStart + nameLen))
    const dataStart = nameStart + nameLen + extraLen
    const dataSlice = bytes.slice(dataStart, dataStart + compSize)
    if (method === 0) {
      entries.set(name, new TextDecoder('utf-8').decode(dataSlice))
    } else if (method === 8) {
      entries.set(name, await inflateRaw(dataSlice))
    }
    offset = dataStart + compSize
  }
  return entries
}

function colLettersToIndex(ref) {
  const letters = (ref || '').replace(/\d+/g, '')
  let idx = 0
  for (let i = 0; i < letters.length; i += 1) {
    idx = idx * 26 + (letters.charCodeAt(i) - 64)
  }
  return Math.max(0, idx - 1)
}

export async function parseXlsxFile(file) {
  const buf = await file.arrayBuffer()
  const entries = await readZipEntries(buf)
  const parser = new DOMParser()

  const sharedStrings = []
  const sstXml = entries.get('xl/sharedStrings.xml')
  if (sstXml) {
    const doc = parser.parseFromString(sstXml, 'application/xml')
    for (const si of doc.querySelectorAll('si')) {
      sharedStrings.push(si.textContent || '')
    }
  }

  const sheetKey = [...entries.keys()].find((k) => /^xl\/worksheets\/sheet\d+\.xml$/i.test(k))
  if (!sheetKey) return []
  const sheetDoc = parser.parseFromString(entries.get(sheetKey), 'application/xml')
  const rows = []

  for (const rowEl of sheetDoc.querySelectorAll('sheetData > row')) {
    const rowVals = []
    for (const c of rowEl.querySelectorAll('c')) {
      const ref = c.getAttribute('r') || ''
      const colIdx = ref ? colLettersToIndex(ref) : rowVals.length
      const type = c.getAttribute('t')
      let val = ''
      if (type === 'inlineStr') {
        val = c.querySelector('is')?.textContent || ''
      } else {
        const raw = c.querySelector('v')?.textContent || ''
        val = type === 's' ? sharedStrings[Number(raw)] ?? '' : raw
      }
      while (rowVals.length < colIdx) rowVals.push('')
      rowVals[colIdx] = String(val).trim()
    }
    if (rowVals.some((v) => v !== '')) rows.push(rowVals)
  }
  return rows
}

export async function parseSpreadsheetFile(file) {
  const name = (file?.name || '').toLowerCase()
  if (name.endsWith('.xlsx')) {
    return await parseXlsxFile(file)
  }
  const text = await file.text()
  return parseCsvText(text)
}

