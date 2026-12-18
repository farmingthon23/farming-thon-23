#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
기관 데이터 변환 스크립트 (한 번만 실행하면 된다)

입력  data/raw/기관모음클로드조사_사진반영.xlsx   (시트: 기관 안내 / 특화 프로그램 / 구별 / 교육지원청별 / 드롭다운 옵션)
      data/raw/*지역아동센터*.csv                (선택. 없으면 경고만 하고 넘어간다)
출력  data/institutions.json      기관 목록(배열)
      data/districts.json         자치구 정보(구별 시트)
      data/filter-options.json    드롭다운 옵션 시트(필터 칩 값)
      data/raw/unlocatable.json   지도에서 위치를 찾을 수 없는 기관 목록 (참고용 점검 파일. 주소 없음 / 주소 불완전 / 검색 질의 없음)

분류·범위는 OVERRIDES(기관 안내 시트 행별)로 정한다. 새 행이 생겨 OVERRIDES 에 없으면 이름으로 추정하고 경고를 출력한다.

좌표 정책 (중요)
  - 카카오 정책상 로컬 API 결과(좌표·주소)는 저장해서 쓸 수 없고 실시간 호출만 허용된다.
    그래서 이 스크립트는 API 를 부르지 않고(REST 키·캐시·네트워크 사용 없음) 항상 좌표 없이 JSON 을 만든다.
  - point 행에는 브라우저가 열릴 때 카카오 JS SDK(services)로 실시간 조회할 질의만 넣는다. 좌표는 메모리에만 두고 저장하지 않는다.
      geocodeQuery  괄호·층·건물명을 뺀 '건물번호까지' 의 주소 (건물번호가 없으면 null)
      keywordQuery  주소 괄호 안 장소명 (예: 서울묵동초). 없으면 null
      addressIncomplete  true 이면 어떤 검색도 하지 않는다 (예: 은평대영학교, address 는 엑셀 원문 그대로)
  - 예외: 공공데이터포털 CSV 에 위도·경도가 있으면(서울 범위 안) 그 값만 lat/lng 로 쓴다 (geocodeMethod = "provided").
같은 장소(주소가 같은 기관)는 locationKey 가 같다. 지도 화면에서 마커 하나로 합치고 상세카드에 함께 보여 주는 데 쓴다.

사용
  python scripts/build-institutions.py        # 키·인터넷 연결 없이 실행된다

규칙
  - 엑셀의 "확인 필요" 같은 값은 그대로 둔다. 비어 있는 칸을 임의로 채우지 않는다.
  - 원문(예: "경계선지능")은 JSON 에 그대로 보존한다. 화면 표시용 순화는 지도 페이지(map.js)에서 한다.
  - 지역아동센터·키움센터 CSV 는 CSV_SOURCES 에 항목만 추가하면 같은 방식으로 읽는다. (키움센터 원본은 아직 없음)
"""
from __future__ import annotations

import argparse
import csv
import glob
import hashlib
import json
import re
import sys
import warnings
from datetime import date, datetime
from pathlib import Path

# 엑셀의 '데이터 유효성(드롭다운)' 확장은 읽지 않아도 되는 정보라 openpyxl 경고만 끈다.
warnings.filterwarnings("ignore", message="Data Validation extension")

BASE = Path(__file__).resolve().parent.parent  # edu-bridge-web/
RAW_DIR = BASE / "data" / "raw"
OUT_DIR = BASE / "data"
DEFAULT_XLSX = "기관모음클로드조사_사진반영.xlsx"
UNLOCATABLE_PATH = RAW_DIR / "unlocatable.json"

SEOUL_GU = [
    "종로구", "중구", "용산구", "성동구", "광진구", "동대문구", "중랑구", "성북구", "강북구",
    "도봉구", "노원구", "은평구", "서대문구", "마포구", "양천구", "강서구", "구로구", "금천구",
    "영등포구", "동작구", "관악구", "서초구", "강남구", "송파구", "강동구",
]
GU_RE = re.compile("|".join(sorted(SEOUL_GU, key=len, reverse=True)))
CITYWIDE_RE = re.compile(r"서울\s*(시)?\s*(전역|전체|어디서나)|온라인|카카오톡|채널|전국|비대면")
MULTI_RE = re.compile(r"\d+\s*개\s*교육지원청")
ADDRESS_RE = re.compile(r"[가-힣0-9]+(로|길)\s*\d|[가-힣]+(동|가)\s*\d")
# 건물번호(도로명) 또는 지번까지 있는 주소인지: '길 27', '로 101', '동 123-4'. '고산자로8길'처럼 번호 없이 끝나면 맞지 않는다.
BUILDING_NO_RE = re.compile(r"(?:로|길|동|가|리)\s*\d+(?:-\d+)?(?=\s|,|$)")
SEOUL_BBOX = (37.40, 37.75, 126.70, 127.20)  # lat 최소·최대, lng 최소·최대 (CSV 좌표 검증용)

# 컬럼 후보 (공백·가운뎃점 무시, 정확히 일치 → 포함 순으로 찾는다)
GUIDE_COLS = {
    "name": ["기관·사업명", "기관명", "사업명", "기관"],
    "program": ["경계선지능 특화 프로그램", "특화 프로그램", "프로그램"],
    "description": ["하는 일", "하는일", "내용"],
    "target": ["대상"],
    "cost": ["비용"],
    "howToApply": ["신청·이용 방법", "신청 방법", "이용 방법"],
    "phone": ["문의처", "연락처", "전화"],
    "assessment": ["검사 제공", "검사"],
    "connectCard": ["직접 연결 카드", "연결 카드"],
    "location": ["위치", "주소", "소재지"],
    "source": ["출처"],
    "checkedAt": ["확인일"],
    "note": ["주의", "비고"],
}
PROGRAM_COLS = {
    "program": ["프로그램", "프로그램명"],
    "org": ["운영 기관", "운영기관", "운영 주체"],
    "degree": ["특화 정도", "특화정도"],
    "gu": ["위치(구)", "위치구", "위치"],
}
DISTRICT_COLS = {
    "district": ["자치구"],
    "eduOffice": ["관할 교육지원청", "교육지원청"],
    "specialEdPhone": ["특수교육지원센터 전화", "센터 전화"],
    "localInstitutions": ["구 안에 있는 기관·사업", "구 안 기관"],
    "dreamStart": ["드림스타트 문의", "드림스타트"],
    "website": ["구청 누리집", "누리집"],
    "note": ["비고"],
}
EDU_COLS = {
    "office": ["교육지원청"],
    "phone": ["특수교육지원센터 전화", "센터 전화", "전화"],
    "location": ["센터 위치", "위치", "주소"],
}
CSV_COLS = {
    "name": ["시설명", "기관명", "센터명", "시설이름"],
    "address": ["소재지도로명주소", "도로명주소", "소재지도로명", "주소", "소재지지번주소", "소재지"],
    "phone": ["전화번호", "시설전화번호", "연락처", "대표전화"],
    "lat": ["위도", "latitude", "lat"],
    "lng": ["경도", "longitude", "lng", "lon"],
    "sido": ["시도명", "시도"],
    "gu": ["시군구명", "시군구", "자치구"],
}
# CSV 원본 추가 구조: 키움센터 CSV 가 생기면 patterns 에 맞는 파일만 data/raw/ 에 넣으면 된다.
CSV_SOURCES = [
    {"category": "지역아동센터", "patterns": ["*지역아동센터*.csv", "*지역아동*.csv"], "columns": CSV_COLS},
    {"category": "키움센터", "patterns": ["*키움센터*.csv", "*키움*.csv"], "columns": CSV_COLS},
]

# 지도 화면의 기관 분류. (엑셀에 분류 컬럼이 없어 아래 OVERRIDES 로 행마다 정한다. 화면 라벨은 3단계에서 정한다)
CATEGORIES = ["특화기관", "병원", "교육지원청", "특수교육지원센터", "지역아동센터", "키움센터", "특수학교"]

# '기관 안내' 15행의 category·scope 설정. 키 = 기관·사업명의 앞부분(공백·기호 무시, 긴 키가 먼저 맞는다).
#   scope  point    : 주소로 지도 마커를 만든다
#          citywide : 마커 없이 "서울 어디서나 이용" 안내 카드로 표시한다
#          district : 마커 없이 구 정보 패널(districts.json)에서만 쓴다
#          split    : 교육지원청별 시트의 센터 위치(11곳)로 나눠 각각 point 로 만든다
#   locationAs "hours"  : 위치 칸이 운영시간이므로 주소로 쓰지 않고 hours 필드에 저장한다
#   addressFallback     : 엑셀 위치 칸이 주소 형식이 아닐 때만 쓰는 주소
#   stripFloor          : 지도 검색 질의에서 '4층' 같은 층 정보를 뺀다 (지금은 모든 주소에 적용된다. 저장되는 address 는 원문 그대로)
#   splitPhone          : 분할한 각 행의 전화를 교육지원청별 시트의 특수교육지원센터 전화로 바꾼다
#   incompleteAddress   : 주소가 도로명까지만 있어 좌표가 부정확 → addressIncomplete=true, 검색 질의를 만들지 않고 unlocatable.json 에 '주소 불완전' 기록
OVERRIDES = {
    "서울학습진단성장센터": {"category": "교육지원청", "scope": "split"},
    "서울어린이미래활짝센터": {"category": "특화기관", "scope": "citywide", "locationAs": "hours"},
    "서울대학교어린이병원": {"category": "병원", "scope": "point", "addressFallback": "종로구 대학로 101"},
    "서울시교육청 특수교육지원센터": {"category": "특수교육지원센터", "scope": "split", "splitPhone": True},
    "서울특별시어린이병원": {"category": "병원", "scope": "point", "addressFallback": "서초구 헌릉로 260"},
    "서울시 경계선지능인 평생교육 지원센터": {"category": "특화기관", "scope": "point", "stripFloor": True},
    "서울런 조금 느린 아이": {"category": "특화기관", "scope": "citywide"},
    "서울런": {"category": "특화기관", "scope": "citywide"},
    "드림스타트": {"category": "특화기관", "scope": "district"},
    "우리동네키움센터": {"category": "키움센터", "scope": "citywide"},
    "서울특별시 장애아동·발달장애인지원센터": {"category": "특화기관", "scope": "point", "stripFloor": True},
    "지역아동센터": {"category": "지역아동센터", "scope": "citywide"},
    "서울정문학교": {"category": "특수학교", "scope": "point"},
    "서울서진학교": {"category": "특수학교", "scope": "point"},
    "은평대영학교": {"category": "특수학교", "scope": "point", "incompleteAddress": True},
}
OVERRIDE_REPORT = []      # 행별 적용 결과 (실행 때 출력)
OVERRIDES_MATCHED = set()  # 엑셀에서 실제로 찾은 OVERRIDES 키


def info(msg):
    print(msg)


def warn(msg):
    print("⚠ " + msg)


def norm(value):
    return re.sub(r"[\s·・\.\-_/,()]", "", str(value)).lower()


def clean(value):
    """셀 값을 문자열로. 빈 값은 None. 날짜는 YYYY-MM-DD. '확인 필요' 등 원문은 그대로 둔다."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    text = str(value).replace("\r\n", "\n").replace("\r", "\n").strip()
    return text or None


def find_col(headers, candidates):
    named = [(h, norm(h)) for h in headers]
    for cand in candidates:
        for h, n in named:
            if n == norm(cand):
                return h
    for cand in candidates:
        nc = norm(cand)
        if len(nc) < 2:
            continue
        for h, n in named:
            if nc in n:
                return h
    return None


def map_columns(headers, spec, label, required=()):
    """spec 의 각 필드에 해당하는 실제 컬럼명을 찾는다. 못 찾은 필드는 경고한다."""
    mapping = {}
    for key, cands in spec.items():
        mapping[key] = find_col(headers, cands)
        if mapping[key] is None:
            warn("[%s] '%s' 에 해당하는 컬럼을 찾지 못했습니다. (후보: %s)" % (label, key, ", ".join(cands)))
    missing = [k for k in required if mapping.get(k) is None]
    return mapping, missing


def read_table(ws, hint=None):
    """표머리 행을 찾아 (headers, rows[dict], 표머리 행 번호) 를 돌려준다.
    채워진 칸이 3개 미만인 줄(안내 문구·빈 줄)은 건너뛰므로 구별 시트의 3행 표머리도 자동으로 찾는다."""
    all_rows = [list(r) for r in ws.iter_rows(values_only=True)]
    hdr = None
    for i, row in enumerate(all_rows):
        filled = [clean(c) for c in row if clean(c)]
        if len(filled) < 3:
            continue
        if hint is None or any(norm(hint) in norm(c) for c in filled):
            hdr = i
            break
    if hdr is None:
        return [], [], None
    headers, seen = [], {}
    for j, cell in enumerate(all_rows[hdr]):
        name = clean(cell) or "col%d" % (j + 1)
        seen[name] = seen.get(name, 0) + 1
        headers.append(name if seen[name] == 1 else "%s_%d" % (name, seen[name]))
    rows = []
    for row in all_rows[hdr + 1:]:
        if not any(clean(c) for c in row):
            continue
        rows.append({headers[j]: clean(row[j]) if j < len(row) else None for j in range(len(headers))})
    return headers, rows, hdr + 1


def read_option_columns(ws):
    """드롭다운 옵션 시트: 첫 줄이 항목명, 아래로 값 목록이 이어지는 구조로 읽는다."""
    all_rows = [list(r) for r in ws.iter_rows(values_only=True)]
    hdr = next((i for i, r in enumerate(all_rows) if any(clean(c) for c in r)), None)
    if hdr is None:
        return {}
    options = {}
    for j, cell in enumerate(all_rows[hdr]):
        title = clean(cell)
        if not title:
            continue
        values = []
        for row in all_rows[hdr + 1:]:
            v = clean(row[j]) if j < len(row) else None
            if v and v not in values:
                values.append(v)
        options[title] = values
    return options


def get_sheet(wb, wanted):
    for ws in wb.worksheets:
        if norm(ws.title) == norm(wanted):
            return ws
    return None


def describe_workbook(wb):
    """실행하면 먼저 시트명·컬럼명·행 수를 출력한다. (컬럼명이 다르면 여기서 바로 확인할 수 있다)"""
    info("=" * 60)
    info("엑셀 구조")
    info("=" * 60)
    for ws in wb.worksheets:
        headers, rows, hdr_row = read_table(ws)
        info("■ 시트 '%s'  (엑셀 행 %d × 열 %d)" % (ws.title, ws.max_row, ws.max_column))
        if headers:
            info("   표머리 %d행 · 데이터 %d행" % (hdr_row, len(rows)))
            info("   컬럼: " + " | ".join(headers))
        else:
            info("   (표머리를 찾지 못했습니다)")


def extract_gu(*texts):
    """주소·위치 문자열에서 서울 자치구를 찾는다. 없으면 None. (지어내지 않는다)"""
    for text in texts:
        if text:
            m = GU_RE.search(text)
            if m:
                return m.group(0)
    return None


def looks_like_address(text):
    return bool(text and ADDRESS_RE.search(text))


def classify_scope(location, name):
    """위치 칸을 보고 scope 를 정한다: citywide(서울 전역·온라인) / multi(여러 곳) / point(주소 있음) / district(구까지만)."""
    text = " ".join(t for t in (location, name) if t)
    if MULTI_RE.search(text):
        return "multi"
    if location and CITYWIDE_RE.search(location):
        return "citywide"
    if looks_like_address(location):
        return "point"
    if extract_gu(location):
        return "district"
    # 위치 칸이 비어 있을 때 이름에서 온라인·전역 서비스만 판별한다.
    if not location and CITYWIDE_RE.search(name or ""):
        return "citywide"
    return "unknown"


def guess_category(name, program, text):
    """엑셀에는 분류 컬럼이 없어 이름에서 추정한다. 못 맞추면 '특화기관'으로 두고 note 에 근거를 남기지 않는다."""
    hay = " ".join(t for t in (name, program, text) if t)
    if "특수교육지원센터" in hay:
        return "특수교육지원센터"
    if "교육지원청" in hay:
        return "교육지원청"
    if re.search(r"병원|의원|클리닉|의료원|센터.*(진료|검사)", hay):
        return "병원"
    if "키움" in hay:
        return "키움센터"
    if "지역아동센터" in hay:
        return "지역아동센터"
    if re.search(r"학교\s*$", name or ""):
        return "특수학교"
    return "특화기관"


def find_override(name):
    """이름 앞부분 일치(공백·기호 무시)로 OVERRIDES 를 찾는다.
    긴 키부터 비교하므로 '서울런 조금 느린 아이' 가 '서울런' 보다 먼저 맞는다. 반환: (설정, 키) 또는 (None, None)."""
    n = norm(name)
    for key in sorted(OVERRIDES, key=lambda k: len(norm(k)), reverse=True):
        if n.startswith(norm(key)):
            return OVERRIDES[key], key
    return None, None


def strip_floor(address):
    """지오코딩용으로 층·호 정보를 뺀다. 예) '서울 ○○구 ○○로 12 4층' → '서울 ○○구 ○○로 12'
    '(○○동 4층)' 처럼 괄호 안에 있으면 괄호가 깨지지 않게 남은 여는 괄호도 정리한다."""
    if not address:
        return address
    text = re.sub(r"[\s,]*\(?\s*(?:지하\s*|[Bb])?\d+\s*층(?:\s*\d+\s*호)?\s*\)?", "", address)
    text = re.sub(r"[\s,]*\d+\s*호\b", "", text)
    text = re.sub(r"\s*\([^)]*$", "", text)  # 닫히지 않은 괄호
    return re.sub(r"\s+", " ", text).strip(" ,")


def remove_parens(text):
    """괄호와 그 안의 내용을 뺀다. 닫히지 않은 괄호는 끝까지 뺀다."""
    return re.sub(r"\([^)]*\)?", " ", text or "")


def address_for_search(address):
    """카카오 주소 검색용 검색어. 괄호 안 내용·층·호·건물명을 빼고 '건물번호까지' 만 남긴다.
    건물번호가 없는 주소(예: '성동구 고산자로8길')는 부정확한 좌표가 나올 수 있어 None 을 돌려준다.
    '서울' 이 없으면 앞에 붙여 다른 도시의 같은 구 이름과 섞이지 않게 한다."""
    if not address:
        return None
    text = strip_floor(remove_parens(address))
    matches = list(BUILDING_NO_RE.finditer(text))
    if not matches:
        return None
    text = text[:matches[-1].end()].strip(" ,")
    if "서울" not in text:
        text = "서울 " + text
    return re.sub(r"\s+", " ", text)


def keyword_name(address):
    """키워드 검색용 장소명: 주소 괄호 안의 이름(예: '(서울묵동초)' → '서울묵동초').
    '(태평로1가)' 같은 동 이름이나 '(4층)' 같은 층 표기는 장소명이 아니므로 건너뛴다."""
    for inner in re.findall(r"\(([^)]*)\)", address or ""):
        name = inner.strip()
        if len(name) >= 2 and not re.search(r"(동|가|리|읍|면|층|호)$", name):
            return name
    return None


def make_location_key(address):
    """같은 장소를 묶는 키: 괄호·층·건물명을 뺀 주소를 정규화한 값 ('서울' 접두어도 뺀다). 주소가 없으면 None."""
    if not address:
        return None
    text = address_for_search(address) or strip_floor(remove_parens(address))
    text = re.sub(r"^\s*서울(특별시|시)?\s*", "", text)
    return norm(text) or None


def set_geo_flags(item, address, override):
    """point 행의 지도 검색용 질의를 내부 필드에 기록한다. (저장 전에 finalize 가 꺼내 geocodeQuery 등으로 옮긴다)
    _geo_query   : 주소 검색어 (괄호·층·건물명을 뺀 '건물번호까지'). 건물번호가 없으면 None
    _kw_name     : 키워드 검색용 장소명 (괄호 안 이름). 없으면 None
    _incomplete  : OVERRIDES 에서 '주소 불완전' 으로 표시한 행 → 브라우저에서도 검색하지 않는다
    좌표는 여기서 구하지 않는다. 카카오 정책상 로컬 API 결과(좌표·주소)는 저장할 수 없어, 브라우저가 열릴 때
    카카오 JS SDK(services)로 실시간 조회해 메모리에만 둔다."""
    override = override or {}
    item["_geo_query"] = address_for_search(address)
    item["_kw_name"] = keyword_name(address)
    item["_incomplete"] = bool(override.get("incompleteAddress"))


def make_id(prefix, *parts):
    digest = hashlib.sha1("|".join(str(p or "") for p in parts).encode("utf-8")).hexdigest()[:8]
    return "%s-%s" % (prefix, digest)


def get_cell(row, col):
    return row.get(col) if col else None


def blank_item(item_id, name, category, scope):
    return {
        "id": item_id, "name": name, "category": category,
        "program": None, "description": None, "target": None, "cost": None,
        "howToApply": None, "phone": None, "assessment": None,
        "district": None, "address": None, "lat": None, "lng": None,
        "scope": scope, "source": None, "checkedAt": None, "note": None,
        "connectCard": None, "specialization": None,
        "locationKey": None,       # 같은 주소 기관을 묶는 키 (마커 하나로 합칠 때 사용). point 행만 값이 있다
        "geocodeQuery": None,      # 브라우저 주소 검색용 (괄호·층·건물명을 뺀 '건물번호까지'). 건물번호가 없으면 null
        "keywordQuery": None,      # 브라우저 장소명 검색용 (주소 괄호 안 이름, 예: 서울묵동초). 없으면 null
        "addressIncomplete": False,  # 주소가 불완전해 좌표를 구하지 않는 행 (예: 은평대영학교)
        "geocodeMethod": None,     # 공공데이터 좌표를 쓴 행만 "provided". 그 외는 null (브라우저가 조회하며 저장하지 않는다)
        "hours": None,         # 운영시간 (위치 칸이 운영시간인 행)
        "locationText": None,  # 엑셀 '위치' 칸 원문 (주소가 아닌 안내 문구도 잃지 않도록 보존)
    }


def build_specialization_map(wb):
    """특화 프로그램 시트: 프로그램/운영 기관 이름 → '특화 정도' 원문. 화면 필터(전용/함께 이용/…)에 쓴다."""
    ws = get_sheet(wb, "특화 프로그램")
    if ws is None:
        warn("시트 '특화 프로그램' 이 없어 특화 정도를 채우지 않습니다.")
        return {}
    headers, rows, _ = read_table(ws, "프로그램")
    cols, _ = map_columns(headers, PROGRAM_COLS, "특화 프로그램")
    mapping = {}
    for row in rows:
        degree = get_cell(row, cols["degree"])
        for key_col in ("program", "org"):
            key = get_cell(row, cols[key_col])
            if key and degree:
                mapping[norm(key)] = degree
    return mapping


def match_specialization(spec_map, *names):
    for name in names:
        if not name:
            continue
        n = norm(name)
        if n in spec_map:
            return spec_map[n]
        for key, degree in spec_map.items():
            if len(key) >= 3 and (key in n or n in key):
                return degree
    return None


def read_edu_offices(wb):
    ws = get_sheet(wb, "교육지원청별")
    if ws is None:
        warn("시트 '교육지원청별' 이 없습니다. '11개 교육지원청' 행을 나눌 수 없습니다.")
        return []
    headers, rows, _ = read_table(ws, "교육지원청")
    cols, _ = map_columns(headers, EDU_COLS, "교육지원청별")
    district_col = find_col(headers, ["관할 자치구", "관할자치구", "자치구"])
    offices, skipped = [], []
    for row in rows:
        office = get_cell(row, cols["office"])
        districts = row.get(district_col) if district_col else None
        location = get_cell(row, cols["location"])
        if not office:
            continue
        # '관할 자치구' 나 '센터 위치' 가 비어 있는 줄은 표 아래의 각주·안내 문구라서 센터로 만들지 않는다.
        if not districts or not location:
            skipped.append(office)
            continue
        offices.append({
            "office": office, "phone": get_cell(row, cols["phone"]),
            "location": location, "districts": districts,
        })
    for text in skipped:
        short = text if len(text) <= 40 else text[:40] + "…"
        info("   교육지원청별: 관할 자치구·센터 위치가 비어 있는 줄은 각주로 보고 건너뜀 → %s" % short)
    return offices


def build_from_guide(wb, spec_map, offices):
    """'기관 안내' 시트 → 기관 목록. '여러 곳' 행은 교육지원청별 센터 위치로 나눈다."""
    ws = get_sheet(wb, "기관 안내")
    if ws is None:
        warn("시트 '기관 안내' 를 찾지 못했습니다. 시트명을 확인하세요.")
        return []
    headers, rows, _ = read_table(ws, "기관")
    cols, missing = map_columns(headers, GUIDE_COLS, "기관 안내", required=("name",))
    if missing:
        warn("기관·사업명 컬럼을 찾지 못해 '기관 안내' 를 건너뜁니다.")
        return []

    items = []
    for idx, row in enumerate(rows, start=1):
        name = get_cell(row, cols["name"])
        if not name:
            continue
        location = get_cell(row, cols["location"])
        override, key = find_override(name)

        if override:
            OVERRIDES_MATCHED.add(key)
            category, scope = override["category"], override["scope"]
        else:
            # OVERRIDES 에 없는 새 행: 기존 추정 로직으로 처리하고 경고한다.
            scope = classify_scope(location, name)
            scope = "split" if scope == "multi" else scope
            category = guess_category(name, get_cell(row, cols["program"]), None)
            warn("OVERRIDES 에 없는 새 행 '%s' → 추정값 사용(category=%s, scope=%s). 맞지 않으면 OVERRIDES 에 추가하세요." % (name, category, scope))

        base = blank_item(make_id("guide", idx, name), name, category, scope)
        for field in ("program", "description", "target", "cost", "howToApply", "phone",
                      "assessment", "source", "checkedAt", "note"):
            base[field] = get_cell(row, cols[field])
        base["connectCard"] = get_cell(row, cols["connectCard"])
        base["specialization"] = match_specialization(spec_map, name, base["program"])
        base["_location"] = location  # 구 추출용 (저장 전에 정리한다)
        base["_override"] = override

        if scope == "split":
            items.extend(split_by_office(base, idx, override, offices))
        else:
            items.append(apply_location(base, location, override))
        OVERRIDE_REPORT.append("%-28s → %s / %s%s" % (name[:28], category, scope, "" if override else "  (추정)"))
    return items


def apply_location(item, location, override):
    """위치 칸을 scope 에 맞게 address / hours / locationText 로 나눠 담는다."""
    override = override or {}
    scope = item["scope"]
    item["locationText"] = location  # 원문은 항상 보존한다
    if override.get("locationAs") == "hours":
        item["hours"] = location  # 운영시간이므로 주소로 쓰지 않는다
        return item
    if scope == "point":
        # '주소 불완전' 으로 표시한 행은 건물번호가 없어도 엑셀 원문을 address 로 그대로 둔다. (좌표만 만들지 않는다)
        keep_raw = override.get("incompleteAddress") and location
        address = location if (keep_raw or looks_like_address(location)) else None
        if not address and override.get("addressFallback"):
            address = override["addressFallback"]
        item["address"] = address
        set_geo_flags(item, address, override)
    return item


def split_by_office(base, idx, override, offices):
    """'11곳 분할' 행: 교육지원청별 시트의 센터 위치마다 point 행을 하나씩 만든다. (각주 줄은 read_edu_offices 가 이미 뺐다)
    센터 위치가 주소 형식이 아니면 주소 없이 만들고 unlocatable.json 에 남긴다. (구는 관할 자치구 칸이 아니라 위치에서만 추출)
    학습진단성장센터와 특수교육지원센터는 같은 주소를 쓰므로 locationKey 가 같아진다. (finalize 에서 채운다)"""
    if not offices:
        warn("'%s' 을(를) 나눌 교육지원청별 시트 데이터가 없어 citywide 로 남깁니다." % base["name"])
        base["scope"] = "citywide"
        return [base]
    out = []
    for office in offices:
        item = dict(base)
        item["id"] = make_id("edu", idx, office["office"])
        label = office["office"]
        item["name"] = "%s · %s" % (label, base["name"])
        item["scope"] = "point"
        if override.get("splitPhone") and office["phone"]:
            item["phone"] = office["phone"]
        location = office["location"]
        item["locationText"] = location
        item["address"] = location if looks_like_address(location) else None
        item["_location"] = location
        set_geo_flags(item, item["address"], override)
        out.append(item)
    return out


def read_csv_file(path):
    """CSV 를 UTF-8(BOM 포함) → CP949 → EUC-KR 순서로 읽어 (headers, rows, 인코딩) 을 돌려준다."""
    last_err = None
    for enc in ("utf-8-sig", "cp949", "euc-kr"):
        try:
            with open(path, "r", encoding=enc, newline="") as fh:
                reader = csv.DictReader(fh)
                rows = [{k.strip(): clean(v) for k, v in row.items() if k} for row in reader]
                return [h.strip() for h in (reader.fieldnames or [])], rows, enc
        except (UnicodeDecodeError, csv.Error) as err:
            last_err = err
    raise RuntimeError("CSV 인코딩을 알 수 없습니다: %s (%s)" % (path.name, last_err))


def in_seoul_bbox(lat, lng):
    return SEOUL_BBOX[0] <= lat <= SEOUL_BBOX[1] and SEOUL_BBOX[2] <= lng <= SEOUL_BBOX[3]


def to_float(value):
    try:
        return float(str(value).strip())
    except (TypeError, ValueError):
        return None


def build_from_csv(source):
    """지역아동센터·키움센터 CSV → 기관 목록. 파일이 없으면 경고만 하고 빈 목록을 돌려준다.
    서울 행만 사용한다. 공공데이터의 위도·경도가 서울 범위 안이면 그 값만 lat/lng 로 쓰고(geocodeMethod="provided"),
    없으면 좌표 없이 두며 지도 페이지가 geocodeQuery/keywordQuery 로 실시간 조회한다."""
    files = sorted({Path(p) for pattern in source["patterns"] for p in glob.glob(str(RAW_DIR / pattern))})
    category = source["category"]
    if not files:
        warn("%s CSV 를 찾지 못해 건너뜁니다. (data/raw/ 에 %s 파일을 넣고 다시 실행하세요)" % (category, " 또는 ".join(source["patterns"])))
        return []

    items = []
    for path in files:
        headers, rows, enc = read_csv_file(path)
        info("")
        info("■ CSV '%s' (%s, 행 %d)" % (path.name, enc, len(rows)))
        info("   컬럼: " + " | ".join(headers))
        cols, missing = map_columns(headers, source["columns"], path.name, required=("name", "address"))
        if missing:
            warn("필수 컬럼(%s)을 찾지 못해 이 파일을 건너뜁니다. 위 컬럼 목록을 알려 주세요." % ", ".join(missing))
            continue
        info("   매핑: " + ", ".join("%s=%s" % (k, v) for k, v in cols.items() if v))

        used = skipped = 0
        for i, row in enumerate(rows, start=1):
            name, address = get_cell(row, cols["name"]), get_cell(row, cols["address"])
            sido, gu_col = get_cell(row, cols["sido"]), get_cell(row, cols["gu"])
            if not name or not address:
                skipped += 1
                continue
            if "서울" not in (sido or address):
                skipped += 1
                continue
            item = blank_item(make_id("csv", category, name, address), name, category, "point")
            item["address"] = address
            item["phone"] = get_cell(row, cols["phone"])
            item["district"] = extract_gu(gu_col, address)
            item["source"] = "공공데이터포털(data.go.kr) " + path.name
            lat, lng = to_float(get_cell(row, cols["lat"])), to_float(get_cell(row, cols["lng"]))
            if lat is not None and lng is not None and in_seoul_bbox(lat, lng):
                item["lat"], item["lng"] = lat, lng
            item["_location"] = address
            set_geo_flags(item, address, None)  # 지도 검색 질의 (CSV 도 같은 규칙)
            items.append(item)
            used += 1
        info("   사용 %d건 · 제외 %d건(서울 아님/이름·주소 없음)" % (used, skipped))
    return items


def build_districts(wb):
    """구별 시트(표머리 3행) → districts.json. 25개 자치구가 모두 있는지 확인한다."""
    ws = get_sheet(wb, "구별")
    if ws is None:
        warn("시트 '구별' 을 찾지 못했습니다. districts.json 은 빈 목록이 됩니다.")
        return []
    headers, rows, hdr_row = read_table(ws, "자치구")
    cols, _ = map_columns(headers, DISTRICT_COLS, "구별")
    info("")
    info("■ 구별 시트: 표머리 %s행, 데이터 %d행" % (hdr_row, len(rows)))
    out = []
    for row in rows:
        gu = get_cell(row, cols["district"])
        if not gu:
            continue
        out.append({key: get_cell(row, col) for key, col in cols.items()})
    found = {d["district"] for d in out}
    absent = [g for g in SEOUL_GU if g not in found]
    if absent:
        warn("구별 시트에 없는 자치구 %d곳: %s" % (len(absent), ", ".join(absent)))
    return out


def finalize(items):
    """자치구·locationKey·브라우저용 검색 질의를 채우고 내부 필드를 정리한다.
    좌표는 구하지 않는다. (공공데이터 CSV 에 위도·경도가 있는 행만 lat/lng 를 가지며 geocodeMethod="provided")
    반환: 지도에서 위치를 찾기 어려운 행 목록(주소 없음 / 주소 불완전 / 질의 없음) — 참고용 점검 파일이다."""
    unlocatable = []
    for item in items:
        location = item.pop("_location", None)
        geo_query = item.pop("_geo_query", None)
        kw_name = item.pop("_kw_name", None)
        incomplete = item.pop("_incomplete", False)
        item.pop("_override", None)

        # citywide·district 행은 지도 마커를 만들지 않는다.
        if item["scope"] in ("citywide", "district"):
            item["lat"] = item["lng"] = None
            if item["scope"] == "district":
                item["address"] = None
            continue

        if not item["district"]:
            item["district"] = extract_gu(item["address"], location)
        item["locationKey"] = make_location_key(item["address"])  # 같은 주소 기관을 묶는 키
        item["addressIncomplete"] = bool(incomplete)

        # 공공데이터 좌표(CSV 위도·경도)는 그대로 쓴다. 그 외 좌표는 만들지 않는다.
        if item["lat"] is not None:
            item["geocodeMethod"] = "provided"
            continue

        # 브라우저가 열릴 때 services 로 조회할 질의. 불완전로 표시한 행은 질의를 비워 검색하지 않게 한다.
        if not incomplete:
            item["geocodeQuery"] = geo_query
            item["keywordQuery"] = kw_name

        if not item["address"]:
            unlocatable.append(fail_entry(item, "주소 없음"))
        elif incomplete:
            unlocatable.append(fail_entry(item, "주소 불완전"))
        elif not geo_query and not kw_name:
            unlocatable.append(fail_entry(item, "검색 질의 없음(건물번호·장소명 모두 없음)"))
    return unlocatable


def fail_entry(item, reason):
    return {"id": item["id"], "name": item["name"], "address": item["address"], "reason": reason}


def report_merged_places(items):
    """주소(locationKey)가 같은 기관 묶음을 보여 준다. 지도에서는 이 묶음이 마커 하나가 된다."""
    groups = {}
    for item in items:
        if item["scope"] == "point" and item["locationKey"]:
            groups.setdefault(item["locationKey"], []).append(item)
    merged = {k: v for k, v in groups.items() if len(v) > 1}
    info("")
    info("=" * 60)
    info("같은 장소 묶음 (locationKey)")
    info("=" * 60)
    info("point 기관 %d건 → 서로 다른 장소 %d곳 (마커 %d개). 둘 이상이 모인 장소 %d곳" % (
        sum(len(v) for v in groups.values()), len(groups), len(groups), len(merged)))
    for key, group in sorted(merged.items(), key=lambda kv: kv[1][0]["name"])[:12]:
        info("   %s ← %d건: %s" % (group[0]["address"] or key, len(group), " / ".join(g["name"] for g in group)))
    if len(merged) > 12:
        info("   … 외 %d곳" % (len(merged) - 12))


def report_overrides(items):
    """OVERRIDES 적용 결과를 행별로 보여 주고, 엑셀에서 찾지 못한 키를 알린다."""
    info("")
    info("=" * 60)
    info("OVERRIDES 적용 (기관 안내 시트 행별)")
    info("=" * 60)
    for line in OVERRIDE_REPORT:
        info("  " + line)
    unmatched = [k for k in OVERRIDES if k not in OVERRIDES_MATCHED]
    if unmatched:
        warn("OVERRIDES 에 있지만 엑셀 '기관 안내' 에서 찾지 못한 키 %d개: %s" % (len(unmatched), ", ".join(unmatched)))
        info("   → 엑셀의 기관·사업명이 다르게 적혀 있을 수 있습니다. 위 '엑셀 구조' 출력과 비교해 키를 맞춰 주세요.")
    districts_rows = [i["name"] for i in items if i["scope"] == "district"]
    if districts_rows:
        info("  district(마커 없음, 구 정보 패널 전용): " + ", ".join(districts_rows))


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def summarize(items, unlocatable):
    by_scope, by_cat = {}, {}
    for item in items:
        by_scope[item["scope"]] = by_scope.get(item["scope"], 0) + 1
        by_cat[item["category"]] = by_cat.get(item["category"], 0) + 1
    provided = sum(1 for i in items if i["lat"] is not None)
    with_query = sum(1 for i in items if i["scope"] == "point" and i["lat"] is None and (i["geocodeQuery"] or i["keywordQuery"]))
    info("")
    info("=" * 60)
    info("결과")
    info("=" * 60)
    info("기관 %d건 · 공공데이터 좌표 %d건 · 브라우저 조회용 질의가 있는 point %d건" % (len(items), provided, with_query))
    info("scope 별: " + ", ".join("%s %d" % kv for kv in sorted(by_scope.items())))
    info("분류별 : " + ", ".join("%s %d" % kv for kv in sorted(by_cat.items())))
    unknown = [i["name"] for i in items if i["scope"] == "unknown"]
    if unknown:
        warn("위치 칸을 해석하지 못한 행 %d건(scope=unknown, 지도에는 표시되지 않음): %s" % (len(unknown), ", ".join(unknown)))
    unknown_cat = sorted({i["category"] for i in items} - set(CATEGORIES))
    if unknown_cat:
        warn("CATEGORIES 에 없는 분류 값: " + ", ".join(unknown_cat))
    info("좌표는 만들지 않았습니다. (카카오 정책상 로컬 API 결과는 저장 불가 → 지도 페이지가 열릴 때 JS SDK 로 실시간 조회)")
    if unlocatable:
        warn("지도에서 위치를 찾을 수 없는 기관 %d건 → data/raw/unlocatable.json (참고용)" % len(unlocatable))
        for f in unlocatable:
            info("   - %s | %s | %s" % (f["name"], f["address"] or "(주소 없음)", f["reason"]))


def main():
    parser = argparse.ArgumentParser(description="기관 엑셀·CSV → data/institutions.json 변환 (좌표는 만들지 않는다. API 키도 쓰지 않는다)")
    parser.add_argument("--xlsx", default=str(RAW_DIR / DEFAULT_XLSX), help="엑셀 파일 경로")
    args = parser.parse_args()

    try:
        import openpyxl
    except ImportError:
        sys.exit("openpyxl 이 필요합니다.  pip install -r scripts/requirements.txt")

    xlsx = Path(args.xlsx)
    if not xlsx.exists():
        sys.exit("엑셀 파일을 찾지 못했습니다: %s\n  → data/raw/ 폴더에 '%s' 를 넣어 주세요." % (xlsx, DEFAULT_XLSX))

    wb = openpyxl.load_workbook(xlsx, data_only=True)
    describe_workbook(wb)

    spec_map = build_specialization_map(wb)
    offices = read_edu_offices(wb)
    info("")
    info("교육지원청별 센터 %d곳 · 특화 정도 이름 키 %d개 (특화 프로그램 시트의 '프로그램'·'운영 기관' 이름을 각각 키로 등록한 수)" % (len(offices), len(spec_map)))

    items = build_from_guide(wb, spec_map, offices)
    for source in CSV_SOURCES:
        items.extend(build_from_csv(source))

    districts = build_districts(wb)
    options_ws = get_sheet(wb, "드롭다운 옵션")
    options = read_option_columns(options_ws) if options_ws else {}
    if not options:
        warn("시트 '드롭다운 옵션' 을 읽지 못했습니다. filter-options.json 은 비어 있게 됩니다.")

    unlocatable = finalize(items)

    write_json(OUT_DIR / "institutions.json", items)
    write_json(OUT_DIR / "districts.json", districts)
    write_json(OUT_DIR / "filter-options.json", options)
    write_json(UNLOCATABLE_PATH, unlocatable)
    report_overrides(items)
    report_merged_places(items)
    summarize(items, unlocatable)
    info("")
    info("저장: data/institutions.json · data/districts.json · data/filter-options.json")


if __name__ == "__main__":
    main()
