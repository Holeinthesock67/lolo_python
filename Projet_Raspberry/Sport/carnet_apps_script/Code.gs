const SHEET_ID = '1rwXH-2Fop758Bk-6VTDATiySnkO9D7eyVEHn7yuZCt8';

function doGet() {
  return HtmlService.createHtmlOutputFromFile('index')
    .setTitle('Carnet du coach')
    .addMetaTag('viewport', 'width=device-width, initial-scale=1, viewport-fit=cover');
}

// Renvoie les valeurs affichées de la plage (tableau de lignes de chaînes), en-tête compris.
function getValues(range) {
  const ss = SpreadsheetApp.openById(SHEET_ID);
  const r = ss.getRange(range);
  const vals = r.getDisplayValues();
  while (vals.length && vals[vals.length - 1].every(c => c === '')) {
    vals.pop();
  }
  return vals;
}

// Ajoute une ligne en bas de l'onglet. Renvoie true. Lève une erreur explicite en cas d'échec.
function appendRow(tab, row) {
  const lock = LockService.getScriptLock();
  try {
    lock.waitLock(15000);
    const ss = SpreadsheetApp.openById(SHEET_ID);
    const sheet = ss.getSheetByName(tab);
    if (!sheet) {
      throw new Error('Onglet introuvable : ' + tab);
    }
    sheet.appendRow(row);
    SpreadsheetApp.flush();
    return true;
  } finally {
    lock.releaseLock();
  }
}

// Renvoie le texte du fichier Drive le plus récent portant ce nom, ou null s'il n'existe pas.
function getDriveFileText(name) {
  const files = DriveApp.getFilesByName(name);
  let latest = null;
  let latestTime = -1;
  while (files.hasNext()) {
    const f = files.next();
    if (f.isTrashed()) continue;
    const t = f.getLastUpdated().getTime();
    if (t > latestTime) {
      latest = f;
      latestTime = t;
    }
  }
  return latest ? latest.getBlob().getDataAsString('UTF-8') : null;
}

/**
 * À exécuter UNE SEULE FOIS depuis l'éditeur Apps Script (bouton « Exécuter »)
 * pour activer les deux tâches automatiques (PC éteint) :
 * - pointCoachMatin() chaque matin vers 7 h 30 (après la synchro du Pi à 7 h 15) ;
 * - verifDonneesSoir() chaque soir vers 22 h 00.
 */
function installerDeclencheurs() {
  supprimerDeclencheurs();
  ScriptApp.newTrigger('pointCoachMatin')
    .timeBased()
    .everyDays(1)
    .atHour(7)
    .nearMinute(30)
    .inTimezone('Europe/Paris')
    .create();
  ScriptApp.newTrigger('verifDonneesSoir')
    .timeBased()
    .everyDays(1)
    .atHour(22)
    .nearMinute(0)
    .inTimezone('Europe/Paris')
    .create();
  Logger.log('Déclencheurs installés : pointCoachMatin (~7h30) et verifDonneesSoir (~22h00).');
}

function supprimerDeclencheurs() {
  const names = ['pointCoachMatin', 'verifDonneesSoir'];
  ScriptApp.getProjectTriggers().forEach(t => {
    if (names.includes(t.getHandlerFunction())) {
      ScriptApp.deleteTrigger(t);
    }
  });
}
