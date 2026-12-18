'use strict';
/* g07 낱말 듣고 그림 고르기 - 이 게임의 규칙·화면. 공통 기능은 ../common/engine.js */
/* ---------- ⑦ 낱말 듣고 그림 고르기 ---------- */
GAMEDEFS.word_pic = {
  intro: ['낱말을 소리로 들려줄 거예요 🔊', '들은 낱말에 맞는 그림을 눌러요 👆', '다시 듣고 싶으면 🔊 버튼을 눌러요'],
  speak: '낱말을 잘 듣고, 맞는 그림을 눌러 주세요.',
  run(item, ctx){
    const ROLE = item.options.map(o => o.role);
    const modes = new Set();
    return choiceTrial(ctx, item, {
      prompt: '들은 낱말에 맞는 그림을 골라요!',
      extra: {target_id: item.target_id, meaning_type: item.meaning_type, replay_count: 0},
      render(body, log){
        body.innerHTML = `<button class="spk" id="spk">🔊</button><div class="opts" id="opts"></div>`;
        const opts = item.options.map(o => { const b = document.createElement('button'); b.innerHTML = `<span class="big">${o.emoji}</span>`; $('#opts', body).appendChild(b); return b; });
        $('#spk', body).onclick = async () => { log.extra.replay_count++; modes.add(await playKey(item.audio_key, item.target_text)); log.extra.audio_mode = [...modes].join('+'); };
        return {opts, correct: item.answer_index};
      },
      before: async (body, log) => { modes.add(await playKey(item.audio_key, item.target_text)); log.extra.audio_mode = [...modes].join('+'); },
      hint1: async (body, log) => { log.extra.replay_count++; await playKey(item.audio_key, item.target_text, 0.8); },
      errTag: i => ROLE[i],
      onWrong: (i, log) => { log.extra.chosen_distractor_type = ROLE[i]; }
    });
  }
};
