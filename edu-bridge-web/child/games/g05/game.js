'use strict';
/* g05 다음 무늬 고르기 - 이 게임의 규칙·화면. 공통 기능은 ../common/engine.js */
/* ---------- ⑤ 다음 무늬 고르기 ---------- */
GAMEDEFS.pattern_pick = {
  intro: ['그림이 어떤 규칙으로 놓여 있는지 살펴봐요 🧩', '빈칸(?)에 들어갈 그림을 아래에서 골라요 👆', '어려우면 💡 힌트를 눌러요'],
  run(item, ctx){
    return choiceTrial(ctx, item, {
      prompt: '빈칸에 들어갈 그림은 어느 것일까요?',
      extra: {rule_count: item.rule_count, rules: item.rules},
      render(body){
        let h = '<div class="mat" id="mat">';
        for(let r = 0; r < 3; r++) for(let c = 0; c < 3; c++){
          h += (r === 2 && c === 2) ? '<div class="mc"><div style="width:76px;height:76px;border:3px dashed #aaa;border-radius:9px;display:flex;align-items:center;justify-content:center;font-size:32px;color:#aaa">?</div></div>'
            : `<div class="mc" data-r="${r}">${cardSvg(item.matrix[r][c], 76)}</div>`;
        }
        h += '</div><div class="opts" id="opts"></div>';
        body.innerHTML = h;
        const opts = item.options.map(o => { const b = document.createElement('button'); b.innerHTML = cardSvg(o.cell, 76); $('#opts', body).appendChild(b); return b; });
        return {opts, correct: item.answer_index};
      },
      hint1: async (body) => { $$('#mat .mc[data-r="2"]', body).forEach(e => e.classList.add('hl')); await sleep(2200); $$('#mat .mc', body).forEach(e => e.classList.remove('hl')); },
      errTag: i => item.options[i].distractor_type,
      onWrong: (i, log) => { log.extra.chosen_distractor_type = item.options[i].distractor_type; }
    });
  }
};
