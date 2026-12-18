// 17번 시험용 수집기 시나리오 실행기: 실제 collector.mjs + sender.mjs 로 실제 서버(HTTP)에 보낸다.
// 사용: node scenario17.mjs <시나리오> <서버주소> <토큰> <owner> <childId> <grade> <세션파일...>
// 결과는 JSON 한 줄로 출력한다 (파이썬 시험이 읽는다). 토큰은 출력하지 않는다.
import { readFileSync } from 'node:fs';
import { Collector, MemoryStore, payload } from './collector.mjs';
import { makeSender } from './sender.mjs';

const [, , scenario, base, token, owner, childId, grade, ...files] = process.argv;
const sessions = files.map(f => JSON.parse(readFileSync(f, 'utf8')));
const account = { owner, childId, childGrade: Number(grade) };
const log = [];   // 서버가 실제로 돌려준 응답 기록 (상태 코드, 전달 구분, 중복 여부, 표시)

// fetch 를 감싸서 서버 응답을 기록한다. failAfter: 응답을 받은 '뒤에' 예외를 던져 응답 유실을 흉내 낸다.
function wrapFetch({ failAfterFirst = false } = {}) {
  let n = 0;
  return async (url, opts) => {
    const res = await fetch(url, opts);
    const body = await res.clone().json().catch(() => null);
    log.push({ status: res.status, delivery: body?.delivery, duplicate: body?.storage?.duplicate, flags: body?.flags, code: body?.error?.code });
    n++;
    if (failAfterFirst && n === 1) throw new Error('응답 유실(저장은 서버에서 끝남)');
    return res;
  };
}
const sender = (opts) => makeSender(base, async () => token, wrapFetch(opts));
const out = {};

if (scenario === 'send_all') {            // 순서대로 저장 → 전송
  const c = new Collector(new MemoryStore(), account, sender());
  for (const s of sessions) { await c.save(s, true); await c.flush(); }
  out.pending = await c.pending();
} else if (scenario === 'dup') {          // 같은 판을 두 번 등록·두 번 전송 + 서버에 직접 다시 전송
  const store = new MemoryStore(); const c = new Collector(store, account, sender());
  await c.save(sessions[0], true); await c.save(sessions[0], true);
  out.queued_rows = (await store.list()).length;
  await c.flush(); await c.flush();
  out.pending = await c.pending();
  const direct = sender(); out.direct = [await direct(payload(sessions[0], account)), await direct(payload(sessions[0], account))];
} else if (scenario === 'lost_ack') {     // 서버 저장 직후 응답 유실 → 대기 항목이 남았다가 재전송 후 사라져야 한다
  const store = new MemoryStore(); const c1 = new Collector(store, account, sender({ failAfterFirst: true }));
  await c1.save(sessions[0], true); await c1.flush();
  out.pending_after_lost = await c1.pending();
  const c2 = new Collector(store, account, sender());    // 앱을 다시 켠 것처럼 같은 저장소를 새 수집기로 연다
  await c2.flush(); out.pending_after_retry = await c2.pending();
} else if (scenario === 'offline') {      // 오프라인에서 끝내고(전송 실패), 나중에(다음 날) 앱을 다시 켜서 전송
  const store = new MemoryStore();
  const off = new Collector(store, account, async () => { throw new Error('offline'); });
  await off.save(sessions[0], true); await off.flush();
  out.pending_offline = await off.pending();
  const on = new Collector(store, account, sender());
  await on.flush(); out.pending_online = await on.pending();
  out.sent_started_at = sessions[0].started_at;
} else if (scenario === 'privacy') {      // 가입 정보가 게임 요청·오프라인 목록에 들어가지 않는지
  const dirty = { ...sessions[0], nickname: '하늘맘', regionCode: 'seoul-gangnam', supportTags: ['voucher', 'care_gap'], consentSigned: true, socialScore: 0.4321, token: 'SECRET-TOKEN' };
  const store = new MemoryStore(); const c = new Collector(store, account, async () => { throw new Error('offline'); });
  await c.save(dirty, true);
  out.offline_list = JSON.stringify(await store.list());   // 오프라인 대기 목록 전체
  out.request_body = JSON.stringify(payload(dirty, account));
}
out.log = log;
console.log(JSON.stringify(out));
