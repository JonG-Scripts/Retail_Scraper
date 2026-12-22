// Small Excel writer: real .xlsx, numbers stay numbers, no outside library needed.
function makeXlsx(sheets) {
  const enc = new TextEncoder();
  const x = s => String(s).replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/g, '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const col = n => { let s = ''; for (n++; n; n = Math.floor((n - 1) / 26)) s = String.fromCharCode(65 + (n - 1) % 26) + s; return s; };
  const head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n', ns = 'http://schemas.openxmlformats.org/';
  const files = {};
  sheets.forEach((sh, i) => {
    const w = sh.columns.map((c, j) => Math.min(60, Math.max(c.length, ...sh.rows.map(r => String(r[j] ?? '').length)) + 3));
    const row = (cells, r) => `<row r="${r}">` + cells.map((v, j) => v === null || v === undefined || v === '' ? '' :
      typeof v === 'number' ? `<c r="${col(j)}${r}"><v>${v}</v></c>` : `<c r="${col(j)}${r}" t="inlineStr"${r === 1 ? ' s="1"' : ''}><is><t xml:space="preserve">${x(v)}</t></is></c>`).join('') + '</row>';
    const last = `${col(sh.columns.length - 1)}${sh.rows.length + 1}`;
    files[`xl/worksheets/sheet${i + 1}.xml`] = `${head}<worksheet xmlns="${ns}spreadsheetml/2006/main"><dimension ref="A1:${last}"/><sheetViews><sheetView workbookViewId="0"${i ? '' : ' tabSelected="1"'}><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>${w.map((n, j) => `<col min="${j + 1}" max="${j + 1}" width="${n}" customWidth="1"/>`).join('')}</cols><sheetData>${row(sh.columns, 1)}${sh.rows.map((r, k) => row(r, k + 2)).join('')}</sheetData><autoFilter ref="A1:${last}"/></worksheet>`;
  });
  const each = f => sheets.map(f).join('');
  files['[Content_Types].xml'] = `${head}<Types xmlns="${ns}package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>${each((s, i) => `<Override PartName="/xl/worksheets/sheet${i + 1}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>`)}</Types>`;
  files['_rels/.rels'] = `${head}<Relationships xmlns="${ns}package/2006/relationships"><Relationship Id="rId1" Type="${ns}officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>`;
  files['xl/workbook.xml'] = `${head}<workbook xmlns="${ns}spreadsheetml/2006/main" xmlns:r="${ns}officeDocument/2006/relationships"><sheets>${each((s, i) => `<sheet name="${x(s.name)}" sheetId="${i + 1}" r:id="rId${i + 1}"/>`)}</sheets></workbook>`;
  files['xl/_rels/workbook.xml.rels'] = `${head}<Relationships xmlns="${ns}package/2006/relationships">${each((s, i) => `<Relationship Id="rId${i + 1}" Type="${ns}officeDocument/2006/relationships/worksheet" Target="worksheets/sheet${i + 1}.xml"/>`)}<Relationship Id="rId99" Type="${ns}officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>`;
  files['xl/styles.xml'] = `${head}<styleSheet xmlns="${ns}spreadsheetml/2006/main"><fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts><fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills><borders count="1"><border/></borders><cellStyleXfs count="1"><xf/></cellStyleXfs><cellXfs count="2"><xf xfId="0"/><xf fontId="1" applyFont="1" xfId="0"/></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>`;
  // plain (uncompressed) zip
  const table = Array.from({ length: 256 }, (_, n) => { for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ (n >>> 1) : n >>> 1; return n >>> 0; });
  const crc = b => { let c = ~0; for (const v of b) c = table[(c ^ v) & 255] ^ (c >>> 8); return ~c >>> 0; };
  const parts = [], dir = []; let at = 0;
  for (const [name, body] of Object.entries(files)) {
    const n = enc.encode(name), b = enc.encode(body), c = crc(b);
    const common = [20, 0, 0, 0, 0x21, c & 65535, c >>> 16, b.length & 65535, b.length >>> 16, b.length & 65535, b.length >>> 16, n.length, 0];
    const h = new Uint8Array(new Uint16Array([0x4b50, 0x0403, ...common]).buffer);
    const d = new Uint8Array(new Uint16Array([0x4b50, 0x0201, 20, ...common, 0, 0, 0, 0, 0, at & 65535, at >>> 16]).buffer);
    parts.push(h, n, b); dir.push(d, n); at += h.length + n.length + b.length;
  }
  const size = dir.reduce((s, d) => s + d.length, 0), k = dir.length / 2;
  const end = new Uint8Array(new Uint16Array([0x4b50, 0x0605, 0, 0, k, k, size & 65535, size >>> 16, at & 65535, at >>> 16, 0]).buffer);
  return new Blob([...parts, ...dir, end], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' });
}
