'use strict';
/* g09 같은 소리 찾기 - 이 게임의 규칙·화면. 공통 기능은 ../common/engine.js */
/* ---------- ⑨ 같은 소리 찾기 ---------- */
GAMEDEFS.sound_same = {
  intro: ['낱말 두 개를 차례로 들려줄 거예요 🔊', '두 소리가 같으면 "같아요", 다르면 "달라요"를 눌러요 👆', '다시 듣고 싶으면 💡 힌트를 눌러요'],
  speak: '낱말 두 개를 잘 들으세요. 두 소리가 같은지 다른지 눌러 주세요.',
  run(item, ctx){
    const modes = new Set();
    const hear = async (rate) => {
      modes.add(await playKey(item.audio_keys[0], item.texts[0], rate)); await sleep(item.isi_ms);
      modes.add(await playKey(item.audio_keys[1], item.texts[1], rate));
    };
    return choiceTrial(ctx, item, {
      prompt: '두 소리는 같을까요, 다를까요?',
      maxRetry: 1,
      extra: {pair_id: item.pair_id, is_same: item.is_same, contrast_type: item.contrast_type, replay_count: 0},
      render(body, log){
        body.innerHTML = `<div class="opts" id="opts"></div>`;
        const mk = (t, c) => { const b = document.createElement('button'); b.style.fontSize = '28px'; b.style.padding = '22px 30px'; b.textContent = t; b.style.background = c; $('#opts', body).appendChild(b); return b; };
        const opts = [mk('같아요 🟰', '#fff'), mk('달라요 ↔️', '#fff')];
        return {opts, correct: item.is_same ? 0 : 1};
      },
      before: async (body, log) => { await hear(); log.extra.audio_mode = [...modes].join('+'); },
      hint1: async (body, log) => { log.extra.replay_count++; await hear(); },
      hint2: async (body, log) => { log.extra.replay_count++; await hear(0.7); },
      errTag: i => i === 0 ? 'false_same' : 'false_different'
    });
  },
  summaryExtra(sess){
    const m = sess.trials.filter(t => !t.is_practice);
    const same = m.filter(t => t.extra.is_same), diff = m.filter(t => !t.extra.is_same);
    const chosen = m.filter(t => t.extra.first_choice_idx != null);
    const sel = chosen.filter(t => t.extra.first_choice_idx === 0).length; // '같아요'를 첫 선택한 횟수
    return {response_bias: chosen.length ? +(sel / chosen.length).toFixed(3) : null,
      balanced_acc: (same.length && diff.length) ? +((same.filter(t => t.is_correct_first).length / same.length + diff.filter(t => t.is_correct_first).length / diff.length) / 2).toFixed(3) : null};
  }
};
