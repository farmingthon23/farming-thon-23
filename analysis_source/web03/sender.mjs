// collector.mjs 의 send(payload) 자리에 꽂는 전송기. 서버(POST /api/v1/sessions)의 응답을 collector 가 읽는 모양으로 바꾼다.
//  - 저장 완료(200/201, delivery:"complete", storage.stored:true) → {stored:true, session_id}  → 대기열에서 '확인됨'으로 바뀜
//  - 202 test_only(메모리 시험 저장소)는 실저장이 아니므로 {status:202} → 대기열에 그대로 남음 (다시 보냄)
//  - 400/401/403/409/422 → {status} → collector 가 '막힘'으로 표시 (자동 재전송 안 함)
//  - 네트워크 오류·5xx → 예외/{status} → 대기열에 남아 나중에 다시 보냄
// 토큰은 호출할 때마다 getToken()에서 받고 어디에도 저장하지 않는다.
export function makeSender(baseUrl, getToken, fetchImpl = globalThis.fetch) {
  const url = String(baseUrl).replace(/\/+$/, '') + '/api/v1/sessions';
  return async payload => {
    const token = await getToken();
    const res = await fetchImpl(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + token },
      body: JSON.stringify(payload),
    });
    let body = null;
    try { body = await res.json(); } catch { /* 본문 없음 */ }
    if ((res.status === 200 || res.status === 201) && body?.ok === true && body.delivery === 'complete' && body.storage?.stored === true) {
      return { stored: true, session_id: body.session_id };
    }
    return { status: res.status };
  };
}
