'use strict';
/* engine.js - 게임 공통 엔진 (game_template.html 에서 build_child.py 가 만든다. 직접 고치지 말고 원본을 고칠 것) */
const APP_VERSION = '0.1.0';
const PARAMS = new URLSearchParams(location.search);
const AUTO = PARAMS.get('auto') !== null;     // 자동 테스트 모드 (사람이 할 때는 쓰지 않음)
const TS = AUTO ? 0.08 : 1;                    // 자동 테스트에서는 시간을 줄인다
const MIN_RT = 150 * TS;                       // 이 값보다 빠른 터치는 '성급한 터치'
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const sleep = ms => new Promise(r => setTimeout(r, ms * TS));
const uuid = () => (window.crypto && crypto.randomUUID) ? crypto.randomUUID()
  : 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, c => { const r = Math.random() * 16 | 0; return (c === 'x' ? r : (r & 3 | 8)).toString(16); });
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const rand = (a, b) => a + Math.random() * (b - a);
function median(a){ const b = a.filter(x => x != null && !isNaN(x)).sort((x, y) => x - y); if(!b.length) return null; const m = b.length >> 1; return b.length % 2 ? b[m] : Math.round((b[m-1] + b[m]) / 2); }
function mean(a){ const b = a.filter(x => x != null && !isNaN(x)); return b.length ? b.reduce((s, x) => s + x, 0) / b.length : null; }
function sd(a){ const b = a.filter(x => x != null && !isNaN(x)); if(b.length < 2) return null; const m = mean(b); return Math.sqrt(b.reduce((s, x) => s + (x - m) ** 2, 0) / (b.length - 1)); }
function mode(a){ const c = {}; a.forEach(x => c[x] = (c[x] || 0) + 1); let best = null, n = 0; for(const k in c) if(c[k] > n){ best = k; n = c[k]; } return best; }
let _uid = 0; const uniq = () => ++_uid;

/* ---------- 소리 (mp3가 있으면 mp3, 없으면 브라우저 내장 음성) ---------- */
const mp3State = {};
function ttsSpeak(text, rate){
  return new Promise(res => {
    if(AUTO || !('speechSynthesis' in window)){ res(); return; }
    try{
      const u = new SpeechSynthesisUtterance(text); u.lang = 'ko-KR'; u.rate = rate || 0.85;
      let done = false; const fin = () => { if(!done){ done = true; res(); } };
      u.onend = fin; u.onerror = fin; setTimeout(fin, 1200 + text.length * 600);
      speechSynthesis.cancel(); speechSynthesis.speak(u);
    }catch(e){ res(); }
  });
}
function mp3Play(key, rate){
  return new Promise((res, rej) => {
    const a = new Audio('../common/audio/' + key + '.mp3'); a.playbackRate = rate || 1;
    a.onended = () => res(); a.onerror = () => rej(new Error('nomp3'));
    const p = a.play(); if(p && p.catch) p.catch(rej);
  });
}
async function playKey(key, text, rate){
  if(AUTO){ await sleep(40); return 'auto'; }
  if(mp3State[key] !== false){
    try{ await mp3Play(key, rate); mp3State[key] = true; return 'mp3'; }catch(e){ mp3State[key] = false; }
  }
  await ttsSpeak(text, rate ? 0.85 * rate : 0.85);
  return 'tts';
}

/* ---------- 상태 ---------- */
const LEVELS = 10;          // 난이도 단계 수
const PASS_ACC = 0.8;       // 클리어 기준: 힌트 0회 + 첫 시도 정답률 이 값 이상 (임시값)
let CTX = null;      // 지금 진행 중인 게임
window.__CUR = null; // 자동 테스트가 읽는 현재 문항 정보

/* ---------- SVG 도우미 ---------- */
const CMAP = {red:'#E4572E', blue:'#2E86AB', yellow:'#F2B705'};
function shapeSvg(shape, color, cx, cy, r){
  const c = CMAP[color] || color;
  if(shape === 'circle') return `<circle cx="${cx}" cy="${cy}" r="${r}" fill="${c}"/>`;
  if(shape === 'square') return `<rect x="${cx-r}" y="${cy-r}" width="${2*r}" height="${2*r}" fill="${c}"/>`;
  const p = [[cx, cy-r*1.1],[cx-r*1.1, cy+r*0.9],[cx+r*1.1, cy+r*0.9]].map(a => a.join(',')).join(' ');
  return `<polygon points="${p}" fill="${c}"/>`;
}
function cardSvg(card, size){
  size = size || 76;
  const n = card.count, pos = {1:[[.5,.5]],2:[[.5,.3],[.5,.7]],3:[[.5,.25],[.3,.7],[.7,.7]]}[n], r = {1:.24,2:.16,3:.13}[n];
  const inner = pos.map(p => shapeSvg(card.shape, card.color, p[0]*size, p[1]*size, r*size)).join('');
  return `<svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}"><rect x="1" y="1" width="${size-2}" height="${size-2}" rx="9" fill="#fff" stroke="#c9cfe0" stroke-width="2"/>${inner}</svg>`;
}
function gridSvg(cells, color, size, g){
  g = g || 4; const u = size / g;
  let s = `<svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}"><rect width="${size}" height="${size}" fill="#fcfcff" stroke="#d5d9e8"/>`;
  for(let i = 1; i < g; i++) s += `<line x1="${i*u}" y1="0" x2="${i*u}" y2="${size}" stroke="#eceef7"/><line x1="0" y1="${i*u}" x2="${size}" y2="${i*u}" stroke="#eceef7"/>`;
  cells.forEach(([x, y]) => { s += `<rect x="${x*u+1}" y="${y*u+1}" width="${u-2}" height="${u-2}" rx="3" fill="${color}"/>`; });
  return s + '</svg>';
}

/* ---------- 로그 도우미 ---------- */
function newLog(ctx, item, extra){
  const log = {
    trial_no: ++ctx.trialNo, item_id: item.item_id, is_practice: !!item.is_practice, level: ctx.level,
    load: item.load, load_unit: item.load_unit,
    presented_at_ms: null, input_enabled_at_ms: null, rt_ms: null,
    is_correct_first: false, result: null,
    wrong_count: 0, hint_count: 0, hint_level_max: 0, retry_count: 0,
    rt_after_help_ms: null, error_type: [], extra: Object.assign({}, extra || {})
  };
  EduAdapters.publish('trial_start', {game_id: ctx.gid, session_id: ctx.sess.session_id, trial_no: log.trial_no, item_id: log.item_id, is_practice: log.is_practice, level: ctx.level, load: log.load, load_unit: log.load_unit});
  return log;
}
function setResult(log, correct){
  if(!correct){ log.result = 'failed'; return; }
  if(log.wrong_count > 0) log.result = 'correct_after_retry';
  else if(log.hint_count > 0) log.result = 'correct_after_hint';
  else log.result = 'correct_first';
}
function bindHint(ctx, log, handlers, help){
  const b = $('#hintBtn'); b.style.visibility = 'visible'; b.disabled = false;
  b.onclick = async () => {
    if(ctx.busy || ctx.dead) return;
    log.hint_count++;
    const level = Math.min(log.hint_count, handlers.length);
    log.hint_level_max = Math.max(log.hint_level_max, level);
    EduAdapters.publish('hint', {game_id: ctx.gid, session_id: ctx.sess.session_id, trial_no: log.trial_no, item_id: log.item_id, hint_level: level, hint_count: log.hint_count});
    ctx.busy = true;
    try{ await handlers[level - 1](level); } finally { ctx.busy = false; help.at = ctx.t(); }
    if(level >= handlers.length) b.disabled = true;
  };
}
function unbindHint(){ const b = $('#hintBtn'); b.onclick = null; b.disabled = true; b.style.visibility = 'hidden'; }
function seqError(target, input){
  if(input.length !== target.length) return 'omit';
  const dup = new Set(input).size < input.length;
  if(dup) return 'repeat';
  if([...input].sort().join() === [...target].sort().join()) return 'swap';
  if(input.some(x => !target.includes(x))) return 'intrude';
  return 'omit';
}

/* ---------- 선택형 문제 공통 엔진 (⑤ ⑦ ⑧ ⑨ ⑩) ----------
   문제 제시 → 응답 → 힌트(최대 3단계) → 재시도(최대 maxRetry) → 로그 */
async function choiceTrial(ctx, item, cfg){
  const log = newLog(ctx, item, cfg.extra);
  const st = ctx.stage;
  st.innerHTML = `<div class="prompt" id="prompt">${cfg.prompt || ''}</div><div id="body" style="width:100%;display:flex;flex-direction:column;align-items:center"></div><div class="msg" id="fmsg"></div>`;
  const body = $('#body');
  const r = cfg.render(body, log, ctx);
  const opts = r.opts, correct = r.correct;
  opts.forEach(o => o.classList.add('opt'));
  const removed = new Set();
  log.presented_at_ms = ctx.t();
  ctx.busy = true;
  if(cfg.before) await cfg.before(body, log, ctx);
  ctx.busy = false;
  if(ctx.dead) return new Promise(() => {});
  log.input_enabled_at_ms = ctx.t();
  const help = {at: null};
  const maxRetry = cfg.maxRetry == null ? 2 : cfg.maxRetry;
  let first = true, locked = false;
  const removeWrong = n => {
    const cand = opts.map((_, i) => i).filter(i => i !== correct && !removed.has(i) && !opts[i].classList.contains('wrong'));
    cand.sort(() => Math.random() - .5).slice(0, n).forEach(i => { removed.add(i); opts[i].classList.add('removed'); });
  };
  const handlers = [
    async () => { await cfg.hint1(body, log, ctx); },
    async () => { if(cfg.hint2) await cfg.hint2(body, log, ctx); else removeWrong(2); },
    async () => { log.extra.answer_revealed = true; log.extra.excluded_from_accuracy = true; opts[correct].classList.add('reveal'); }
  ];
  bindHint(ctx, log, handlers, help);
  window.__CUR = {id: uniq(), kind: 'choice', game: ctx.gid, opts, correct, ctx};
  return new Promise(resolve => {
    const done = async (ok) => {
      locked = true; unbindHint();
      setResult(log, ok);
      if(!ok){ opts[correct].classList.add('reveal'); $('#fmsg').textContent = '괜찮아요! 정답은 이거예요 🙂'; await sleep(1500); }
      else { await sleep(650); }
      if(ctx.dead) return;
      ctx.push(log); resolve(log);
    };
    opts.forEach((o, i) => o.onclick = async () => {
      if(locked || ctx.busy || ctx.dead || removed.has(i)) return;
      const t = ctx.t();
      if(first){
        log.rt_ms = t - log.input_enabled_at_ms;
        log.is_correct_first = (i === correct && log.hint_count === 0);
        log.extra.first_choice_idx = i;
        first = false;
      } else {
        log.rt_after_help_ms = t - (help.at != null ? help.at : log.input_enabled_at_ms);
      }
      emitAnswer(ctx, log, i === correct, {choice: i});
      if(i === correct){
        o.classList.add('right'); $('#fmsg').textContent = '맞았어요! ⭐';
        await done(true);
      } else {
        log.wrong_count++;
        if(cfg.errTag) { const e = cfg.errTag(i, log); if(e) log.error_type.push(e); }
        if(cfg.onWrong) cfg.onWrong(i, log);
        o.classList.add('wrong');
        if(log.retry_count < maxRetry){
          log.retry_count++; help.at = ctx.t();
          $('#fmsg').textContent = '아쉬워요, 다시 골라 볼까요?';
        } else { await done(false); }
      }
    });
  });
}

/* ======================================================================
   게임 정의
   ====================================================================== */
const GAMEDEFS = {};
const DIGIT_TEXT = {1:'일',2:'이',3:'삼',4:'사',5:'오',6:'육',7:'칠',8:'팔',9:'구'};

/* ======================================================================
   게임 한 판의 흐름: (처음이면 몸풀기) → 안내 → (연습) → 본 문항(한 단계) → 결과
   - 저장·전송은 하지 않는다. 이벤트만 EduAdapters.publish 로 내보낸다.
   - 로그인·시작 화면·보호자 화면은 이 파일에 없다 (다른 담당).
   ====================================================================== */
const GAMES = EDU_GAMES;
const GBY = Object.fromEntries(GAMES.map(g => [g.id, g]));
const stage = () => $('#stage');
const prog = (ctx, txt) => { $('#prog').textContent = `레벨 ${ctx.level} · ${txt}`; };
function consecFails(ctx){
  const m = ctx.sess.trials.filter(t => !t.is_practice);
  let n = 0; for(let i = m.length - 1; i >= 0 && !m[i].is_correct_first; i--) n++;
  return n;
}
function waitButton(id){ return new Promise(res => { const b = $(id || '#go'); b.onclick = () => res(); }); }
async function screen(html){ stage().innerHTML = html; }
const DEV = PARAMS.get('dev') !== null;
const HUB_URL = '../../';                  // child/index.html (게임 목록)
// 통합 화면(child/play)의 iframe 안에서 열렸는지. 그렇다면 목록으로 가지 않고 바깥 화면에 "다음 놀이"를 부탁한다.
const IN_PLAY = (() => { try{ return window.parent && window.parent !== window; }catch(e){ return false; } })();
function leaveGame(){
  if(IN_PLAY){ try{ window.parent.postMessage({source: 'edu-game', type: 'next'}, '*'); return; }catch(e){} }
  location.href = HUB_URL;
}
const emit = (type, payload) => EduAdapters.publish(type, payload);
function emitAnswer(ctx, log, correct, extra){
  emit('answer', Object.assign({game_id: ctx.gid, session_id: ctx.sess.session_id, trial_no: log.trial_no, item_id: log.item_id,
    is_practice: log.is_practice, correct: !!correct, hint_count: log.hint_count, wrong_count: log.wrong_count}, extra || {}));
}

let ME = null;                  // 이 아이의 진행 상태 (EduAdapters.loadProgress)
let BANK = {};                  // 이 게임 폴더의 items.json
const SESSIONS = [];            // 이번 화면에서 끝낸 판들 (개발·자동 테스트 확인용, 저장하지 않음)
const saveProgress = () => EduAdapters.saveProgress(ME);

function pickForm(gid){
  const forms = Object.keys(BANK[gid].forms), last = ME.last_form[gid];
  const c = forms.filter(f => f !== last);
  return (c.length ? c : forms)[Math.floor(Math.random() * (c.length || forms.length))];
}
const expectedTrials = it => it.trials ? it.trials.length : it.cards ? it.cards.length : 1;

/* ---------- 게임 한 판 (= 한 단계) ---------- */
async function runGame(gid, forceLevel){
  const bank = BANK[gid], G = GAMEDEFS[gid], meta = GBY[gid];
  const level = Math.min(LEVELS, Math.max(1, forceLevel || ME.levels[gid] || 1));
  const form = pickForm(gid);
  ME.runs_total++; ME.runs_game[gid] = (ME.runs_game[gid] || 0) + 1; ME.last_form[gid] = form; saveProgress();
  const first = ME.runs_game[gid] === 1;
  const fd = bank.forms[form];
  const levelItems = fd.items.filter(i => i.level === level);
  const t0 = performance.now();
  const sess = {
    schema_version: bank.schema_version, session_id: uuid(), child_id: ME.child_id, grade: ME.grade,
    game_id: gid, domain: bank.domain, level, form_id: form,
    session_no_overall: ME.runs_total, session_no_game: ME.runs_game[gid],
    started_at: new Date().toISOString(), duration_ms: 0, status: 'completed',
    device: {os: (navigator.userAgentData && navigator.userAgentData.platform) || navigator.platform || 'unknown', screen_w_px: screen.width, screen_h_px: screen.height},
    app_version: APP_VERSION, motor_baseline_ms: ME.baseline_ms, level_result: null, summary: null, trials: []
  };
  const ctx = {gid, sess, level, t0, dead: false, busy: false, trialNo: 0, cleanups: [], stage: stage(),
    expected: levelItems.reduce((n, it) => n + expectedTrials(it), 0),
    t: () => Math.round(performance.now() - t0),
    push(l){ sess.trials.push(l); emit('trial_end', {game_id: gid, session_id: sess.session_id, trial: l}); }};
  CTX = ctx;
  emit('game_start', {game_id: gid, session_id: sess.session_id, child_id: ME.child_id, grade: ME.grade, level, form_id: form,
    session_no_overall: sess.session_no_overall, session_no_game: sess.session_no_game, started_at: sess.started_at,
    expected_trials: ctx.expected, motor_baseline_ms: ME.baseline_ms});
  $('#top').style.display = ''; $('#top').style.visibility = 'visible'; $('#prog').textContent = `레벨 ${level}`; unbindHint();
  $('#quitBtn').onclick = () => { if(ctx.dead) return; sess.status = 'abandoned'; finish(ctx); };
  if($('#homeBtn')) $('#homeBtn').onclick = () => { if(ctx.dead) return; sess.status = 'abandoned'; finish(ctx, true); };   // 집 버튼은 화면에서 뺐다 (없어도 오류 나지 않게)
  try{
    // 안내 (처음 하는 게임이면 연습부터, 아니면 바로 시작 / 원하면 연습)
    await screen(`<h1>${meta.no} ${meta.name}</h1><div class="card"><div class="lvchip">레벨 ${level} / ${LEVELS}</div><ol class="steps">${G.intro.map(s => `<li>${s}</li>`).join('')}</ol><div class="row"><button class="btn" id="go">${first ? '연습 시작!' : '시작!'}</button>${first ? '' : '<button class="btn sub" id="prac">연습 먼저 해볼래요</button>'}${G.speak ? '<button class="btn sub" id="say">🔊 설명 듣기</button>' : ''}</div></div>`);
    if(G.speak){ $('#say').onclick = () => playKey('instr_' + gid, G.speak); }
    window.__CUR = {id: uniq(), kind: 'intro'};
    const choice = await new Promise(res => { $('#go').onclick = () => res('go'); if($('#prac')) $('#prac').onclick = () => res('prac'); });
    if(ctx.dead) return;
    if(first || choice === 'prac' || AUTO){
      let k = 0;
      for(const it of fd.practice){ prog(ctx, `연습 ${++k}/${fd.practice.length}`); await G.run(it, ctx); if(ctx.dead) return; }
      if(fd.practice.length){
        await screen(`<h1>연습 끝! 👏</h1><div class="card" style="text-align:center"><p class="msg">이제 진짜 시작해요! (레벨 ${level})</p><button class="btn" id="go">시작!</button></div>`);
        unbindHint(); window.__CUR = {id: uniq(), kind: 'intro'}; await waitButton(); if(ctx.dead) return;
      }
    }
    let n = 0;
    for(const it of levelItems){
      if(G.stop && G.stop(ctx)){ sess.stopped_early = true; break; }
      n++; if(gid !== 'go_nogo' && gid !== 'rule_shift') prog(ctx, `${n}/${levelItems.length}`);
      await G.run(it, ctx); if(ctx.dead) return;
    }
  }catch(e){
    console.error(e); ctx.error = String(e && e.stack || e);
    sess.status = 'error';
  }
  finish(ctx);
}

function summarize(sess){
  const m = sess.trials.filter(t => !t.is_practice);
  const acc = m.filter(t => !t.extra.excluded_from_accuracy);
  const firstOk = m.filter(t => t.is_correct_first && typeof t.load === 'number');
  const s = {
    n_trials: m.length,
    accuracy_rate: acc.length ? +(acc.filter(t => t.is_correct_first).length / acc.length).toFixed(3) : null,
    rt_median_ms: median(m.filter(t => t.rt_ms != null && t.rt_ms >= MIN_RT).map(t => t.rt_ms)),
    hint_rate: m.length ? +(m.filter(t => t.hint_count > 0).length / m.length).toFixed(3) : null,
    max_load: firstOk.length ? Math.max(...firstOk.map(t => t.load)) : null,
    top_error_type: mode(m.flatMap(t => t.error_type))
  };
  const G = GAMEDEFS[sess.game_id];
  if(G.summaryExtra) Object.assign(s, G.summaryExtra(sess));
  return s;
}

/* 클리어 판정: 끝까지 했고, 힌트를 한 번도 안 썼고, 첫 시도 정답률이 PASS_ACC 이상이면 다음 단계 */
function evaluate(ctx){
  const sess = ctx.sess, m = sess.trials.filter(t => !t.is_practice);
  const hintUsed = m.some(t => t.hint_count > 0);
  const firstOk = m.filter(t => t.is_correct_first).length;
  const accAll = ctx.expected ? +(firstOk / ctx.expected).toFixed(3) : 0;
  const finished = sess.status === 'completed' && m.length >= ctx.expected;
  const passed = finished && !hintUsed && accAll >= PASS_ACC;
  const next = passed ? Math.min(LEVELS, ctx.level + 1) : ctx.level;
  return {passed, finished, hint_used: hintUsed, first_try_acc: accAll, expected_trials: ctx.expected, played_trials: m.length,
    pass_rule: `끝까지 + 힌트 0회 + 첫 시도 정답률 ≥ ${PASS_ACC}`, level: ctx.level, next_level: next, max_level_cleared: passed && ctx.level === LEVELS};
}

/* ---------- 보상 (별·스티커): 아이가 다시 하고 싶어지게 하는 장치. 분석 데이터에는 넣지 않는다 ---------- */
let REWARD = {stars: 0, sticker: false};
const todayStr = () => { const d = new Date(); return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0'); };
function giveReward(ctx, sess){
  const lr = sess.level_result, r = {stars: 0, sticker: false};
  if(sess.status !== 'completed') return r;                  // 중간에 나가면 보상 없음(벌도 없음)
  r.stars = lr.finished ? 1 : 0;                             // 끝까지 하면 별 1개
  if(lr.passed){ r.stars += 2; r.sticker = true; }          // 클리어하면 별 2개 + 스티커
  ME.stars = (ME.stars || 0) + r.stars;
  if(lr.passed) ME.cleared[ctx.gid] = Math.max(ME.cleared[ctx.gid] || 0, ctx.level);
  ME.played_day[ctx.gid] = todayStr(); ME.last_game = ctx.gid;
  r.total = ME.stars;
  return r;
}
function confetti(){
  if(AUTO) return;
  const box = document.createElement('div'); box.className = 'confetti'; box.setAttribute('aria-hidden', 'true');
  const em = ['🎉', '⭐', '✨', '🎈', '🌟'];
  for(let i = 0; i < 26; i++){
    const e = document.createElement('i'); e.textContent = em[i % em.length];
    e.style.left = (Math.random() * 100) + '%'; e.style.animationDelay = (Math.random() * 0.9) + 's'; e.style.animationDuration = (2 + Math.random() * 1.5) + 's';
    e.style.fontSize = (18 + Math.random() * 18) + 'px'; box.appendChild(e);
  }
  document.body.appendChild(box); setTimeout(() => box.remove(), 4200);
}

function finish(ctx, goHub){
  if(ctx.dead) return;
  ctx.dead = true; ctx.cleanups.forEach(f => { try{ f(); }catch(e){} });
  const sess = ctx.sess;
  sess.duration_ms = ctx.t();
  try{ sess.summary = summarize(sess); }catch(e){ sess.summary = {error: String(e)}; }
  sess.level_result = evaluate(ctx);
  if(sess.level_result.passed){ ME.levels[ctx.gid] = sess.level_result.next_level; }
  else if(!ME.levels[ctx.gid]) ME.levels[ctx.gid] = ctx.level;
  REWARD = giveReward(ctx, sess);
  saveProgress();
  SESSIONS.push(sess);
  emit('game_end', {game_id: ctx.gid, session_id: sess.session_id, status: sess.status, session: sess});   // 저장·전송은 이벤트를 받는 쪽이 한다
  unbindHint(); window.__LAST = sess;
  if(goHub) leaveGame(); else showResult(sess);
}

function download(name, obj){
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([JSON.stringify(obj, null, 2)], {type: 'application/json'}));
  a.download = name; document.body.appendChild(a); a.click(); a.remove();
}
const ctxErr = () => CTX && CTX.error;

/* ---------- 결과 (아이에게는 격려만 보여 준다) ---------- */
function showResult(sess){
  $('#top').style.visibility = 'hidden'; $('#top').style.display = 'none'; $('#prog').textContent = '';   // 결과 화면은 윗줄 자리까지 접어서 스크롤을 줄인다
  const lr = sess.level_result, meta = GBY[sess.game_id], s = sess.summary || {};
  let head, sub;
  if(sess.status === 'abandoned'){ head = '여기까지 했어요 👍'; sub = '다음에 또 해봐요!'; }
  else if(lr.passed && lr.max_level_cleared){ head = '🏆 마지막 레벨까지 클리어!'; sub = '정말 대단해요!'; }
  else if(lr.passed){ head = '🎉 레벨이 올랐어요!'; sub = `다음에는 레벨 ${lr.next_level}에 도전해요`; }
  else if(lr.finished){ head = '끝까지 해냈어요! 🌟'; sub = lr.hint_used ? '다음에 또 해봐요. 스스로 풀면 레벨이 올라가요!' : '다음에 또 해봐요. 점점 더 잘하게 될 거예요!'; }
  else { head = '잘했어요! 🌟'; sub = '다음에 또 해봐요!'; }
  const stars = '⭐'.repeat(REWARD.stars);
  const reward = (REWARD.stars || REWARD.sticker) ? `<div class="reward">
      ${lr.passed && !lr.max_level_cleared ? `<div class="lvup"><span>레벨 ${lr.level}</span><b>➜</b><span class="new">레벨 ${lr.next_level}</span></div>` : ''}
      ${stars ? `<div class="stars">${[...stars].map((c, i) => `<span style="animation-delay:${0.15 * i}s">${c}</span>`).join('')}</div><p class="note">별 ${REWARD.stars}개를 모았어요 · 모두 ${REWARD.total}개</p>` : ''}
      ${REWARD.sticker ? `<div class="newsticker"><span>${meta.sticker}</span><p class="note">새 스티커를 받았어요!</p></div>` : ''}
    </div>` : '';
  let dev = '';
  if(DEV){
    const rows = Object.entries(s).filter(([k, v]) => typeof v !== 'object').map(([k, v]) => `<tr><td>${k}</td><td>${v == null ? '-' : esc(v)}</td></tr>`).join('');
    const nested = Object.entries(s).filter(([k, v]) => v && typeof v === 'object').map(([k, v]) => `<tr><td>${k}</td><td>${esc(JSON.stringify(v))}</td></tr>`).join('');
    dev = `<details open><summary class="note">개발자용 (?dev=1)</summary><table class="sm"><tr><td>level_result</td><td>${esc(JSON.stringify(lr))}</td></tr><tr><td>form / 실행번호</td><td>${sess.form_id} / 전체 ${sess.session_no_overall}번째, 이 게임 ${sess.session_no_game}번째</td></tr>${rows}${nested}</table><div class="row" style="margin-top:8px"><button class="btn sub small" id="dl">로그 내려받기(JSON)</button></div><pre>${esc(JSON.stringify(Object.assign({}, sess, {trials: sess.trials.slice(0, 3)}), null, 1))}</pre></details>`;
  }
  // 레벨 길: n단계까지 깼으면 ⭐ n개만 보여 준다 (못 깬 단계 숫자는 표시하지 않음)
  const cleared = Math.min(ME.cleared[sess.game_id] || 0, LEVELS);
  const track = cleared > 0 ? `<div class="lvtrack" aria-label="레벨 ${cleared} / ${LEVELS} 클리어">${Array.from({length: cleared}, () => '<span class="done">⭐</span>').join('')}</div>` : '';
  // 레벨을 못 올렸을 때: 어떻게 하면 올라가는지 알려 준다 (점수·정답률은 보여 주지 않는다)
  const tip = (sess.status !== 'abandoned' && !lr.passed) ? `<p class="lvtip">💡 힌트 없이, 처음에 바로 맞히면 ${lr.level >= LEVELS ? '<b>마지막 레벨</b>을 클리어해요!' : `<b>레벨 ${lr.level + 1}</b>로 올라가요!`}</p>` : '';
  const goNext = lr.passed && !lr.max_level_cleared;
  const againLabel = goNext ? `레벨 ${lr.next_level} 도전 ➜` : (sess.status === 'abandoned' ? '다시 하기' : `레벨 ${lr.level} 다시 도전`);
  stage().innerHTML = `<h1 class="res-h">${head}</h1><div class="card res" style="text-align:center"><p class="msg" style="margin-top:0">${meta.no} ${meta.name}</p>${track}<p>${sub}</p>${reward}${tip}
    ${ctxErr() ? `<p class="note" style="color:#c00">오류가 있었어요: ${esc(ctxErr())}</p>` : ''}
    <div class="row" style="margin-top:14px"><button class="btn${goNext ? ' btn-next' : ''}" id="again">${againLabel}</button><button class="btn sub" id="home">${IN_PLAY ? '다음 놀이' : '다른 게임'}</button></div>${dev}</div>`;
  $('#again').onclick = () => runGame(sess.game_id);
  $('#home').onclick = leaveGame;
  if($('#dl')) $('#dl').onclick = () => download(`session_${sess.game_id}_${sess.session_id.slice(0, 8)}.json`, sess);
  window.__CUR = {id: uniq(), kind: 'result'};
  if(lr.passed) confetti();
}

/* ---------- 몸풀기: 터치 기준 반응시간 (이 아이가 처음 게임할 때 한 번) ---------- */
async function runBaseline(){
  if(AUTO){ ME.baseline_ms = 520; saveProgress(); return; }
  $('#top').style.visibility = 'hidden';
  stage().innerHTML = `<h1>몸풀기 🖐️</h1><div class="card" style="text-align:center"><p class="msg">초록 동그라미가 나타나면 얼른 눌러요!</p><button class="btn" id="go">시작</button></div>`;
  await waitButton();
  const rts = [];
  stage().innerHTML = `<div class="resp" id="resp" style="margin-top:30px"><div class="sig" id="sig"></div></div><p class="msg" id="bm">준비...</p>`;
  const resp = $('#resp'), sig = $('#sig');
  for(let i = 0; i < 8; i++){
    sig.className = 'sig'; await new Promise(r => setTimeout(r, rand(700, 1500)));
    sig.className = 'sig green'; const t = performance.now();
    await new Promise(r => { resp.onpointerdown = ev => { rts.push(ev.timeStamp - t); r(); }; });
    $('#bm').textContent = `${i + 1}/8`;
  }
  ME.baseline_ms = median(rts.filter(x => x >= 150).map(Math.round)); saveProgress();
  emit('baseline', {child_id: ME.child_id, motor_baseline_ms: ME.baseline_ms});
}

/* ---------- 게임 페이지 시작 ---------- */
const EduEngine = {
  async boot(gid){
    ME = EduAdapters.loadProgress();
    try{
      const r = await fetch('./items.json');
      if(!r.ok) throw new Error('items.json ' + r.status);
      BANK[gid] = await r.json();
    }catch(e){
      stage().innerHTML = `<h1>문항을 불러오지 못했어요</h1><div class="card"><p>이 페이지는 파일을 더블클릭(file://)하면 열리지 않아요. 터미널에서 <code>cd edu-bridge-web</code> 후 <code>python -m http.server 5500 --bind 127.0.0.1</code> 을 실행하고 <code>http://127.0.0.1:5500/child/</code> 로 들어가 주세요.</p><p class="note">${esc(e.message)}</p></div>`;
      return;
    }
    if(AUTO){ ME.levels = {}; ME.runs_total = 0; ME.runs_game = {}; ME.last_form = {}; ME.baseline_ms = 520; window.__CUR = {id: uniq(), kind: 'home'}; return; }
    if(ME.baseline_ms == null) await runBaseline();
    runGame(gid);
  }
};
