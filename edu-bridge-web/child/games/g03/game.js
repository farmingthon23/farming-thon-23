'use strict';
/* g03 숨은 표지판 찾기 - 이 게임의 규칙·화면. 공통 기능은 ../common/engine.js */
/* ---------- ③ 숨은 표지판 찾기 ---------- */
GAMEDEFS.sign_search = {
  intro: ['위에 나온 그림과 똑같은 그림을 모두 찾아서 눌러요 🔎', '찾을 그림은 문제마다 바뀌어요!', '다른 그림을 누르면 아니에요. 25초 안에 다 찾아 봐요 ⏱️'],
  async run(item, ctx){
    const limit = item.time_limit_ms;
    const log = newLog(ctx, item, {targets: item.n_targets, distractors: item.n_distractors, target_icon: item.target_icon, time_limit_ms: limit});
    ctx.stage.innerHTML = `<div class="row" style="margin-bottom:4px"><span class="msg" style="margin:0">찾을 그림:</span><span id="tgt" style="font-size:46px">${item.target_icon}</span><span class="msg" id="left" style="margin:0;font-size:17px;color:#7a7685"></span></div><div class="timer"><i id="tbar"></i></div><div class="field" id="field"></div>`;
    const field = $('#field');
    field.innerHTML = item.objects.map((o, i) => `<button class="o" data-i="${i}" data-t="${o.is_target ? 1 : 0}" style="left:${o.x*100}%;top:${o.y*100}%">${o.icon}</button>`).join('');
    const els = $$('#field .o');
    const hint = {at: null};
    log.presented_at_ms = ctx.t();
    let attemptNo = 0, firstMetrics = null;
    const A = {};   // 현재 시도 상태
    const resetAttempt = () => {
      A.found = new Set(); A.fa = 0; A.rep = 0; A.empty = 0; A.log = []; A.hitT = []; A.start = ctx.t(); A.end = null;
      els.forEach(e => e.classList.remove('found'));
      $$('#field .qhint').forEach(q => q.remove());
      $('#left').textContent = '';
    };
    resetAttempt();
    log.input_enabled_at_ms = A.start;
    bindHint(ctx, log, [
      async () => { const t = $('#tgt'); for(let k = 0; k < 3; k++){ t.style.transform = 'scale(1.6)'; await sleep(300); t.style.transform = ''; await sleep(200); } },
      async () => { $('#left').textContent = `남은 개수: ${item.n_targets - A.found.size}개`; await sleep(1500); },
      async () => {
        const miss = item.objects.filter((o, i) => o.is_target && !A.found.has(i));
        if(miss.length){ const q = miss[0].quadrant; const d = document.createElement('div'); d.className = 'qhint'; d.style.left = (q % 2 ? '50%' : '0'); d.style.top = (q >= 2 ? '50%' : '0'); d.style.width = '50%'; d.style.height = '50%'; field.appendChild(d); log.extra.answer_revealed = true; log.extra.excluded_from_accuracy = true; await sleep(1800); d.remove(); }
      }
    ], hint);
    const runAttempt = () => new Promise(res => {
      let fin = false;
      const finish = (all) => { if(fin) return; fin = true; clearInterval(iv); A.end = ctx.t(); field.onpointerdown = null; res(all); };
      const iv = setInterval(() => {
        const el = (ctx.t() - A.start) / (limit * TS);
        $('#tbar').style.width = Math.max(0, (1 - el) * 100) + '%';
        if(el >= 1) finish(false);
      }, 100);
      ctx.cleanups.push(() => clearInterval(iv));
      els.forEach((e, i) => e.onclick = ev => {
        ev.stopPropagation();
        if(ctx.busy || ctx.dead || fin) return;
        const r = field.getBoundingClientRect(), t = ctx.t() - A.start;
        const entry = {t_ms: t, x: +((ev.clientX - r.left) / r.width).toFixed(3), y: +((ev.clientY - r.top) / r.height).toFixed(3)};
        const o = item.objects[i];
        emitAnswer(ctx, log, o.is_target, {attempt: attemptNo + 1});
        if(o.is_target){
          if(A.found.has(i)){ A.rep++; entry.is_target = true; entry.repeat = true; A.log.push(entry); return; }
          A.found.add(i); A.hitT.push(t); e.classList.add('found'); entry.is_target = true; A.log.push(entry);
          if(A.found.size === item.n_targets) finish(true);
        } else {
          A.fa++; entry.is_target = false; A.log.push(entry); e.classList.add('bad'); setTimeout(() => e.classList.remove('bad'), 320);
        }
      });
      field.onpointerdown = ev => { if(ev.target === field && !ctx.busy && !fin){ const r = field.getBoundingClientRect(); A.empty++; A.log.push({t_ms: ctx.t() - A.start, x: +((ev.clientX - r.left) / r.width).toFixed(3), y: +((ev.clientY - r.top) / r.height).toFixed(3), is_target: null}); } };
      window.__CUR = {id: uniq(), kind: 'sign', game: ctx.gid, els, item, A, ctx};
    });
    let all = false;
    while(true){
      all = await runAttempt();
      if(ctx.dead) return;
      const metrics = () => {
        const thirds = [0, 1, 2].map(k => { const seg = A.log.filter(x => x.is_target !== null && x.t_ms >= limit * TS * k / 3 && x.t_ms < limit * TS * (k + 1) / 3 + (k === 2 ? 1e9 : 0)); return seg.length ? +(seg.filter(x => x.is_target).length / seg.length).toFixed(3) : null; });
        return {hits: A.found.size, misses: item.n_targets - A.found.size, false_alarms: A.fa, repeat_taps: A.rep,
          tap_log: A.log, miss_quadrants: item.objects.filter((o, i) => o.is_target && !A.found.has(i)).map(o => o.quadrant),
          acc_by_third: thirds, duration_ms: A.end - A.start};
      };
      if(attemptNo === 0){
        firstMetrics = metrics();
        Object.assign(log.extra, firstMetrics);
        log.rt_ms = A.hitT.length ? A.hitT[0] : null;
        log.extra.hit_times_ms = A.hitT.slice();
        log.is_correct_first = all && A.fa === 0 && log.hint_count === 0;
        log.wrong_count += A.fa;
        (A.fa ? log.error_type.push('false_alarm') : null);
      } else {
        log.wrong_count += A.fa;
        log.rt_after_help_ms = A.hitT.length ? A.hitT[0] : null;
        log.extra.retry_hits = A.found.size;
      }
      if(all){ $('#left').textContent = '다 찾았어요! ⭐'; setResult(log, true); await sleep(800); break; }
      if(attemptNo === 0){
        attemptNo++; log.retry_count++;
        $('#left').textContent = '시간이 다 됐어요! 한 번 더 찾아볼까요?'; await sleep(1300);
        resetAttempt(); hint.at = ctx.t();
      } else {
        log.result = 'timeout'; unbindHint(); $('#left').textContent = '괜찮아요! 다음에 또 해봐요'; await sleep(1000); break;
      }
    }
    unbindHint(); ctx.push(log);
  }
};
