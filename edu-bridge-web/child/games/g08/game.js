'use strict';
/* g08 많고 적음·식 맞추기 - 이 게임의 규칙·화면. 공통 기능은 ../common/engine.js */
/* ---------- ⑧ 많고 적음·식 맞추기 ---------- */
GAMEDEFS.num_sense = {
  intro: ['그림을 보고 수를 생각해 봐요 🔢', '"더 많은 쪽"을 고르는 문제도, "더 적은 쪽"을 고르는 문제도 있어요. 질문을 잘 읽어요!', '그림에 맞는 식을 고르는 문제도 있어요 👆'],
  run(item, ctx){
    const count = async (body) => {
      const es = $$('.e', body);
      for(const e of es){ e.classList.add('hi'); await sleep(260); e.classList.remove('hi'); }
    };
    if(item.item_type === 'compare'){
      return choiceTrial(ctx, item, {
        prompt: item.question === 'less' ? '어느 쪽이 <span style="color:#e0504a">더 적을까요?</span>' : '어느 쪽이 <span style="color:#2f7be0">더 많을까요?</span>',
        extra: {item_type: 'compare', question: item.question, value_a: item.value_a, value_b: item.value_b, ratio: item.ratio},
        render(body){
          body.innerHTML = '<div class="opts" id="opts" style="align-items:flex-start"></div>';
          const mk = n => { const d = document.createElement('div'); d.innerHTML = Array(n).fill(`<span class="e">${item.icon}</span>`).join('') + '<div class="num" style="display:none">' + n + '</div>'; d.className = 'grp'; $('#opts', body).appendChild(d); return d; };
          const opts = [mk(item.value_a), mk(item.value_b)];
          return {opts, correct: item.answer_side === 'left' ? 0 : 1};
        },
        hint1: count, hint2: async (body) => { $$('.num', body).forEach(n => n.style.display = 'block'); await sleep(1500); },
        errTag: () => 'wrong_side'
      });
    }
    return choiceTrial(ctx, item, {
      prompt: '그림에 맞는 식은 어느 것일까요?',
      extra: {item_type: 'equation', value_a: item.value_a, value_b: item.value_b, answer_expr: item.answer_expr},
      render(body){
        body.innerHTML = `<div class="row"><div class="grp" style="cursor:default;width:auto">${Array(item.value_a).fill(`<span class="e">${item.icon}</span>`).join('')}</div><span style="font-size:34px;font-weight:700">+</span><div class="grp" style="cursor:default;width:auto">${Array(item.value_b).fill(`<span class="e">${item.icon}</span>`).join('')}</div></div><div class="opts" id="opts"></div>`;
        const opts = item.options.map(o => { const b = document.createElement('button'); b.className = 'ebtn'; b.textContent = o.expr.replace('-', '−'); $('#opts', body).appendChild(b); return b; });
        return {opts, correct: item.answer_index};
      },
      hint1: count,
      errTag: i => item.options[i].error_type
    });
  }
};
