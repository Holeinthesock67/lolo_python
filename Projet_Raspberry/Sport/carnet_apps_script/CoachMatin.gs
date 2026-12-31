/**
 * Point coach du matin — Coach IA Gemini (si GEMINI_API_KEY est configurée dans les
 * Propriétés du script) avec repli automatique sur le moteur déterministe v2.5.
 * Peut aussi être relancé à la demande depuis le Carnet via recalculerCoach().
 */

function recalculerCoach() {
  return pointCoachMatin(true);
}

function pointCoachMatin(force) {
  const tz = 'Europe/Paris';
  const now = new Date();
  const today = Utilities.formatDate(now, tz, 'yyyy-MM-dd');
  const ss = SpreadsheetApp.openById(SHEET_ID);

  // Éviter un doublon si le point du jour existe déjà (sauf recalcul forcé)
  let coachSheet = ss.getSheetByName('Coach');
  if (!coachSheet) {
    coachSheet = ss.insertSheet('Coach');
    coachSheet.appendRow(['Date', 'Verdict', 'Séance du jour', 'Pourquoi', 'Nutrition', 'À faire', 'Fiabilité']);
  }
  const existingCoach = coachSheet.getDataRange().getDisplayValues().slice(1);
  const existingIdx = existingCoach.findIndex(r => String(r[0]).trim() === today);
  if (existingIdx >= 0 && !force) {
    Logger.log('Point coach déjà présent pour ' + today);
    return { ok: true, mode: 'existant', verdict: existingCoach[existingIdx][1] };
  }

  // 1. Lecture de la feuille « Coach – Carnet »
  const readSheet = (name) => {
    const sh = ss.getSheetByName(name);
    if (!sh) return [];
    const vals = sh.getDataRange().getDisplayValues();
    while (vals.length && vals[vals.length - 1].every(c => c === '')) vals.pop();
    return vals.slice(1).filter(r => r[0] && String(r[0]).trim() !== '');
  };

  const regRows = readSheet('Réglages');
  const R = {};
  regRows.forEach(r => { if (r[0]) R[String(r[0]).trim()] = String(r[1] || '').trim(); });

  const Q = _dedupeRows('q', readSheet('Quotidien'));
  const S = _dedupeRows('s', readSheet('Soir'));
  const M = _dedupeRows('m', readSheet('Mesures'));
  const T = _dedupeRows('t', readSheet('Tension'));
  const F = _dedupeRows('f', readSheet('FTP'));
  const B = _dedupeRows('b', readSheet('Biologie'));

  // 2. Lecture des exports Raspberry Pi sur Drive
  const snapTxt = getDriveFileText('coach_snapshot.md');
  const metricsTxt = getDriveFileText('coach_metrics.json');
  const dailyTxt = getDriveFileText('daily.csv');
  const actsTxt = getDriveFileText('activities.csv');

  let metrics = null;
  if (metricsTxt) {
    try { metrics = JSON.parse(metricsTxt); } catch (_) { metrics = null; }
  }
  const daily = dailyTxt ? _parseCsv(dailyTxt) : [];
  const acts = actsTxt ? _parseCsv(actsTxt) : [];

  // Vérification fraîcheur instantané
  let snapDate = null;
  if (snapTxt) {
    const mSnap = snapTxt.match(/Instantané coach\s*[–-]\s*(\d{4}-\d{2}-\d{2})/);
    if (mSnap) snapDate = mSnap[1];
  }
  const snapFresh = snapDate === today;

  // 3. Audit physiologique (daily.csv + check-in)
  const fiabNotes = [];
  let cert = 85;
  if (!snapTxt) { fiabNotes.push('coach_snapshot.md introuvable'); cert -= 20; }
  else if (!snapFresh) { fiabNotes.push('instantané daté du ' + (snapDate || '?') + ' (VFC/FC repos du jour non utilisés)'); cert -= 20; }
  if (!metrics) { fiabNotes.push('coach_metrics.json indisponible'); cert -= 10; }
  if (!daily.length) { fiabNotes.push('daily.csv indisponible'); cert -= 15; }

  // VFC et FC repos sur daily.csv (uniquement si instantané du jour)
  let hrv7 = null, hrvLo = null, hrvHi = null, hrvLowNights = 0;
  let rhr7 = null, rhr28 = null, rhrDiff = null;
  let sleepAvg7 = null, sleep2Short = false;
  if (daily.length && snapFresh) {
    const d7Start = _addDays(today, -6);
    const dBaseStart = _addDays(today, -34);
    const dBaseEnd = _addDays(today, -7);

    const hrvCur = _colNums(daily, 'hrv_last_night', d7Start, today);
    const hrvBase = _colNums(daily, 'hrv_last_night', dBaseStart, dBaseEnd);
    if (hrvCur.length >= 3 && hrvBase.length >= 14) {
      const m = _avg(hrvBase);
      const sd = _pstdev(hrvBase);
      hrvLo = m - 0.75 * sd;
      hrvHi = m + 0.75 * sd;
      hrv7 = _avg(hrvCur);
      // Nombre de nuits récentes consécutives (parmi les 7 derniers jours avec mesure) sous le corridor
      const recentHrv = daily.filter(r => r.day >= d7Start && r.day <= today && _num(r.hrv_last_night) != null);
      for (let i = recentHrv.length - 1; i >= 0; i--) {
        if (_num(recentHrv[i].hrv_last_night) < hrvLo) hrvLowNights++;
        else break;
      }
    }

    const rhrCur = _colNums(daily, 'resting_hr', d7Start, today);
    const rhrBase = _colNums(daily, 'resting_hr', dBaseStart, dBaseEnd);
    if (rhrCur.length && rhrBase.length) {
      rhr7 = _avg(rhrCur);
      rhr28 = _avg(rhrBase);
      rhrDiff = rhr7 - rhr28;
    }

    const sl7 = _colNums(daily, 'sleep_seconds', d7Start, today);
    if (sl7.length) sleepAvg7 = _avg(sl7) / 3600;

    // Sommeil < 6 h deux nuits de suite
    const last2Days = [_addDays(today, -1), today];
    const sl2 = last2Days.map(d => {
      const row = daily.find(r => r.day === d);
      return row ? _num(row.sleep_seconds) : null;
    });
    if (sl2[0] != null && sl2[1] != null && sl2[0] < 21600 && sl2[1] < 21600) {
      sleep2Short = true;
    }
  }

  // Check-in du jour (ou dernier disponible)
  const qToday = Q.find(r => r[0] === today);
  const qUse = qToday || Q[Q.length - 1] || null;
  if (!qToday) {
    fiabNotes.push(qUse ? 'check-in du jour absent (repris du ' + _dstr(qUse[0]) + ')' : 'aucun check-in disponible');
    cert -= 10;
  }
  const mental = qUse ? _num(qUse[1]) : null;
  const fatigue = qUse ? _num(qUse[2]) : null;
  const zones = qUse && qUse[4] ? String(qUse[4]).split(/,\s*/).filter(z => z && z.toLowerCase() !== 'aucune') : [];
  const pain = qUse ? _num(qUse[5]) : null;
  const ill = qUse ? String(qUse[6] || 'aucun').trim().toLowerCase() : 'aucun';

  // Charge aiguë / chronique
  let acwr = metrics && metrics.load ? _num(metrics.load.acwr) : null;
  let acwrSource = 'Garmin';
  if (acwr == null) {
    // Repli : ratio RPE × durée semaine / moyenne 4 précédentes
    const rpeRatio = _rpeWeeklyRatio(S, today);
    if (rpeRatio != null) { acwr = rpeRatio; acwrSource = 'RPE×durée'; }
  }

  // 4. Signaux comptés (grille v2.3)
  const signals = [];
  const hrvAlert = hrvLowNights >= 3;
  const hrvWatch = hrvLowNights === 1 || hrvLowNights === 2;
  const rhrHigh = rhrDiff != null && rhrDiff >= 3;
  const mentalHigh = mental != null && mental >= 4;
  const fatigueHigh = fatigue != null && fatigue >= 4;
  const painHigh = zones.length > 0 && pain != null && pain >= 4;
  const acwrHigh = acwr != null && acwr > 1.3;
  const illCold = ill === 'au-dessus du cou';
  const illGeneral = ill === 'général';

  if (hrvAlert) signals.push('alerte VFC (' + hrvLowNights + ' nuits sous le corridor)');
  if (rhrHigh) signals.push('FC repos +' + _fmt(rhrDiff, 1) + ' bpm');
  if (sleep2Short) signals.push('sommeil < 6 h × 2 nuits');
  if (mentalHigh) signals.push('charge mentale ' + mental + '/5');
  if (fatigueHigh) signals.push('fatigue ' + fatigue + '/5');
  if (painHigh) signals.push('douleur ' + zones.join(', ').toLowerCase() + ' ' + pain + '/10');
  if (acwrHigh) signals.push('rapport charge ' + acwrSource + ' ' + _fmt(acwr, 2) + ' (> 1,3)');
  if (illCold) signals.push('maladie au-dessus du cou');
  if (illGeneral) signals.push('maladie générale');

  // 5. Contexte : semainier, pilotage 4×4, météo dimanche
  const aerHigh = metrics && metrics.balance && metrics.balance.aer_high ? _num(metrics.balance.aer_high.value) : null;
  const anaer = metrics && metrics.balance && metrics.balance.anaer ? _num(metrics.balance.anaer.value) : null;
  const [ahMin, ahMax] = _parseRange(R['Cible aérobie intense 4 sem (charge Garmin)'] || '150–300');
  const anaerCap = _num(R['Plafond anaérobie 4 sem (charge Garmin)']) ?? 250;
  if (!R['Cible aérobie intense 4 sem (charge Garmin)']) fiabNotes.push('cible aérobie intense absente de Réglages');

  const ftpTest = F.filter(r => _num(r[1]) != null).slice(-1)[0];
  const ftpGarmin = metrics && metrics.ftp ? _num(metrics.ftp.watts) : null;
  const ftpRef = ftpGarmin ? { w: ftpGarmin, src: 'FTP Garmin' }
    : (ftpTest ? { w: _num(ftpTest[1]), src: 'test du ' + _dstr(ftpTest[0]) } : null);

  const htPctStr = R['Home trainer Zone 2 (% FTP)'] || '55–62';
  const [htA, htB] = _parseRange(htPctStr);
  const htWatts = (ftpRef && htA && htB)
    ? Math.round(ftpRef.w * htA / 100) + '–' + Math.round(ftpRef.w * htB / 100) + ' W (' + htPctStr + ' % de ' + Math.round(ftpRef.w) + ' W, ' + ftpRef.src + ')'
    : htPctStr + ' % du FTP';

  const sundayWeather = _parseSundaySection(snapTxt);
  const dow = Number(Utilities.formatDate(now, tz, 'u')); // 1=lun ... 7=dim
  const month = Number(Utilities.formatDate(now, tz, 'M')); // 1..12
  const winter = [11, 12, 1, 2, 3].includes(month);
  const isoWk = Number(Utilities.formatDate(now, tz, 'w'));
  const parite = String(R['4×4 du jeudi : semaines ISO'] || 'paires').toLowerCase().startsWith('p') ? 0 : 1;
  const plannedVo2Week = (isoWk % 2) === parite;
  const tueDate = _addDays(today, 2 - dow);
  const fifthTue = Number(tueDate.slice(8, 10)) >= 29;

  const yesterday = _addDays(today, -1);
  const yestSoir = S.find(r => r[0] === yesterday);
  const yestWatchRpe = Math.max(0, ...acts.filter(a => a.day === yesterday && _num(a.rpe) != null).map(a => _num(a.rpe)));
  const yestRpe = yestWatchRpe > 0 ? yestWatchRpe : (yestSoir ? _num(yestSoir[1]) : null);
  const yestStrength = acts.some(a => a.day === yesterday && a.type === 'strength_training');
  const armJointPain = zones.some(z => /épaule|coude/i.test(z));

  // Pilotage du 4×4 par aérobie intense (jamais la veille ni le lendemain du CrossFit, 1 seul/semaine)
  let want4x4 = false;
  if (dow === 2 && fifthTue) {
    want4x4 = !(ahMax != null && aerHigh != null && aerHigh > ahMax);
  } else if (dow === 4 && !fifthTue) {
    if (yestStrength) want4x4 = false; // garde-fou séquence A–CrossFit–B décalée au mercredi
    else if (aerHigh != null && ahMax != null && aerHigh > ahMax) want4x4 = false;
    else if (aerHigh != null && ahMin != null && aerHigh < ahMin) want4x4 = true; // sous la cible → 4×4 si aucun signal
    else want4x4 = plannedVo2Week;
  }

  // Type de séance du jour (semainier v2.5)
  let dayType, baseSession;
  const v44Desc = '4×4 VO2max (≈ 40 min) : échauffement 10–15 min, 4 × 4 min à 90–95 % FCmax (≈ 106–120 % FTP), 3 min récup active, retour au calme 5–10 min, ' +
    (winter ? 'sur home trainer avec ventilateur puissant.' : 'en côte régulière en extérieur.');

  if (dow === 1) {
    dayType = 'gym';
    baseSession = 'Home gym Séance A (≈ 40 min, RIR 1–2) : bloc 1 (4 tours) développé incliné 30° 4×8–10 + tractions neutres 4×5–8, pull-apart 4×15 ; bloc 2 (6 tours) Bulgarian split squat 3×8–12/jambe + relevés de genoux 6×5–8 ; bloc 3 rowing aux anneaux 3×8–12.';
  } else if (dow === 2) {
    if (fifthTue && want4x4) {
      dayType = 'vo2';
      baseSession = '5e mardi (pas de CrossFit) : ' + v44Desc;
    } else if (fifthTue) {
      dayType = 'bike';
      baseSession = '5e mardi (aérobie intense au-dessus de la cible) : 45 min en Zone 2.';
    } else {
      dayType = 'wod';
      baseSession = 'CrossFit (1 h) : WOD métabolique. Veto sur les mouvements balistiques d\'épaule lourds (kipping, snatch).';
    }
  } else if (dow === 3) {
    dayType = 'rest';
    baseSession = 'Repos actif : marche 30–60 min et mobilité légère, sans intensité. Objectif 7 000–8 000 pas.';
  } else if (dow === 4) {
    if (yestStrength) {
      dayType = 'swim';
      baseSession = 'Récupération (musculation effectuée hier mercredi) : piscine facile 30 min ou repos/mobilité, 4×4 reporté.';
    } else if (want4x4 && signals.length === 0 && !(yestRpe != null && yestRpe >= 8)) {
      dayType = 'vo2';
      baseSession = 'Midi : piscine facile 30 min (récupération). Soir : ' + v44Desc;
    } else {
      dayType = 'swim';
      baseSession = 'Piscine 45 min en Zone 2 (zones FC ≈ 10 bpm plus basses qu\'à vélo).' +
        (aerHigh != null && ahMax != null && aerHigh > ahMax ? ' Pas de 4×4 ce soir (aérobie intense au-dessus de la cible).' : '');
    }
  } else if (dow === 5) {
    dayType = 'gym';
    baseSession = 'Home gym Séance B_opt (≈ 40 min, RIR 1–2) : élévations latérales poulie basse 3×12–15 + B-Stance RDL 3×8–12/j, leg curl poulie 3×10–15/j, tirage poulie unilatéral 3×10/côté + pompes lestées 3×8–15, triceps corde 2–3×10–12 + curl marteau 2–3×10–12.';
  } else if (dow === 6) {
    dayType = 'gymC';
    baseSession = 'Séance C Express optionnelle (15 min max, Rappel Dos & Bras) : tractions neutres 2–3×5, skull crusher haltères prise neutre 2–3×12, curl biceps 12 kg 2–3×12.' +
      (sundayWeather ? ' Dimanche probable : ' + sundayWeather.summary + '.' : '');
  } else {
    dayType = 'bike';
    if (sundayWeather && sundayWeather.indoor) {
      baseSession = 'Home trainer 60–75 min en Zone 2 à ' + htWatts + ', ventilateur (' + sundayWeather.reason + '). Alternative plein air : VTT ou footing souple 35 min Z2 ; sinon repos sans culpabilité.';
    } else {
      baseSession = 'Vélo route 2 h 100 % Zone 2 (IF ≈ 0,60–0,65)' + (sundayWeather && sundayWeather.slot ? ', départ recommandé sur le créneau ' + sundayWeather.slot : '') + '. Eau + électrolytes.';
    }
  }

  // Garde-fou : séance très dure la veille (RPE >= 8) suivie de force ou 4×4
  if (yestRpe != null && yestRpe >= 8 && (dayType === 'gym' || dayType === 'gymC' || dayType === 'vo2')) {
    signals.push('séance dure hier (RPE ' + yestRpe + '/10)');
  }

  // 6. Arbitrage (Verdict)
  let verdict = 'Maintenue';
  let sessionTxt = baseSession;

  if (illGeneral || (hrvAlert && (rhrHigh || sleep2Short || fatigueHigh))) {
    verdict = 'Repos';
    sessionTxt = illGeneral
      ? 'Repos complet (symptômes généraux). Reprise douce après disparition des symptômes.'
      : 'Repos complet (alerte VFC combinée à un autre signal physiologique). Marche douce si envie.';
  } else if (illCold) {
    verdict = 'Allégée';
    sessionTxt = 'Rhume léger (au-dessus du cou) : séance courte et facile en Zone 2 (30–40 min), aucune intensité.';
  } else if (dayType === 'rest') {
    verdict = 'Maintenue';
  } else if (dayType === 'gymC') {
    if (signals.length >= 2 || hrvAlert || armJointPain) {
      verdict = 'Repos';
      sessionTxt = 'Séance C annulée (optionnelle : ' + (armJointPain ? 'gêne épaule/coude' : 'signaux de fatigue/VFC') + ') pour préserver le vélo de demain.' +
        (sundayWeather ? ' Dimanche probable : ' + sundayWeather.summary + '.' : '');
    } else if (signals.length === 1) {
      verdict = 'Allégée';
      sessionTxt = 'Séance C allégée (bras seuls, 10 min max) : skull crusher 2×12 + curl biceps 2×12, pas de tractions.' +
        (sundayWeather ? ' Dimanche probable : ' + sundayWeather.summary + '.' : '');
    } else {
      verdict = 'Maintenue';
    }
  } else if (signals.length >= 2 || hrvAlert) {
    verdict = 'Allégée';
    const lightMap = {
      vo2: '4×4 supprimé → 45 min en Zone 2' + (dow === 4 ? ' (et piscine 30 min faciles à midi).' : '.'),
      wod: 'CrossFit allégé : scaling, charges −20 %, pas de sprint final.',
      gym: 'Home gym allégé (' + (dow === 1 ? 'Séance A' : 'Séance B_opt') + ') : 1 série de moins par exercice, RIR 3.',
      bike: (sundayWeather && sundayWeather.indoor)
        ? 'Home trainer allégé : 45–60 min en Zone 2 à ' + htWatts + ', ou repos sans culpabilité.'
        : 'Vélo raccourci à 60–90 min en Zone 2.',
      swim: 'Piscine allégée : 30 min faciles.'
    };
    sessionTxt = lightMap[dayType] || baseSession;
  } else if (dow === 7 && sundayWeather && sundayWeather.indoor) {
    verdict = 'Remplacée';
  } else {
    verdict = 'Maintenue';
    if (signals.length === 1) {
      sessionTxt += ' (1 signal : arrête si le RPE monte plus que d\'habitude.)';
    }
  }

  if (painHigh) {
    sessionTxt += ' Éviter les mouvements sollicitant : ' + zones.join(', ').toLowerCase() + '.';
  }

  // 7. Pourquoi (chiffré)
  const whyParts = [];
  whyParts.push(signals.length ? signals.length + ' signal(aux) : ' + signals.join(', ') : '0 signal compté');
  if (hrv7 != null) {
    whyParts.push('VFC 7 j ' + Math.round(hrv7) + ' ms (corridor ' + Math.round(hrvLo) + '–' + Math.round(hrvHi) + ')' + (hrvWatch ? ' [vigilance ' + hrvLowNights + ' nuit(s)]' : ''));
  }
  if (rhr7 != null) whyParts.push('FC repos ' + Math.round(rhr7) + ' vs ' + _fmt(rhr28, 1) + ' bpm (28 j)');
  if (sleepAvg7 != null) whyParts.push('sommeil 7 j ' + _fmt(sleepAvg7, 1) + ' h');
  if (mental != null || fatigue != null) whyParts.push('ressenti mental ' + (mental ?? '–') + '/5, fatigue ' + (fatigue ?? '–') + '/5');
  if (acwr != null) whyParts.push('ACWR ' + _fmt(acwr, 2));
  if (aerHigh != null) whyParts.push('aérobie intense 4 sem. ' + Math.round(aerHigh) + ' (cible ' + (R['Cible aérobie intense 4 sem (charge Garmin)'] || '150–300') + ')');
  if (anaer != null && anaer > anaerCap) whyParts.push('anaérobie ' + Math.round(anaer) + ' > plafond ' + anaerCap);
  if ((dow === 6 || dow === 7) && sundayWeather) whyParts.push('météo dimanche : ' + sundayWeather.summary);
  const pourquoi = whyParts.join(' · ') + '.';

  // 8. Nutrition
  const prot = R['Protéines (g/j)'] || '140–160';
  const weightThresh = _num(R['Seuil poids moyen 15 j pour [2–2–2] au déjeuner (kg)']) ?? 83.5;
  const weightByDay = new Map();
  M.filter(r => _days(today, r[0]) <= 15 && _num(r[1]) != null)
    .forEach(r => weightByDay.set(r[0], _num(r[1])));
  daily.filter(r => r.day && _days(today, r.day) <= 15 && _num(r.weight_kg) != null)
    .forEach(r => weightByDay.set(r.day, _num(r.weight_kg)));
  const w15Vals = Array.from(weightByDay.values());
  const w15 = w15Vals.length ? _avg(w15Vals) : null;
  const lowWeight = w15 != null && w15 < weightThresh;

  let nutrition = 'Pivot : petit-déjeuner [2–1–1], déjeuner et dîner [2–2–1], protéines ' + prot + ' g/j, 3 repas sans collation.';
  if (dow === 6) {
    if (sundayWeather && sundayWeather.indoor) {
      nutrition = 'Pivot [2–1–1] / [2–2–1] (' + prot + ' g/j) : pas de recharge ce soir si la sortie route saute (règle miroir).';
    } else {
      nutrition = 'Recharge [2–2–2] au dîner ce soir (veille de sortie longue 2 h), pivot le reste de la journée, protéines ' + prot + ' g/j.';
    }
  } else if (dow === 7) {
    if (verdict === 'Repos' || verdict === 'Remplacée') {
      nutrition = 'Sortie route sautée : pas de recharge (règle miroir). Pivot [2–1–1] / [2–2–1], protéines ' + prot + ' g/j.';
    } else {
      nutrition = 'Recharge [2–2–2] au déjeuner après la sortie longue, pivot matin et soir, protéines ' + prot + ' g/j.';
    }
  }
  if (lowWeight) {
    nutrition += ' Poids moyen 15 j ' + _fmt(w15, 1) + ' kg (< ' + _fmt(weightThresh, 1) + ') : déjeuner en [2–2–2].';
  } else if (w15 != null) {
    nutrition += ' Poids moyen 15 j ' + _fmt(w15, 1) + ' kg.';
  }

  // 9. À faire (rappels de mesures)
  const todos = [];
  if (!qToday) todos.push('Saisir le check-in du jour');
  const lastM = M[M.length - 1];
  const dM = lastM ? _days(today, lastM[0]) : null;
  if (dM == null || dM >= 5) todos.push('Pesée + tour de taille dus' + (lastM ? ' (dernier le ' + _dstr(lastM[0]) + ')' : ''));
  const lastNeck = M.slice().reverse().find(r => _num(r[3]) != null);
  const dN = lastNeck ? _days(today, lastNeck[0]) : null;
  if (dN == null || dN >= 60) todos.push('Tour de cou dû (tous les 2 mois)');
  const lastT = T[T.length - 1];
  if (!lastT) {
    todos.push('Première campagne de tension à planifier (2 mesures matin et soir, 3 j)');
  } else {
    const campRows = T.filter(r => _days(lastT[0], r[0]) <= 3);
    if (campRows.length < 6 && _days(today, lastT[0]) <= 3) todos.push('Campagne de tension en cours (' + campRows.length + '/6 prises)');
    else if (_days(today, lastT[0]) >= 90) todos.push('Nouvelle campagne de tension due');
  }
  const lastB = B[B.length - 1];
  if (!lastB || _days(today, lastB[0]) >= 365) todos.push('Bilan biologique annuel à planifier (arrêter la créatine 1–2 sem. avant)');
  if (painHigh && _painDurationDays(Q, today) > 5) todos.push('Douleur persistante > 5 jours : avis médical recommandé');
  const aFaire = todos.length ? todos.join('. ') + '.' : 'Aucune mesure due aujourd\'hui.';

  // 10. Fiabilité (version déterministe)
  fiabNotes.push('VFC au poignet, charge Garmin basée sur la FC');
  const fiabilite = '≈ ' + Math.max(40, cert) + ' % : ' + fiabNotes.join(' ; ') + '.';

  let finalRow = ["'" + today, verdict, sessionTxt, pourquoi, nutrition, aFaire, fiabilite];
  let mode = 'deterministe';

  // 11. Coach IA Gemini (si GEMINI_API_KEY configurée dans Propriétés du script), repli déterministe sinon
  const ai = _callGeminiCoach({
    today, dow, snapTxt, metricsTxt, R,
    recentQ: Q.slice(-7),
    recentS: S.slice(-7),
    recentActs: acts.slice(-10),
    recentCoach: existingCoach.filter(r => String(r[0]).trim() !== today).slice(-3),
    baseline: { verdict, seance: sessionTxt, pourquoi, nutrition, aFaire, fiabilite }
  });
  if (ai) {
    finalRow = ["'" + today, ai.verdict, ai.seance, ai.pourquoi, ai.nutrition, ai.aFaire, ai.fiabilite];
    mode = 'ia';
  }

  // Écriture dans l'onglet Coach (mise à jour sur place si recalcul du jour, sinon ajout)
  const lock = LockService.getScriptLock();
  try {
    lock.waitLock(15000);
    if (existingIdx >= 0) {
      coachSheet.getRange(existingIdx + 2, 1, 1, 7).setValues([finalRow]);
    } else {
      coachSheet.appendRow(finalRow);
    }
    SpreadsheetApp.flush();
  } finally {
    lock.releaseLock();
  }
  Logger.log('Point coach écrit pour ' + today + ' (' + mode + ') : ' + finalRow[1]);
  return { ok: true, mode: mode, verdict: finalRow[1] };
}

function _callGeminiCoach(ctx) {
  const props = PropertiesService.getScriptProperties();
  const apiKey = (props.getProperty('GEMINI_API_KEY') || '').trim();
  if (!apiKey) return null;
  const model = (props.getProperty('GEMINI_MODEL') || 'gemini-3.5-flash-lite').trim();

  const sys = [
    'Tu es le coach en santé et longévité de Laurent (athlète hybride, 45 ans : vélo, CrossFit, home gym, natation).',
    'Priorités : 1. santé et zéro blessure ; 2. moteur aérobie (VO2max, FTP) ; 3. silhouette athlétique (V-taper) ; 4. charge mentale minimale.',
    'Posture : diagnostic direct dès la première phrase, zéro flatterie, lecture probabiliste, factuel, court et actionnable en français.',
    'Semainier v2.5 : Lun Home Gym A (inclut Rowing anneaux 3×8–12) ; Mar CrossFit (veto kipping/snatch ; 5e mardi = 4×4) ; Mer Repos actif ; Jeu midi Piscine 45 min Z2 (30 min faciles si 4×4) + soir 4×4 piloté par aérobie intense 4 sem. vs cible Réglages ; Ven Home Gym B_opt (Leg curl 3×10–15, Tirage poulie unilatéral 3×10/côté, Pompes lestées, Triceps & Curl marteau 2–3×10–12) ; Sam Séance C Express optionnelle 15 min max (Tractions 2–3×5, Skull crusher prise neutre 2–3×12, Curl biceps 12 kg 2–3×12 ; allégée bras seuls ou annulée si fatigue/VFC/épaule/coude) ; Dim Vélo 2 h 100 % Z2 (ou home trainer 60–75 min Z2 si météo défavorable).',
    'Règles : adapte finement la séance du jour en croisant la forme (VFC, FC repos, sommeil, check-in et remarques libres), l\'historique réel des 7 derniers jours (séances faites, décalages, RPE ≥ 8 la veille, charges muscu) et la météo du jour. Ne répète jamais mécaniquement une séance si elle a déjà été faite la veille ou si une remarque signale un imprévu/douleur.',
    'IMPORTANT — Polarité des échelles Quotidien (1 à 5) : 1 = très bien (charge mentale légère, frais, sommeil excellent), 2 = bon/normal, 3 = moyen, 4 = mauvais/élevé (signal d\'alerte), 5 = très mauvais/saturé/épuisé (signal d\'alerte). Donc 2/5 signifie BON (jamais dégradé !).',
    'Nutrition : pivot [2–1–1] / [2–2–1], recharge [2–2–2] veille soir et déjeuner après sortie longue avec règle miroir, seuil poids 15 j de Réglages.',
    'Réponds STRICTEMENT en JSON valide avec les 6 clés chaînes : verdict ("Maintenue" | "Allégée" | "Remplacée" | "Repos"), seance, pourquoi, nutrition, aFaire, fiabilite (termine fiabilite par " [Coach IA]").'
  ].join('\n');

  const user = [
    'Date du jour : ' + ctx.today + ' (jour ISO ' + ctx.dow + ', 1=lun..7=dim)',
    '=== RÉGLAGES ===\n' + JSON.stringify(ctx.R),
    '=== INSTANTANÉ GARMIN & MÉTÉO (coach_snapshot.md) ===\n' + (ctx.snapTxt || 'indisponible'),
    '=== MÉTRIQUES GARMIN (coach_metrics.json) ===\n' + (ctx.metricsTxt || 'indisponible'),
    '=== 7 DERNIERS CHECK-INS (Quotidien : date, mental, fatigue, sommeil, zones, douleur, maladie, gSleep, REMARQUE, consolidé) ===\n' + JSON.stringify(ctx.recentQ),
    '=== 7 DERNIERS BILANS SOIR (RPE manuel) ===\n' + JSON.stringify(ctx.recentS),
    '=== 10 DERNIÈRES ACTIVITÉS (avec rpe montre, ef, session_rpe) ===\n' + JSON.stringify(ctx.recentActs.map(a => ({ day: a.day, type: a.type, name: a.name, min: Math.round((_num(a.duration_s) || 0) / 60), hr: a.avg_hr, np: a.norm_power, ef: a.ef, rpe: a.rpe, srpe: a.session_rpe }))),
    '=== 3 DERNIERS AVIS COACH (continuité) ===\n' + JSON.stringify(ctx.recentCoach.map(r => ({ date: r[0], verdict: r[1], seance: r[2] }))),
    '=== BASE DÉTERMINISTE (repère chiffré à enrichir/nuancer) ===\n' + JSON.stringify(ctx.baseline)
  ].join('\n\n');

  try {
    const url = 'https://generativelanguage.googleapis.com/v1beta/models/' + encodeURIComponent(model) + ':generateContent?key=' + encodeURIComponent(apiKey);
    const resp = UrlFetchApp.fetch(url, {
      method: 'post',
      contentType: 'application/json',
      muteHttpExceptions: true,
      payload: JSON.stringify({
        systemInstruction: { parts: [{ text: sys }] },
        contents: [{ role: 'user', parts: [{ text: user }] }],
        generationConfig: {
          temperature: 0.3,
          responseMimeType: 'application/json',
          responseSchema: {
            type: 'OBJECT',
            properties: {
              verdict: { type: 'STRING' },
              seance: { type: 'STRING' },
              pourquoi: { type: 'STRING' },
              nutrition: { type: 'STRING' },
              aFaire: { type: 'STRING' },
              fiabilite: { type: 'STRING' }
            },
            required: ['verdict', 'seance', 'pourquoi', 'nutrition', 'aFaire', 'fiabilite']
          }
        }
      })
    });
    if (resp.getResponseCode() !== 200) {
      Logger.log('Gemini HTTP ' + resp.getResponseCode() + ' : ' + resp.getContentText().slice(0, 300));
      return null;
    }
    const body = JSON.parse(resp.getContentText());
    const txt = body.candidates && body.candidates[0] && body.candidates[0].content && body.candidates[0].content.parts && body.candidates[0].content.parts[0] && body.candidates[0].content.parts[0].text;
    if (!txt) return null;
    const parsed = JSON.parse(txt);
    if (!parsed.verdict || !parsed.seance) return null;
    return parsed;
  } catch (e) {
    Logger.log('Gemini erreur (repli déterministe) : ' + e);
    return null;
  }
}

/* ---------- Utilitaires internes CoachMatin ---------- */

function _num(v) {
  if (v == null) return null;
  const s = String(v).replace(/[\s\u202f\u00a0]/g, '').replace(',', '.');
  if (s === '') return null;
  const n = parseFloat(s);
  return isNaN(n) ? null : n;
}

function _fmt(n, d) {
  if (n == null || isNaN(n)) return '–';
  return Number(n).toFixed(d || 0).replace('.', ',');
}

function _avg(arr) {
  return arr.length ? arr.reduce((a, b) => a + b, 0) / arr.length : null;
}

function _pstdev(arr) {
  const m = _avg(arr);
  return Math.sqrt(_avg(arr.map(x => (x - m) * (x - m))));
}

function _days(a, b) {
  return Math.round((Date.parse(a + 'T12:00:00Z') - Date.parse(b + 'T12:00:00Z')) / 864e5);
}

function _addDays(isoDate, delta) {
  const d = new Date(isoDate + 'T12:00:00Z');
  d.setUTCDate(d.getUTCDate() + delta);
  return d.toISOString().slice(0, 10);
}

function _dstr(isoDate) {
  if (!isoDate || isoDate.length < 10) return isoDate || '?';
  const months = ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.'];
  const m = Number(isoDate.slice(5, 7)) - 1;
  return Number(isoDate.slice(8, 10)) + ' ' + (months[m] || isoDate.slice(5, 7));
}

function _parseRange(s) {
  const parts = String(s || '').split(/[–-]/).map(_num);
  return [parts[0] ?? null, parts[1] ?? null];
}

function _dedupeRows(k, rows) {
  const sorted = rows.slice().sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0));
  const keyFn = (k === 't' || k === 'b') ? (r => r[0] + '|' + r[1]) : (r => r[0]);
  const map = new Map();
  sorted.forEach(r => {
    const id = keyFn(r);
    const prev = map.get(id);
    if (k === 'm' && prev) {
      const merged = prev.slice();
      r.forEach((v, j) => { if (v !== '' && v != null) merged[j] = v; });
      map.delete(id); map.set(id, merged);
    } else {
      map.delete(id); map.set(id, r);
    }
  });
  return Array.from(map.values()).sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : 0));
}

function _parseCsv(txt) {
  const lines = txt.trim().split(/\r?\n/);
  if (lines.length < 2) return [];
  const head = lines[0].split(',');
  return lines.slice(1).map(l => {
    const cols = l.split(',');
    const obj = {};
    head.forEach((h, i) => { obj[h.trim()] = cols[i] !== undefined ? cols[i].trim() : ''; });
    return obj;
  });
}

function _colNums(rows, col, start, end) {
  return rows.filter(r => r.day >= start && r.day <= end).map(r => _num(r[col])).filter(x => x != null);
}

function _parseSundaySection(snapTxt) {
  if (!snapTxt) return null;
  const idx = snapTxt.indexOf('## Sortie longue du dimanche');
  if (idx < 0) return null;
  const sec = snapTxt.slice(idx);
  const mSlot = sec.match(/Meilleur créneau\s*:\s*([^\r\n]+)/);
  const mVerd = sec.match(/Verdict météo\s*:\s*\*\*([^*]+)\*\*\s*(?:\(([^\r\n]+)\))?/);
  if (!mVerd) return null;
  const v = mVerd[1].trim().toLowerCase();
  const reason = mVerd[2] ? mVerd[2].trim() : '';
  const slot = mSlot ? mSlot[1].split('·')[0].trim() : '';
  const indoor = v.indexOf('home') >= 0;
  return {
    indoor: indoor,
    slot: slot,
    reason: reason,
    summary: mVerd[1].trim() + (reason ? ' (' + reason + ')' : '') + (slot ? ', créneau ' + slot : '')
  };
}

function _rpeWeeklyRatio(soirRows, today) {
  const monday = (s) => {
    const d = new Date(s + 'T12:00:00Z');
    d.setUTCDate(d.getUTCDate() - ((d.getUTCDay() + 6) % 7));
    return d.toISOString().slice(0, 10);
  };
  const wk = {};
  soirRows.forEach(r => {
    const load = (_num(r[1]) || 0) * (_num(r[2]) || 0);
    if (load > 0) {
      const k = monday(r[0]);
      wk[k] = (wk[k] || 0) + load;
    }
  });
  const thisMon = monday(today);
  const cur = wk[thisMon] || 0;
  const prev = [1, 2, 3, 4].map(i => wk[_addDays(thisMon, -7 * i)] || 0).filter(v => v > 0);
  return (cur > 0 && prev.length >= 2) ? cur / _avg(prev) : null;
}

function _painDurationDays(qRows, today) {
  let count = 0;
  for (let i = qRows.length - 1; i >= 0; i--) {
    const p = _num(qRows[i][5]);
    if (p != null && p >= 4) count++;
    else break;
  }
  return count;
}
