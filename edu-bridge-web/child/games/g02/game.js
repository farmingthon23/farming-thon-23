'use strict';
/* g02 거꾸로 숫자 - 이 게임의 규칙·화면. 공통 기능은 ../common/engine.js */
/* ---------- ② 거꾸로 숫자 ---------- */
GAMEDEFS.digit_back = {
  intro: ['숫자를 소리로 들려줄 거예요 🔊', '들은 숫자를 거꾸로, 마지막 숫자부터 눌러요 🔁', '예: 1 → 2 → 3 이었다면 3 → 2 → 1 로 눌러요'],
  speak: '숫자를 잘 들으세요. 들은 숫자를 거꾸로, 마지막 숫자부터 눌러 주세요.',
  stop: ctx => consecFails(ctx) >= 2,
  async run(item, ctx){
    const L = item.digits.length;
    const log = newLog(ctx, item, {target_digits: item.digits, answer_digits: item.answer});
    ctx.stage.innerHTML = `<div class="msg" id="msg">잘 들어요! 🔊</div><div class="shown" id="shown"></div><div class="pad" id="pad">${[1,2,3,4,5,6,7,8,9].map(d => `<button data-d="${d}">${d}</button>`).join('')}</div><div class="row" style="margin-top:10px"><button class="btn sub small" id="back">⌫ 지우기</button></div>`;
    const modes = new Set();
    const hear = async () => { for(let k = 0; k < L; k++){ const d = item.digits[k]; modes.add(await playKey(item.audio_keys[k], DIGIT_TEXT[d])); await sleep(item.isi_ms * 0.6); } };
    const inp = {digits: [], t: [], res: null}, help = {at: null};
    const draw = () => { $('#shown').innerHTML = [...Array(L)].map((_, i) => `<div class="d ${inp.digits[i] == null ? 'empty' : ''}">${inp.digits[i] == null ? '' : inp.digits[i]}</div>`).join(''); };
    draw();
    log.presented_at_ms = ctx.t();
    ctx.busy = true; await sleep(500); await hear(); ctx.busy = false;
    if(ctx.dead) return;
    log.extra.audio_mode = [...modes].join('+');
    const ask = () => { $('#msg').textContent = '거꾸로 눌러요! 🔁 (마지막 숫자부터)'; };
    ask();
    bindHint(ctx, log, [
      async () => { $('#msg').textContent = '다시 들어요! 🔊'; inp.digits = []; inp.t = []; draw(); await hear(); ask(); },
      async () => { $('#msg').textContent = '마지막으로 들은 숫자부터 눌러요! ⬅️'; await sleep(2200); ask(); },
      async () => { log.extra.answer_revealed = true; log.extra.excluded_from_accuracy = true; $('#msg').textContent = '들은 순서: ' + item.digits.join(' → '); await sleep(3000); ask(); }
    ], help);
    $$('#pad button').forEach(b => b.onclick = () => {
      if(ctx.busy || ctx.dead || !inp.res || inp.digits.length >= L) return;
      inp.digits.push(+b.dataset.d); inp.t.push(ctx.t()); draw();
      if(inp.digits.length === L && inp.res){ const r = inp.res; inp.res = null; r(); }
    });
    $('#back').onclick = () => { if(ctx.busy || inp.digits.length === 0) return; inp.digits.pop(); inp.t.pop(); log.extra.n_backspace = (log.extra.n_backspace || 0) + 1; draw(); };
    log.input_enabled_at_ms = ctx.t();
    log.extra.n_backspace = 0;
    window.__CUR = {id: uniq(), kind: 'digit', game: ctx.gid, answer: item.answer, ctx, getTaps: () => inp.digits.length};
    let attempt = 0;
    while(true){
      await new Promise(res => { inp.res = res; });
      if(ctx.dead) return;
      const input = inp.digits.slice(), tt = inp.t.slice();
      const ok = input.every((d, i) => d === item.answer[i]);
      emitAnswer(ctx, log, ok, {attempt: attempt + 1});
      if(attempt === 0){
        log.rt_ms = tt[0] - log.input_enabled_at_ms;
        log.extra.input_digits = input;
        log.is_correct_first = ok && log.hint_count === 0;
      } else log.rt_after_help_ms = tt[0] - (help.at != null ? help.at : log.input_enabled_at_ms);
      if(ok){ $('#msg').textContent = '맞았어요! ⭐'; setResult(log, true); await sleep(700); break; }
      log.wrong_count++;
      let et;
      if(input.every((d, i) => d === item.digits[i])) et = 'forward_order';
      else if(new Set(input).size < input.length) et = 'repeat';
      else if([...input].sort().join() === [...item.digits].sort().join()) et = 'swap';
      else if(input.some(d => !item.digits.includes(d))) et = 'substitute';
      else et = 'omit';
      log.error_type.push(et);
      if(attempt === 0){ log.extra.wrong_positions = input.map((d, i) => d !== item.answer[i] ? i : -1).filter(i => i >= 0); }
      $('#shown').classList.add('shake'); setTimeout(() => $('#shown').classList.remove('shake'), 320);
      if(attempt < 2){
        attempt++; log.retry_count++;
        $('#msg').textContent = '아쉬워요. 다시 눌러 볼까요?'; await sleep(900); ask();
        inp.digits = []; inp.t = []; draw(); help.at = ctx.t();
      } else {
        setResult(log, false); unbindHint();
        $('#msg').textContent = '괜찮아요! 정답은 ' + item.answer.join(' → ') + ' 이었어요'; await sleep(2200); break;
      }
    }
    unbindHint(); ctx.push(log);
  }
};
