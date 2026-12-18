'use strict';
/* g06 분류 기준 바꾸기 - 이 게임의 규칙·화면. 공통 기능은 ../common/engine.js */
/* ---------- ⑥ 분류 기준 바꾸기 ---------- */
GAMEDEFS.rule_shift = {
  intro: ['위에 카드 3장, 아래에 카드 1장이 있어요 🃏', '맨 위 글이 알려 주는 것(색깔 · 모양 · 개수)이 같은 카드를 위에서 골라요 👆', '글이 바뀌면 찾는 기준도 바뀌어요! 잘 읽어 봐요 👀'],
  async run(deck, ctx){
    const practice = deck.is_practice;
    const RN = {color: {ico: '🎨', txt: '색깔', josa: '색깔이'}, shape: {ico: '🔷', txt: '모양', josa: '모양이'}, count: {ico: '🔢', txt: '개수', josa: '개수가'}};
    const VAL = {red: '빨강', blue: '파랑', yellow: '노랑', circle: '동그라미', square: '네모', triangle: '세모'};
    ctx.stage.innerHTML = `<div class="banner" id="ban"></div><div class="keys" id="keys">${deck.key_cards.map(k => `<button data-s="${k.slot}">${cardSvg(k, 88)}</button>`).join('')}</div><div style="margin:18px 0 4px;text-align:center"><div id="cardbox" style="display:inline-block"></div><div class="note" id="vhint" style="min-height:22px;margin-top:4px"></div></div><div class="fb" id="fb"></div><div class="bar"><i id="bar"></i></div>`;
    const keys = $$('#keys button'), ban = $('#ban');
    let prevRule = null, sinceShift = 0;
    for(const card of deck.cards){
      if(ctx.dead) return;
      const rule = card.rule, isSwitch = prevRule !== null && rule !== prevRule;
      if(isSwitch) sinceShift = 0;
      const log = newLog(ctx, {item_id: `${deck.item_id}_c${String(card.trial_idx).padStart(2, '0')}`, is_practice: practice, load: deck.load, load_unit: deck.load_unit},
        {current_rule: rule, prev_rule: prevRule, is_switch: isSwitch, trials_since_shift: sinceShift, cue: 'named', card: {color: card.color, shape: card.shape, count: card.count}});
      keys.forEach(k => k.classList.remove('reveal'));
      $('#cardbox').innerHTML = cardSvg(card, 120); $('#vhint').textContent = ''; $('#fb').textContent = '';
      ban.classList.remove('pulse', 'flash');
      ban.innerHTML = `${RN[rule].ico} <b style="color:#e0702a">${RN[rule].josa}</b> 같은 카드를 골라요`;
      log.presented_at_ms = ctx.t();
      if(isSwitch){ ctx.busy = true; ban.classList.add('flash'); ban.innerHTML = `🔄 바뀌었어요! ` + ban.innerHTML; await sleep(1100); ban.classList.remove('flash'); ctx.busy = false; if(ctx.dead) return; }
      log.input_enabled_at_ms = ctx.t();
      const help = {at: null};
      bindHint(ctx, log, [
        async () => { ban.classList.add('pulse'); await sleep(1500); ban.classList.remove('pulse'); },
        async () => { const v = rule === 'count' ? `${card.count}개` : VAL[card[rule]]; $('#vhint').innerHTML = `이 카드의 ${RN[rule].txt}: <b>${v}</b>`; await sleep(300); },
        async () => { log.extra.answer_revealed = true; log.extra.excluded_from_accuracy = true; keys[card.slot_by_rule[rule]].classList.add('reveal'); await sleep(300); }
      ], help);
      window.__CUR = {id: uniq(), kind: 'rule', game: ctx.gid, card, rule, keys, ctx};
      const slot = await new Promise(res => { keys.forEach(k => k.onclick = () => { if(ctx.busy || ctx.dead) return; keys.forEach(x => x.onclick = null); res({s: +k.dataset.s, t: ctx.t()}); }); });
      if(ctx.dead) return;
      unbindHint();
      log.rt_ms = slot.t - log.input_enabled_at_ms;
      log.extra.chosen_slot = slot.s;
      const right = card.slot_by_rule[rule];
      const correct = slot.s === right;
      emitAnswer(ctx, log, correct, {rule: rule});
      log.is_correct_first = correct && log.hint_count === 0;
      if(!correct){
        log.wrong_count = 1; log.result = 'failed';
        log.error_type.push(prevRule && rule !== prevRule && slot.s === card.slot_by_rule[prevRule] ? 'perseverative' : 'other');
        keys[right].classList.add('reveal'); $('#fb').textContent = '❌';
      } else {
        log.result = log.hint_count > 0 ? 'correct_after_hint' : 'correct_first'; $('#fb').textContent = '✔️';
      }
      ctx.push(log);
      $('#bar').style.width = Math.round(card.trial_idx / deck.n_trials * 100) + '%';
      prog(ctx, `${practice ? '연습 ' : ''}${card.trial_idx}/${deck.n_trials}`);
      prevRule = rule; sinceShift++;
      await sleep(correct ? 650 : 1400);
    }
  },
  summaryExtra(sess){
    const m = sess.trials.filter(t => !t.is_practice);
    const sw = m.filter(t => t.extra.is_switch), rp = m.filter(t => !t.extra.is_switch);
    const acc = a => a.length ? +(a.filter(t => t.is_correct_first).length / a.length).toFixed(3) : null;
    const rt = a => median(a.filter(t => t.is_correct_first).map(t => t.rt_ms));
    const a = rt(sw), b = rt(rp);
    return {n_switch_trials: sw.length, acc_switch: acc(sw), acc_repeat: acc(rp), rt_switch_median_ms: a, rt_repeat_median_ms: b,
      switch_cost_ms: (a != null && b != null) ? a - b : null,
      perseverative_rate: m.length ? +(m.filter(t => t.error_type.includes('perseverative')).length / m.length).toFixed(3) : null};
  }
};
