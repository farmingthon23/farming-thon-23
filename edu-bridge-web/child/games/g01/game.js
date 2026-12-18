'use strict';
/* g01 반짝반짝 순서 따라 누르기 - 이 게임의 규칙·화면. 공통 기능은 ../common/engine.js */
/* ---------- ① 반짝반짝 순서 따라 누르기 ---------- */
GAMEDEFS.seq_tap = {
  intro: ['불이 켜지는 칸을 잘 보세요 👀', '불이 다 꺼지면, 켜진 순서대로 눌러요 👆', '어려우면 💡 힌트를 눌러도 돼요'],
  stop: ctx => consecFails(ctx) >= 2,
  async run(item, ctx){
    const L = item.sequence.length;
    const log = newLog(ctx, item, {target_seq: item.sequence, direction: item.direction});
    ctx.stage.innerHTML = `<div class="msg" id="msg">잘 보세요! 👀</div><div class="grid3" id="g">${[...Array(9)].map((_, c) => `<button class="cell" data-c="${c}"></button>`).join('')}</div>`;
    const cells = $$('#g .cell');
    const flash = async seq => { for(const c of seq){ cells[c].classList.add('flash'); await sleep(item.flash_ms); cells[c].classList.remove('flash'); await sleep(item.gap_ms); } };
    const ask = () => { $('#msg').textContent = '이제 같은 순서로 눌러요 👆'; };
    log.presented_at_ms = ctx.t();
    ctx.busy = true; await sleep(500); await flash(item.sequence); ctx.busy = false;
    if(ctx.dead) return;
    ask();
    const inp = {taps: [], res: null}, help = {at: null};
    bindHint(ctx, log, [
      async () => { $('#msg').textContent = '다시 보세요! 👀'; inp.taps = []; await flash(item.sequence); ask(); },
      async () => { $('#msg').textContent = '첫 번째 칸이에요!'; inp.taps = []; for(let k = 0; k < 2; k++){ cells[item.sequence[0]].classList.add('flash'); await sleep(450); cells[item.sequence[0]].classList.remove('flash'); await sleep(250); } ask(); },
      async () => { log.extra.answer_revealed = true; log.extra.excluded_from_accuracy = true; inp.taps = []; item.sequence.forEach((c, k) => { cells[c].textContent = k + 1; cells[c].classList.add('num'); }); await sleep(2500); cells.forEach(c => { c.textContent = ''; c.classList.remove('num'); }); ask(); }
    ], help);
    cells.forEach((el, c) => el.onclick = () => {
      if(ctx.busy || ctx.dead || !inp.res) return;   // 결과를 보여 주는 동안 누른 건 무시
      inp.taps.push({cell: c, t: ctx.t()});
      el.classList.add('press'); setTimeout(() => el.classList.remove('press'), 160);
      if(inp.taps.length === L && inp.res){ const r = inp.res; inp.res = null; r(inp.taps.slice()); }
    });
    log.input_enabled_at_ms = ctx.t();
    window.__CUR = {id: uniq(), kind: 'seq', game: ctx.gid, seq: item.sequence, cells, ctx, getTaps: () => inp.taps.length};
    let attempt = 0;
    while(true){
      const taps = await new Promise(res => { inp.res = res; });
      if(ctx.dead) return;
      const input = taps.map(x => x.cell);
      const ok = input.every((c, i) => c === item.sequence[i]);
      emitAnswer(ctx, log, ok, {attempt: attempt + 1});
      if(attempt === 0){
        log.rt_ms = taps[0].t - log.input_enabled_at_ms;
        log.extra.input_seq = input;
        log.extra.inter_tap_ms = taps.slice(1).map((x, i) => x.t - taps[i].t);
        log.is_correct_first = ok && log.hint_count === 0;
      } else {
        log.rt_after_help_ms = taps[0].t - (help.at != null ? help.at : log.input_enabled_at_ms);
      }
      if(ok){ $('#msg').textContent = '맞았어요! ⭐'; setResult(log, true); await sleep(700); break; }
      log.wrong_count++;
      const et = seqError(item.sequence, input); log.error_type.push(et);
      if(attempt === 0){ log.extra.wrong_positions = input.map((c, i) => c !== item.sequence[i] ? i : -1).filter(i => i >= 0); log.extra.first_error_type = et; }
      cells.forEach(c => c.classList.add('shake')); setTimeout(() => cells.forEach(c => c.classList.remove('shake')), 320);
      if(attempt < 2){
        attempt++; log.retry_count++;
        $('#msg').textContent = '아쉬워요. 다시 눌러 볼까요?'; await sleep(900); ask();
        inp.taps = []; help.at = ctx.t();
      } else {
        setResult(log, false); unbindHint();
        $('#msg').textContent = '괜찮아요! 이런 순서였어요'; ctx.busy = true; await flash(item.sequence); ctx.busy = false; break;
      }
    }
    unbindHint(); ctx.push(log);
  }
};
