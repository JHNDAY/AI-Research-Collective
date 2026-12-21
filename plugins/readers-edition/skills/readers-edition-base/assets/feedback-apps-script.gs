/**
 * Reader's Edition feedback receiver.
 * Paste into the Google Sheet's Extensions > Apps Script, then Deploy > New deployment >
 * Web app, Execute as: Me, Who has access: Anyone. The /exec address it gives is the
 * ENDPOINT in feedback.html.
 * Each submission adds one row to the "Feedback" tab (created on first use).
 */
var SHEET_NAME = 'Feedback';
// 'Document type' was added last, so rows written before it keep their columns.
var HEADERS = ['Timestamp', 'Book', 'Rating', 'Feedback', 'Suggestions', 'Name', 'Email', 'Location', 'Document type'];

function doPost(e) {
  var lock = LockService.getScriptLock();
  lock.waitLock(10000);
  try {
    var p = (e && e.parameter) || {};
    if (!p.comments && !p.suggestions) return out_('empty');
    var ss = SpreadsheetApp.getActiveSpreadsheet();
    var sh = ss.getSheetByName(SHEET_NAME) || ss.insertSheet(SHEET_NAME);
    if (sh.getLastRow() === 0) {
      sh.appendRow(HEADERS);
      sh.getRange(1, 1, 1, HEADERS.length).setFontWeight('bold');
      sh.setFrozenRows(1);
    } else if (sh.getRange(1, HEADERS.length).getValue() !== HEADERS[HEADERS.length - 1]) {
      sh.getRange(1, HEADERS.length).setValue(HEADERS[HEADERS.length - 1]).setFontWeight('bold');   // a sheet from before the Type column
    }
    // A leading = + - @ would be read as a formula; a quote mark keeps it as plain text.
    var clean = function (v, n) { v = String(v || '').slice(0, n || 500); return /^[=+\-@]/.test(v) ? "'" + v : v; };
    sh.appendRow([
      new Date(), clean(p.book), clean(p.rating, 2), clean(p.comments, 5000),
      clean(p.suggestions, 5000), clean(p.name, 200), clean(p.email, 200), clean(p.location, 200), clean(p.type, 200)
    ]);
    return out_('ok');
  } finally {
    lock.releaseLock();
  }
}

function doGet() { return out_('Reader\'s Edition feedback receiver is running.'); }

function out_(s) { return ContentService.createTextOutput(s).setMimeType(ContentService.MimeType.TEXT); }
