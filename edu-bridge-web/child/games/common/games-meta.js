/* 게임 목록 (허브와 각 게임 페이지가 함께 쓴다). 폴더 이름은 가이드의 g01~g12 규칙을 따른다. */
const EDU_GAMES = [
  {id:'seq_tap',      folder:'g01', no:'①', name:'반짝반짝 순서 따라 누르기', dom:'작업기억', note:'순서를 기억해요'},
  {id:'digit_back',   folder:'g02', no:'②', name:'거꾸로 숫자',              dom:'작업기억', note:'소리가 나와요'},
  {id:'sign_search',  folder:'g03', no:'③', name:'숨은 표지판 찾기',          dom:'주의',     note:'똑같은 그림 찾기'},
  {id:'go_nogo',      folder:'g04', no:'④', name:'멈춤 신호',                dom:'주의',     note:'초록은 누르고 빨강은 참기'},
  {id:'pattern_pick', folder:'g05', no:'⑤', name:'다음 무늬 고르기',          dom:'규칙 추론', note:'빈칸에 들어갈 그림'},
  {id:'rule_shift',   folder:'g06', no:'⑥', name:'분류 기준 바꾸기',          dom:'규칙 추론', note:'색깔·모양·개수로 짝 찾기'},
  {id:'word_pic',     folder:'g07', no:'⑦', name:'낱말 듣고 그림 고르기',      dom:'기초 학습', note:'소리가 나와요'},
  {id:'num_sense',    folder:'g08', no:'⑧', name:'많고 적음·식 맞추기',        dom:'기초 학습', note:'수 감각'},
  {id:'sound_same',   folder:'g09', no:'⑨', name:'같은 소리 찾기',            dom:'지각',     note:'소리가 나와요'},
  {id:'pic_match',    folder:'g10', no:'⑩', name:'똑같은 그림 찾기',          dom:'지각',     note:'뒤집힌 그림 구별'},
];
