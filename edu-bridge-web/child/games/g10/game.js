'use strict';
/* g10 똑같은 그림 찾기 - 이 게임의 규칙·화면. 공통 기능은 ../common/engine.js */
/* ---------- ⑩ 똑같은 그림 찾기 ---------- */
GAMEDEFS.pic_match = {
  intro: ['위에 원본 그림이 있어요 🖼️', '아래에서 원본과 똑같은 방향의 그림을 골라요 👆', '뒤집히거나 돌아간 그림은 달라요!'],
  run(item, ctx){
    return choiceTrial(ctx, item, {
      prompt: '원본과 똑같은 그림을 골라요!',
      extra: {tier: item.tier, grid_size: item.grid_size, answer_transform: 'identity'},
      render(body){
        body.innerHTML = `<div id="orig" style="text-align:center">${gridSvg(item.original, item.color, 120, item.grid_size)}</div><div class="opts" id="opts"></div>`;
        const opts = item.options.map(o => { const b = document.createElement('button'); b.innerHTML = gridSvg(o.cells, item.color, 110, item.grid_size); $('#opts', body).appendChild(b); return b; });
        return {opts, correct: item.answer_index};
      },
      hint1: async (body) => { const o = $('#orig', body); o.classList.add('spin'); await sleep(1900); o.classList.remove('spin'); },
      errTag: i => item.options[i].transform,
      onWrong: (i, log) => { log.extra.chosen_transform = item.options[i].transform; }
    });
  }
};
