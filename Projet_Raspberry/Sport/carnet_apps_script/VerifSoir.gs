/**
 * Vérification du soir des données du coach — 100 % déterministe (aucun appel IA).
 * Contrôle la feuille « Coach – Carnet » et les exports Garmin du Raspberry Pi.
 * Applique uniquement les corrections sûres après sauvegarde de la feuille.
 * Envoie un e-mail court uniquement s'il y a une correction ou un point à décider.
 */

const BACKUP_FOLDER_ID = '1xCn2Ar6jNv6eMZZD2djbbVQstqNU5qpZ';
const EXPORT_FOLDER_ID = '11hyZCAJnwMwWxpUYVHEgrjzzwGd17wz0';

function verifDonneesSoir() {
  const tz = 'Europe/Paris';
  const today = Utilities.formatDate(new Date(), tz, 'yyyy-MM-dd');
  const ss = SpreadsheetApp.openById(SHEET_ID);

  const corrected = [];
  const toDecide = [];
  const garminIssues = [];
  const pendingFixes = []; // { sheet, type: 'cell'|'deleteRow', rowIdx, colIdx, value, desc }

  // Colonnes non calculées (1-based) autorisées en correction sûre
  const CALC_COLS = {
    Quotidien: [10],       // J : Sommeil consolidé
    Soir: [4],             // D : Charge séance
    Mesures: [5, 6],       // E:F : WHtR, Masse grasse
    Tension: [12, 13, 14], // L:N : Moyennes
    FTP: [4],              // D : W/kg
    Biologie: [],
    Coach: [],
    'Réglages': []
  };

  // 1. Contrôle de chaque onglet du carnet
  const tabsToCheck = ['Quotidien', 'Soir', 'Mesures', 'Tension', 'FTP', 'Biologie', 'Coach', 'Réglages'];
  tabsToCheck.forEach(tabName => {
    const sh = ss.getSheetByName(tabName);
    if (!sh) {
      if (tabName !== 'Coach') toDecide.push(tabName + ' : onglet introuvable.');
      return;
    }
    const display = sh.getDataRange().getDisplayValues();
    const raw = sh.getDataRange().getValues();
    while (display.length > 1 && display[display.length - 1].every(c => c === '')) {
      display.pop();
      raw.pop();
    }
    if (display.length <= 1) return;

    const calcSet = new Set(CALC_COLS[tabName] || []);
    const seenExact = new Map();
    const seenKey = new Map();

    // Suivi pour variations suspectes (Mesures)
    let prevWeight = null, prevWaist = null, prevNeck = null;

    for (let i = 1; i < display.length; i++) {
      const rowNum = i + 1; // 1-based
      const rowD = display[i];
      const rowR = raw[i];

      if (tabName === 'Réglages') {
        const param = String(rowD[0] || '').trim();
        if (!param) continue;
        if (seenKey.has(param)) toDecide.push('Réglages ligne ' + rowNum + ' : paramètre en doublon (« ' + param + ' »).');
        seenKey.set(param, rowNum);
        continue;
      }

      // Doublon strictement identique → suppression de la ligne la plus ancienne
      const exactSig = rowD.map(c => String(c).trim()).join('\u0001');
      if (seenExact.has(exactSig)) {
        const oldRowNum = seenExact.get(exactSig);
        pendingFixes.push({
          sheet: sh,
          type: 'deleteRow',
          rowIdx: oldRowNum,
          desc: tabName + ' (' + rowD[0] + ') : doublon identique supprimé (ligne ' + oldRowNum + ')'
        });
      }
      seenExact.set(exactSig, rowNum);

      // Contrôle date (colonne A)
      const dateStr = String(rowD[0] || '');
      const dateTrim = dateStr.trim();
      let cleanDate = dateTrim;
      if (/^\d{4}\/\d{2}\/\d{2}$/.test(dateTrim)) {
        cleanDate = dateTrim.replace(/\//g, '-');
        pendingFixes.push({
          sheet: sh, type: 'cell', rowIdx: rowNum, colIdx: 1, value: "'" + cleanDate,
          desc: tabName + ' ligne ' + rowNum + ' : date ' + dateTrim + ' → ' + cleanDate
        });
      } else if (dateStr !== dateTrim && /^\d{4}-\d{2}-\d{2}$/.test(dateTrim)) {
        pendingFixes.push({
          sheet: sh, type: 'cell', rowIdx: rowNum, colIdx: 1, value: "'" + dateTrim,
          desc: tabName + ' ligne ' + rowNum + ' : espaces retirés sur date ' + dateTrim
        });
      } else if (!/^\d{4}-\d{2}-\d{2}$/.test(dateTrim)) {
        toDecide.push(tabName + ' ligne ' + rowNum + ' : date non conforme (« ' + dateTrim + ' »).');
      } else if (dateTrim > today || dateTrim < '2025-01-01') {
        toDecide.push(tabName + ' ligne ' + rowNum + ' : date hors plage (' + dateTrim + ').');
      }

      // Espaces parasites et nombres texte avec point (hors colonnes calculées et date)
      for (let c = 1; c < rowD.length; c++) {
        const colNum = c + 1;
        if (calcSet.has(colNum)) continue;
        const valD = String(rowD[c] || '');
        const valR = rowR[c];
        if (valD !== valD.trim() && valD.trim() !== '') {
          pendingFixes.push({
            sheet: sh, type: 'cell', rowIdx: rowNum, colIdx: colNum, value: valD.trim(),
            desc: tabName + ' ' + cleanDate + ' col ' + colNum + ' : espaces retirés'
          });
        } else if (typeof valR === 'string' && /^\d+\.\d+$/.test(valR.trim())) {
          pendingFixes.push({
            sheet: sh, type: 'cell', rowIdx: rowNum, colIdx: colNum, value: parseFloat(valR.trim()),
            desc: tabName + ' ' + cleanDate + ' col ' + colNum + ' : texte « ' + valR.trim() + ' » → nombre'
          });
        }
      }

      // Clé métier pour doublon non identique
      const key = (tabName === 'Tension' || tabName === 'Biologie') ? (cleanDate + '|' + String(rowD[1] || '').trim()) : cleanDate;
      if (tabName === 'Coach' && seenKey.has(key)) {
        toDecide.push('Coach (' + cleanDate + ') : plusieurs lignes pour la même date (lignes ' + seenKey.get(key) + ' et ' + rowNum + ').');
      }
      seenKey.set(key, rowNum);

      // Contrôles de plages et colonnes calculées par onglet
      if (tabName === 'Quotidien') {
        _checkRange(toDecide, tabName, cleanDate, 'charge mentale', rowD[1], 1, 5);
        _checkRange(toDecide, tabName, cleanDate, 'fatigue', rowD[2], 1, 5);
        _checkRange(toDecide, tabName, cleanDate, 'sommeil ressenti', rowD[3], 1, 5);
        _checkRange(toDecide, tabName, cleanDate, 'douleur', rowD[5], 0, 10);
        _checkRange(toDecide, tabName, cleanDate, 'score sommeil Garmin', rowD[7], 0, 100);
        const ill = String(rowD[6] || '').trim().toLowerCase();
        if (ill && !['aucun', 'au-dessus du cou', 'général'].includes(ill)) {
          toDecide.push('Quotidien (' + cleanDate + ') : valeur maladie inhabituelle (« ' + rowD[6] + ' »).');
        }
        if (rowD[3] && !rowD[9]) {
          toDecide.push('Quotidien (' + cleanDate + ') : colonne calculée Sommeil consolidé (J) vide.');
        }
      } else if (tabName === 'Soir') {
        _checkRange(toDecide, tabName, cleanDate, 'RPE', rowD[1], 0, 10);
        _checkRange(toDecide, tabName, cleanDate, 'durée', rowD[2], 0, 300);
        if (rowD[1] && rowD[2] && !rowD[3]) {
          toDecide.push('Soir (' + cleanDate + ') : colonne calculée Charge (D) vide.');
        }
      } else if (tabName === 'Mesures') {
        const w = _num(rowD[1]), waist = _num(rowD[2]), neck = _num(rowD[3]);
        _checkRange(toDecide, tabName, cleanDate, 'poids', rowD[1], 40, 200);
        _checkRange(toDecide, tabName, cleanDate, 'tour de taille', rowD[2], 50, 150);
        _checkRange(toDecide, tabName, cleanDate, 'tour de cou', rowD[3], 25, 60);
        const isRecent = /^\d{4}-\d{2}-\d{2}$/.test(cleanDate) && _days(today, cleanDate) <= 14;
        if (isRecent && w != null && prevWeight != null && Math.abs(w - prevWeight) >= 3) {
          toDecide.push('Mesures (' + cleanDate + ') : variation poids suspecte (' + _fmt(prevWeight, 1) + ' → ' + _fmt(w, 1) + ' kg).');
        }
        if (isRecent && waist != null && prevWaist != null && Math.abs(waist - prevWaist) >= 3) {
          toDecide.push('Mesures (' + cleanDate + ') : variation tour de taille suspecte (' + _fmt(prevWaist, 1) + ' → ' + _fmt(waist, 1) + ' cm).');
        }
        if (isRecent && neck != null && prevNeck != null && Math.abs(neck - prevNeck) >= 2) {
          toDecide.push('Mesures (' + cleanDate + ') : variation tour de cou suspecte (' + _fmt(prevNeck, 1) + ' → ' + _fmt(neck, 1) + ' cm).');
        }
        if (w != null) prevWeight = w;
        if (waist != null) prevWaist = waist;
        if (neck != null) prevNeck = neck;
      } else if (tabName === 'Tension') {
        const mom = String(rowD[1] || '').trim().toLowerCase();
        if (mom && mom !== 'matin' && mom !== 'soir') {
          toDecide.push('Tension (' + cleanDate + ') : moment inhabituel (« ' + rowD[1] + ' »).');
        }
        [2, 5, 8].forEach(c => _checkRange(toDecide, tabName, cleanDate, 'sys', rowD[c], 70, 250));
        [3, 6, 9].forEach(c => _checkRange(toDecide, tabName, cleanDate, 'dia', rowD[c], 40, 150));
        [4, 7, 10].forEach(c => _checkRange(toDecide, tabName, cleanDate, 'pouls', rowD[c], 30, 200));
        if (rowD[2] && (!rowD[11] || !rowD[12])) {
          toDecide.push('Tension (' + cleanDate + ') : moyennes calculées (L:N) vides.');
        }
      } else if (tabName === 'FTP') {
        _checkRange(toDecide, tabName, cleanDate, 'FTP', rowD[1], 50, 600);
        _checkRange(toDecide, tabName, cleanDate, 'poids', rowD[2], 40, 200);
      }
    }
  });

  // 2. Application des corrections sûres (UNIQUEMENT après sauvegarde réussie)
  let backupName = null;
  if (pendingFixes.length > 0) {
    try {
      const folder = DriveApp.getFolderById(BACKUP_FOLDER_ID);
      backupName = 'Coach – Carnet – sauvegarde ' + today;
      DriveApp.getFileById(SHEET_ID).makeCopy(backupName, folder);
    } catch (e) {
      toDecide.push('Échec de la sauvegarde préalable (' + e.message + ') : aucune correction appliquée.');
      pendingFixes.length = 0;
    }
  }

  if (pendingFixes.length > 0) {
    const lock = LockService.getScriptLock();
    try {
      lock.waitLock(15000);
      // D'abord les corrections de cellules
      pendingFixes.filter(f => f.type === 'cell').forEach(f => {
        f.sheet.getRange(f.rowIdx, f.colIdx).setValue(f.value);
        corrected.push(f.desc);
      });
      // Ensuite les suppressions de lignes, en partant du bas pour ne pas décaler les index
      const deletes = pendingFixes.filter(f => f.type === 'deleteRow').sort((a, b) => b.rowIdx - a.rowIdx);
      const deletedSet = new Set();
      deletes.forEach(f => {
        const k = f.sheet.getName() + '#' + f.rowIdx;
        if (!deletedSet.has(k)) {
          f.sheet.deleteRow(f.rowIdx);
          deletedSet.add(k);
          corrected.push(f.desc);
        }
      });
      SpreadsheetApp.flush();
    } finally {
      lock.releaseLock();
    }
  }

  // 3. Contrôle de l'export Garmin du Raspberry Pi (lecture seule)
  try {
    const expFolder = DriveApp.getFolderById(EXPORT_FOLDER_ID);
    const expectedFiles = ['coach_snapshot.md', 'coach_metrics.json', 'daily.csv', 'activities.csv', 'weather_daily.csv'];
    const fileMap = {};
    const it = expFolder.getFiles();
    while (it.hasNext()) {
      const f = it.next();
      if (f.isTrashed()) continue;
      const n = f.getName();
      if (!fileMap[n] || f.getLastUpdated().getTime() > fileMap[n].getLastUpdated().getTime()) {
        fileMap[n] = f;
      }
    }

    expectedFiles.forEach(name => {
      const f = fileMap[name];
      if (!f) {
        garminIssues.push(name + ' absent du dossier « Coach - Garmin export ».');
      } else {
        const modDay = Utilities.formatDate(f.getLastUpdated(), tz, 'yyyy-MM-dd');
        if (modDay !== today) {
          garminIssues.push(name + ' non mis à jour aujourd\'hui (dernière modif : ' + modDay + ').');
        }
      }
    });

    if (fileMap['coach_snapshot.md']) {
      const txt = fileMap['coach_snapshot.md'].getBlob().getDataAsString('UTF-8');
      const m = txt.match(/Instantané coach\s*[–-]\s*(\d{4}-\d{2}-\d{2})/);
      if (!m || m[1] !== today) {
        garminIssues.push('coach_snapshot.md daté du ' + (m ? m[1] : '?') + ' au lieu du ' + today + '.');
      }
    }

    if (fileMap['coach_metrics.json']) {
      try {
        const j = JSON.parse(fileMap['coach_metrics.json'].getBlob().getDataAsString('UTF-8'));
        if (j.date !== today) garminIssues.push('coach_metrics.json daté du ' + (j.date || '?') + '.');
        ['load', 'balance', 'ftp', 'oms'].forEach(k => {
          if (!(k in j)) garminIssues.push('coach_metrics.json : bloc « ' + k + ' » absent.');
        });
      } catch (_) {
        garminIssues.push('coach_metrics.json illisible (JSON invalide).');
      }
    }

    if (fileMap['daily.csv']) {
      const rows = _parseCsv(fileMap['daily.csv'].getBlob().getDataAsString('UTF-8'));
      const daysPresent = new Set(rows.map(r => r.day));
      const missingDays = [];
      for (let d = 0; d < 7; d++) {
        const dt = _addDays(today, -d);
        if (!daysPresent.has(dt)) missingDays.push(dt);
      }
      if (missingDays.length) {
        garminIssues.push('daily.csv : jour(s) absent(s) sur les 7 derniers jours : ' + missingDays.join(', ') + '.');
      }
    }

    if (fileMap['activities.csv']) {
      const rows = _parseCsv(fileMap['activities.csv'].getBlob().getDataAsString('UTF-8'));
      const seenId = new Set();
      let dupCount = 0;
      rows.forEach(r => {
        if (r.activity_id && seenId.has(r.activity_id)) dupCount++;
        if (r.activity_id) seenId.add(r.activity_id);
      });
      if (dupCount > 0) garminIssues.push('activities.csv : ' + dupCount + ' doublon(s) d\'activity_id.');
    }
  } catch (e) {
    garminIssues.push('Impossible de lire le dossier « Coach - Garmin export » : ' + e.message);
  }

  // 4. Compte rendu par e-mail UNIQUEMENT s'il y a quelque chose à signaler
  if (!corrected.length && !toDecide.length && !garminIssues.length) {
    Logger.log('Vérification du soir ' + today + ' : tout est propre, aucun e-mail envoyé.');
    return 'propre';
  }

  const lines = ['Vérification du soir – ' + today, ''];
  if (corrected.length) {
    lines.push('CORRIGÉ (sauvegarde : ' + backupName + ') :');
    corrected.forEach(c => lines.push('- ' + c));
    lines.push('');
  }
  if (toDecide.length) {
    lines.push('À DÉCIDER :');
    toDecide.forEach((d, idx) => lines.push((idx + 1) + '. ' + d));
    lines.push('');
  }
  if (garminIssues.length) {
    lines.push('EXPORT GARMIN :');
    garminIssues.forEach(g => lines.push('- ' + g));
    lines.push('');
  }

  const email = Session.getEffectiveUser().getEmail();
  MailApp.sendEmail(email, '[Carnet du coach] Vérification du soir – ' + today, lines.join('\n'));
  Logger.log('Compte rendu envoyé à ' + email);
  return 'alerte envoyée';
}

function _checkRange(list, tab, date, label, val, min, max) {
  if (val === '' || val == null) return;
  const n = _num(val);
  if (n == null) {
    list.push(tab + ' (' + date + ') : ' + label + ' non numérique (« ' + val + ' »).');
  } else if (n < min || n > max) {
    list.push(tab + ' (' + date + ') : ' + label + ' hors plage (' + val + ', attendu ' + min + '–' + max + ').');
  }
}
