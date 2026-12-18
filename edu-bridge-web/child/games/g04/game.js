'use strict';
/* g04 멈춤 신호 - 이 게임의 규칙·화면. 공통 기능은 ../common/engine.js */
/* ---------- ④ 멈춤 신호 ---------- */
GAMEDEFS.go_nogo = {
  intro: ['동그라미가 나타나요 🟢🔴', '초록 동그라미가 나오면 얼른 눌러요! 👆', '빨간 동그라미가 나오면 누르지 말고 참아요! ✋'],
  async run(block, ctx){
    const practice = block.is_practice;
    ctx.stage.innerHTML = `<div class="msg" id="msg">${practice ? '연습이에요!' : '준비!'}</div><div class="resp" id="resp"><div class="fix" id="fix">+</div><div class="sig" id="sig"></div></div><div class="msg" id="fb" style="margin-top:10px"></div>`;
    const resp = $('#resp'), sig = $('#sig'), fix = $('#fix');
    let resolveTap = null, itiTaps = 0;
    resp.onpointerdown = ev => { if(resolveTap){ const r = resolveTap; resolveTap = null; r(ev.timeStamp); } else itiTaps++; };
    await sleep(800);
    let prev = null, streak = 0;
    for(const tr of block.trials){
      if(ctx.dead) return;
      const log = newLog(ctx, {item_id: `${block.item_id}_t${String(tr.trial_idx).padStart(2, '0')}`, is_practice: practice, load: block.load, load_unit: block.load_unit},
        {signal: tr.signal, block_no: block.block_no, prev_signal: prev, go_prob: block.go_prob, response_window_ms: tr.response_window_ms});
      sig.className = 'sig'; fix.style.display = ''; itiTaps = 0;
      await sleep(tr.isi_ms);
      if(ctx.dead) return;
      fix.style.display = 'none'; sig.className = 'sig ' + tr.color;
      const shown = performance.now();
      log.presented_at_ms = Math.round(shown - ctx.t0); log.input_enabled_at_ms = log.presented_at_ms;
      window.__CUR = {id: uniq(), kind: 'gonogo', game: ctx.gid, signal: tr.signal, resp, ctx};
      const tapT = await Promise.race([
        new Promise(r => { resolveTap = r; }),
        sleep(tr.response_window_ms).then(() => null)
      ]);
      resolveTap = null;
      sig.className = 'sig'; fix.style.display = '';
      let correct, tapped = tapT != null, rt = tapped ? Math.round(tapT - shown) : null;
      if(tr.signal === 'go'){
        if(!tapped){ correct = false; log.error_type.push('omission'); }
        else if(rt < MIN_RT){ correct = false; log.error_type.push('anticipation'); log.rt_ms = rt; }
        else { correct = true; log.rt_ms = rt; }
      } else {
        if(tapped){ correct = false; log.error_type.push('commission'); log.rt_ms = rt; if(rt < MIN_RT) log.error_type.push('anticipation'); }
        else correct = true;
      }
      if(tr.signal === 'go' && tapped && correct) log.rt_ms = rt;
      log.is_correct_first = correct; log.wrong_count = correct ? 0 : 1;
      emitAnswer(ctx, log, correct, {signal: tr.signal});
      log.result = correct ? 'correct_first' : 'failed';
      streak = correct ? 0 : streak + 1;
      log.extra.streak_errors = streak; log.extra.iti_taps = itiTaps;
      prev = tr.signal;
      if(practice){ $('#fb').textContent = correct ? '잘했어요! ⭐' : (tr.signal === 'go' ? '초록이면 눌러요!' : '빨강이면 참아요!'); await sleep(700); $('#fb').textContent = ''; }
      ctx.push(log);
      prog(ctx, `${practice ? '연습 ' : ''}${tr.trial_idx}/${block.n_trials}`);
    }
    $('#msg').textContent = practice ? '연습 끝!' : '수고했어요!';
    await sleep(700);
  },
  summaryExtra(sess){
    const m = sess.trials.filter(t => !t.is_practice);
    const blocks = {};
    m.forEach(t => { (blocks[t.extra.block_no] = blocks[t.extra.block_no] || []).push(t); });
    const out = {block_accuracy: {}, commission_rate: null, omission_rate: null, rt_sd_ms: null};
    Object.keys(blocks).forEach(b => out.block_accuracy[b] = +(blocks[b].filter(t => t.is_correct_first).length / blocks[b].length).toFixed(3));
    const nogo = m.filter(t => t.extra.signal === 'nogo'), go = m.filter(t => t.extra.signal === 'go');
    if(nogo.length) out.commission_rate = +(nogo.filter(t => t.error_type.includes('commission')).length / nogo.length).toFixed(3);
    if(go.length) out.omission_rate = +(go.filter(t => t.error_type.includes('omission')).length / go.length).toFixed(3);
    const s = sd(go.filter(t => t.is_correct_first).map(t => t.rt_ms)); out.rt_sd_ms = s == null ? null : Math.round(s);
    return out;
  }
};
