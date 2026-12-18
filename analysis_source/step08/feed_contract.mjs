// 개발용 화면 어댑터: 서버 순서를 그대로 유지하며 계약 밖의 키를 거부한다.
const keys=['id','type','title','summary','regionCode','tags','targetUrl','institutionName'];
export function readFeed(payload){
  if (!payload || Object.keys(payload).length!==1 || !Array.isArray(payload.cards)) throw Error('invalid_feed');
  const seen=new Set();
  return payload.cards.map(c=>{
    if (!c || Object.keys(c).length!==keys.length || !keys.every(k=>Object.hasOwn(c,k))) throw Error('invalid_card');
    if (!keys.filter(k=>k!=='tags').every(k=>typeof c[k]==='string') || !Array.isArray(c.tags) || !c.tags.every(t=>typeof t==='string') || !c.id || seen.has(c.id)) throw Error('invalid_card');
    seen.add(c.id); return {...c,tags:[...c.tags]};
  });
}
