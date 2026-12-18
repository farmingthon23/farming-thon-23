'use strict';
/* dev-robot.js - 개발용 자동 테스트. 주소 끝에 ?auto=1 을 붙였을 때만 동작한다 (사람이 할 때는 아무 일도 하지 않음) */
/* ======================================================================
   자동 테스트 (?auto=1[&game=...][&lv=1|all|N]) : 로봇이 게임을 끝까지 하고, 로그 검증 결과를 화면에 쓴다
   ====================================================================== */
if(AUTO){
  const lvp = PARAMS.get('lv') || '1';
  const levels = lvp === 'all' ? [1,2,3,4,5,6,7,8,9,10] : lvp.split(',').map(Number);
  const tasks = {get length(){ return levels.length; }}; levels.forEach((l, i) => Object.defineProperty(tasks, i, {get(){ return [window.__GID, l]; }}));   // 게임 아이디는 페이지가 나중에 정한다
  let gi = -1, lastId = -1, acts = 0, started = false, acted = 0, frozen = false;
  const FREEZE = PARAMS.get('freeze') != null ? +PARAMS.get('freeze') : null;   // 화면 확인용: 이 개수의 문항을 본 뒤 멈춘다
  const click = el => el && el.dispatchEvent(new MouseEvent('click', {bubbles: true, clientX: 50, clientY: 50}));
  const skill = PARAMS.get('skill') ? +PARAMS.get('skill') : 0.75;
  const HINTP = PARAMS.get('hint') != null ? +PARAMS.get('hint') : 0.1;   // 로봇이 맞힐 확률 (낮추면 실패 경로도 시험)
  async function tick(){
    const c = window.__CUR; if(!c) return;
    if(c.kind === 'home' || c.kind === 'result'){
      if(c.kind === 'result' || !started){
        started = true; gi++;
        if(gi >= tasks.length){ report(); return; }
        window.__CUR = {id: uniq(), kind: 'wait'}; runGame(tasks[gi][0], tasks[gi][1]); return;
      }
      return;
    }
    if(c.kind === 'intro'){ if($('#go') && c.id !== lastId){ lastId = c.id; setTimeout(() => click($('#go')), 20); } return; }
    if(c.id !== lastId){ lastId = c.id; acts = 0; if(FREEZE != null){ if(acted >= FREEZE) frozen = true; acted++; } }
    if(frozen) return;
    if(c.ctx && (c.ctx.busy || c.ctx.dead)) return;
    acts++;
    if(c.kind === 'choice'){
      if(acts === 1 && Math.random() < HINTP * 2){ click($('#hintBtn')); return; }
      const wrongs = c.opts.map((_, i) => i).filter(i => i !== c.correct && !c.opts[i].classList.contains('wrong') && !c.opts[i].classList.contains('removed'));
      if(acts <= 2 && Math.random() > skill && wrongs.length) click(c.opts[wrongs[0]]); else click(c.opts[c.correct]);
    }else if(c.kind === 'seq'){
      if(c.sentAt != null && acts - c.sentAt < 15) return;
      const seq = c.seq.slice();
      if(acts === 1 && Math.random() > skill){ const t = seq[0]; seq[0] = seq[1]; seq[1] = t; }
      if(acts === 1 && Math.random() < HINTP && !$('#hintBtn').disabled){ click($('#hintBtn')); return; }
      c.sentAt = acts;
      seq.forEach((cell, i) => setTimeout(() => click(c.cells[cell]), i * 10));
    }else if(c.kind === 'digit'){
      if(c.sentAt != null && acts - c.sentAt < 15) return;
      const ans = c.answer.slice();
      if(acts === 1 && Math.random() > skill){ ans.reverse(); }
      c.sentAt = acts;
      ans.forEach((d, i) => setTimeout(() => click($$('#pad button')[d - 1]), i * 10));
    }else if(c.kind === 'sign'){
      if(c.idle) return;
      if(acts === 1 && Math.random() < HINTP){ c.idle = true; return; }   // 일부러 가만히 있어 시간 초과를 만든다
      if(c.sentAt != null && acts - c.sentAt < 15) return;
      c.sentAt = acts;
      const els = c.els; let k = 0;
      if(Math.random() > skill){ const bad = els.findIndex(e => e.dataset.t === '0'); if(bad >= 0) click(els[bad]); }
      els.forEach(e => { if(e.dataset.t === '1' && !e.classList.contains('found')){ setTimeout(() => click(e), 15 * ++k); } });
    }else if(c.kind === 'gonogo'){
      if(acts !== 1) return;
      const will = c.signal === 'go' ? Math.random() < Math.min(.98, skill + .15) : Math.random() < Math.max(0, 1 - skill - .05);
      if(will) setTimeout(() => c.resp.dispatchEvent(new Event('pointerdown', {bubbles: true})), 400 * TS);
    }else if(c.kind === 'rule'){
      if(c.clicked) return;
      if(acts === 1 && Math.random() < HINTP && !$('#hintBtn').disabled){ click($('#hintBtn')); return; }
      c.clicked = true;
      const right = c.card.slot_by_rule[c.rule];
      const slot = Math.random() < skill ? right : (right + 1 + Math.floor(Math.random() * 2)) % 3;
      setTimeout(() => click(c.keys[slot]), 15);
    }
  }
  setInterval(tick, 20);
  function validateLogs(){
    const issues = [], stat = {};
    const RES = ['correct_first','correct_after_hint','correct_after_retry','failed','skipped','timeout'];
    const need = ['trial_no','item_id','is_practice','level','load','load_unit','presented_at_ms','input_enabled_at_ms','rt_ms','is_correct_first','result','wrong_count','hint_count','hint_level_max','retry_count','rt_after_help_ms','error_type','extra'];
    const EV = window.__EDU_EVENTS || [];
    SESSIONS.forEach(s => {
      const ev = EV.filter(e => e.payload && e.payload.session_id === s.session_id);
      const cnt = t => ev.filter(e => e.type === t).length;
      if(cnt('game_start') !== 1 || cnt('game_end') !== 1) issues.push(`${s.game_id}@L${s.level}: game_start/game_end 이벤트 수 이상`);
      if(cnt('trial_end') !== s.trials.length) issues.push(`${s.game_id}@L${s.level}: trial_end 이벤트 ${cnt('trial_end')} != 문항 로그 ${s.trials.length}`);
      if(cnt('trial_start') !== s.trials.length) issues.push(`${s.game_id}@L${s.level}: trial_start 이벤트 수 이상`);
      if(cnt('answer') < s.trials.filter(t => !t.is_practice).length) issues.push(`${s.game_id}@L${s.level}: answer 이벤트가 문항 수보다 적음`);
      const g = s.game_id, key = `${g}@L${s.level}`; const m = s.trials.filter(t => !t.is_practice);
      stat[key] = {status: s.status, form: s.form_id, no: [s.session_no_overall, s.session_no_game], main: m.length, expected: s.level_result && s.level_result.expected_trials, passed: s.level_result && s.level_result.passed, acc: s.level_result && s.level_result.first_try_acc, hint: s.level_result && s.level_result.hint_used};
      ['session_id','child_id','grade','game_id','domain','level','form_id','session_no_overall','session_no_game','started_at','duration_ms','status','device','app_version','motor_baseline_ms','level_result','summary','trials'].forEach(k => { if(!(k in s)) issues.push(`${key}: 세션 필드 누락 ${k}`); });
      if('day_index' in s) issues.push(`${key}: day_index 가 남아 있음`);
      if(s.status !== 'completed') issues.push(`${key}: status=${s.status}`);
      if(!s.stopped_early && m.length !== (s.level_result && s.level_result.expected_trials)) issues.push(`${key}: 본 문항 수 ${m.length} != ${s.level_result && s.level_result.expected_trials}`);
      s.trials.forEach(t => {
        need.forEach(k => { if(!(k in t)) issues.push(`${key}#${t.trial_no}: 필드 누락 ${k}`); });
        if(!t.is_practice && t.level !== s.level) issues.push(`${key}#${t.trial_no}: level 불일치`);
        if(!RES.includes(t.result)) issues.push(`${key}#${t.trial_no}: 이상한 result ${t.result}`);
        ['rt_ms','presented_at_ms','input_enabled_at_ms'].forEach(k => { if(t[k] != null && (typeof t[k] !== 'number' || isNaN(t[k]))) issues.push(`${key}#${t.trial_no}: ${k} 숫자 아님`); });
        if(t.rt_ms != null && t.rt_ms < 0) issues.push(`${key}#${t.trial_no}: rt 음수`);
        if(t.is_correct_first && (t.hint_count > 0 || t.wrong_count > 0)) issues.push(`${key}#${t.trial_no}: is_correct_first 모순`);
        if(t.retry_count > 2) issues.push(`${key}#${t.trial_no}: 재시도 초과`);
        if(t.hint_level_max > 3) issues.push(`${key}#${t.trial_no}: 힌트 단계 초과`);
        if(g === 'sign_search' && !t.is_practice && t.extra.time_limit_ms !== 25000) issues.push(`${key}#${t.trial_no}: 제한시간 25초 아님`);
        try{ JSON.stringify(t); }catch(e){ issues.push(`${key}#${t.trial_no}: JSON 불가`); }
      });
      if(g === 'sign_search'){ const ic = m.map(t => t.extra.target_icon); if(new Set(ic).size < 4) issues.push(`${key}: 찾을 그림이 안 바뀜 ${[...new Set(ic)]}`); }
      if(g === 'go_nogo' && m.length !== 15) issues.push(`${key}: 신호 수 ${m.length} != 15`);
      // 클리어 규칙 검산
      const lr = s.level_result, hint = m.some(t => t.hint_count > 0), acc = m.filter(t => t.is_correct_first).length / (lr.expected_trials || 1);
      const want = s.status === 'completed' && m.length >= lr.expected_trials && !hint && acc >= PASS_ACC;
      if(want !== lr.passed) issues.push(`${key}: 클리어 판정이 규칙과 다름`);
    });
    // 실행 번호: 전체 번호는 1,2,3...으로 이어지고 게임별 번호도 이어져야 한다
    const nos = SESSIONS.map(s => s.session_no_overall); nos.forEach((n, i) => { if(n !== i + 1) issues.push(`전체 실행 번호가 이어지지 않음: ${nos}`); });
    return {issues: [...new Set(issues)], stat};
  }
  function report(){
    if(window.__DONE) return; window.__DONE = true;
    const v = validateLogs();
    const forms = {}; SESSIONS.forEach(s => { (forms[s.game_id] = forms[s.game_id] || []).push(s.form_id); });
    const out = {runs: SESSIONS.length, issues: v.issues, forms_used: forms, final_levels: ME.levels, stat: v.stat};
    out.event_types = [...new Set((window.__EDU_EVENTS || []).map(e => e.type))];
    const pre = document.createElement('pre'); pre.id = 'autoout'; pre.style.maxHeight = 'none'; pre.textContent = JSON.stringify(out, null, 1);
    document.body.innerHTML = ''; document.body.appendChild(pre);
  }
}
