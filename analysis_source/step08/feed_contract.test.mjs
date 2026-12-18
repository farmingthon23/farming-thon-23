import {test} from 'node:test'; import assert from 'node:assert/strict'; import {readFeed} from './feed_contract.mjs';
const card=id=>({id,type:'local_edu',title:'합성',summary:'시험',regionCode:'demo',tags:['demo'],targetUrl:'https://example.org/',institutionName:'가상'});
test('순서와 ID 유지',()=>assert.deepEqual(readFeed({cards:[card('b'),card('a')]}).map(c=>c.id),['b','a']));
test('내부 필드 거부',()=>{assert.throws(()=>readFeed({mode:'Q1',cards:[]}));assert.throws(()=>readFeed({cards:[{...card('a'),score:1}]}));});
test('빈 목록 및 중복',()=>{assert.deepEqual(readFeed({cards:[]}),[]);assert.throws(()=>readFeed({cards:[card('a'),card('a')]}));});
