/** @OnlyCurrentDoc */
const SHEET_NAME = 'Outreach';
const SECRET = 'PUT_A_LONG_RANDOM_SECRET_HERE';

function doPost(e) {
  let answer;
  const lock = LockService.getScriptLock();
  try {
    const request = JSON.parse(e.postData.contents);
    if (request.secret !== SECRET) {
      answer = { ok: false, error: 'wrong sheet_secret in config.json, ask Anton for the current one' };
    } else {
      lock.waitLock(20000);
      answer = handle(request);
    }
  } catch (error) {
    answer = { ok: false, error: 'sheet script error: ' + error.message };
  } finally {
    lock.releaseLock();
  }
  return ContentService.createTextOutput(JSON.stringify(answer)).setMimeType(ContentService.MimeType.JSON);
}

function handle(request) {
  const sheet = SpreadsheetApp.getActiveSpreadsheet().getSheetByName(SHEET_NAME);
  if (!sheet) {
    return { ok: false, error: `no tab named "${SHEET_NAME}" in the sheet, rename the tab back or update SHEET_NAME in the sheet script` };
  }
  const header = sheet.getRange(1, 1, 1, sheet.getLastColumn()).getValues()[0].map(String);
  if (request.action === 'append') {
    return append(sheet, header, request.values || {});
  }
  const cell = (name) => {
    const index = header.indexOf(name);
    if (index < 0) {
      throw new Error(`no column "${name}" in the sheet`);
    }
    return sheet.getRange(request.row, index + 1);
  };
  const company = String(cell('Company').getValue()).trim();
  if (company !== String(request.company).trim()) {
    return { ok: false, error: `row ${request.row} is now "${company}", not "${request.company}": rows moved, run the script again` };
  }
  if (request.action === 'claim') {
    return claim(cell('Sender'), String(request.name).trim());
  }
  if (request.action === 'mark_sent') {
    return markSent(cell('Status'));
  }
  return { ok: false, error: `unknown action "${request.action}"` };
}

function claim(senderCell, name) {
  const rule = senderCell.getDataValidation();
  const criteria = rule ? rule.getCriteriaValues() : [];
  const allowed = Array.isArray(criteria[0]) ? criteria[0].map(String) : [];
  const listed = allowed.find((value) => value.toLowerCase() === name.toLowerCase());
  if (allowed.length && !listed) {
    return { ok: false, error: `"${name}" is not in the Sender dropdown (${allowed.join(', ')}): fix "name" in config.json` };
  }
  const owner = String(senderCell.getValue()).trim();
  if (!owner) {
    senderCell.setValue(listed || name);
    return { ok: true, owner: listed || name, claimed: true };
  }
  if (owner.toLowerCase() !== name.toLowerCase()) {
    return { ok: false, error: `taken by ${owner}: only ${owner} contacts this company. If you agreed to swap, change Sender in the sheet first` };
  }
  return { ok: true, owner: listed || owner, claimed: false };
}

function append(sheet, header, values) {
  const company = String(values.Company || '').trim();
  if (!company) {
    return { ok: false, error: 'the new row has no Company' };
  }
  const lastRow = sheet.getLastRow();
  const columnValues = (name) => {
    const index = header.indexOf(name);
    if (index < 0 || lastRow < 2) {
      return [];
    }
    return sheet.getRange(2, index + 1, lastRow - 1, 1).getValues().map((row) => row[0]);
  };
  if (columnValues('Company').some((value) => String(value).trim().toLowerCase() === company.toLowerCase())) {
    return { ok: false, error: `"${company}" is already in the sheet` };
  }
  const row = lastRow + 1;
  const record = header.map((name) => (name in values ? values[name] : ''));
  if (header.includes('#')) {
    record[header.indexOf('#')] = Math.max(0, ...columnValues('#').map((value) => Number(value) || 0)) + 1;
  }
  if (header.includes('Status') && !values.Status) {
    record[header.indexOf('Status')] = 'Not sent';
  }
  const body = header.indexOf('Email body (FR, ready to paste)');
  const template = header.indexOf('Email body template');
  const sender = header.indexOf('Sender');
  if (body >= 0 && template >= 0 && sender >= 0) {
    const templateCell = columnLetter(template + 1) + row;
    const senderCell = columnLetter(sender + 1) + row;
    record[body] = `=SUBSTITUTE(${templateCell},"{SENDER}",IF(${senderCell}="","Anton",${senderCell}))`;
  }
  const target = sheet.getRange(row, 1, 1, header.length);
  if (lastRow >= 2) {
    const model = sheet.getRange(2, 1, 1, header.length);
    model.copyTo(target, SpreadsheetApp.CopyPasteType.PASTE_FORMAT, false);
    model.copyTo(target, SpreadsheetApp.CopyPasteType.PASTE_DATA_VALIDATION, false);
  }
  target.setValues([record]);
  return { ok: true, row };
}

function columnLetter(index) {
  let letter = '';
  for (let rest = index; rest > 0; rest = Math.floor((rest - 1) / 26)) {
    letter = String.fromCharCode(65 + ((rest - 1) % 26)) + letter;
  }
  return letter;
}

function markSent(statusCell) {
  const status = String(statusCell.getValue()).trim() === 'LinkedIn sent' ? 'Both sent' : 'Email sent';
  statusCell.setValue(status);
  return { ok: true, status };
}
