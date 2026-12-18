#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
지원 제도 실데이터 변환 스크립트 (공공데이터포털 · 한국사회보장정보원 복지서비스 API 2개)

입력  공공데이터포털 API  ① 중앙부처복지서비스  ② 지자체복지서비스(서울만)   목록조회 → 상세조회
      키: 환경변수 또는 .env 의 DATA_GO_KR_KEY (Decoding 키).  키는 화면·로그·파일에 출력·저장하지 않는다.
출력  data/supports.json              지원 제도 목록(배열) - 커밋 대상
      data/raw/supports-cache.json    상세조회 캐시 - 커밋 제외(data/raw/*). 중앙부처 API 는 하루 100회 한도라 반드시 캐시한다.

대상  아동(생애주기) + 분야 교육·보육·보호·돌봄·생활지원 만.  지자체는 서울(서울특별시)만.
규칙  - 원문은 그대로 보존한다. 비어 있는 값은 null. 없는 값을 지어내지 않는다.
      - url 은 응답의 복지로 상세 링크(servDtlLink)만 쓴다. 직접 만들지 않는다.
      - category(돌봄|학습|바우처·현금|상담)는 아래 classify() 규칙으로만 정한다. 규칙에 안 맞으면 제외하고 건수를 알린다.

사용
  python scripts/build-supports.py --probe      # 목록 1쪽 + 상세 1건만 불러 응답 필드명·건수를 출력(중앙부처 호출 2회). 먼저 이것부터.
  python scripts/build-supports.py              # 전체 실행(캐시가 있으면 이어서)
  python scripts/build-supports.py --refresh    # 캐시를 무시하고 다시 조회
  python scripts/build-supports.py --central-limit 90   # 중앙부처 하루 호출 상한(기본 95)

주의: 요청 경로·파라미터·코드값은 활용가이드/코드표 기준으로 SPEC 블록에 모아 두었다. 첫 실행(--probe)의 출력과 다르면 SPEC 만 고친다.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent  # edu-bridge-web/
RAW_DIR = BASE / "data" / "raw"
OUT_PATH = BASE / "data" / "supports.json"
CACHE_PATH = RAW_DIR / "supports-cache.json"

# ───────────── SPEC: API 명세(활용가이드·코드표 기준). 응답과 다르면 여기만 고친다. ─────────────
HOST = "http://apis.data.go.kr/B554287"
APIS = {
    "central": {
        "label": "한국사회보장정보원 중앙부처복지서비스",
        "list_url": HOST + "/NationalWelfareInformationsV001/NationalWelfarelistV001",
        "detail_url": HOST + "/NationalWelfareInformationsV001/NationalWelfaredetailedV001",
        "list_fixed": {"callTp": "L", "srchKeyCode": "003"},
        "detail_fixed": {"callTp": "D"},
        "level": "중앙",
    },
    "local": {
        "label": "한국사회보장정보원 지자체복지서비스",
        "list_url": HOST + "/LocalGovernmentWelfareInformations/LcgvWelfarelist",
        "detail_url": HOST + "/LocalGovernmentWelfareInformations/LcgvWelfaredetailed",
        "list_fixed": {"srchKeyCode": "003", "ctpvNm": "서울특별시"},
        "detail_fixed": {},
        "level": None,  # 서울시 / 자치구 는 응답의 sggNm 으로 정한다
    },
}
LIFE_CHILD = "002"                          # 생애주기 코드: 아동
LIFE_YOUTH = "003"                          # 생애주기 코드: 청소년 (코드표 기준. 비교 출력의 건수 증가로 확인한다)
LIFE_ARRAY = LIFE_CHILD + "," + LIFE_YOUTH  # 실제 조회는 아동 + 청소년
# 응답 필드 → supports.json 항목. 앞에 있는 필드부터 보고, 상세조회에 없으면 목록 응답에서 찾는다. (--probe 로 확인한 필드명)
FIELD_MAP = {
    "central": {
        "target": ["tgtrDtlCn"], "content": ["alwServCn"], "howToApply": ["applmetList"],
        "contact": ["inqplCtadrList", "rprsCtadr"], "url": ["servDtlLink"],
    },
    "local": {
        "target": ["sprtTrgtCn"], "content": ["alwServCn"], "howToApply": ["aplyMtdCn"],
        "contact": ["inqplCtadrList"], "url": ["servDtlLink"],
    },
}
THEMES = ["030", "090", "100", "120"]       # 관심주제: 생활지원 / 보육 / 교육 / 보호·돌봄 (쉼표로 한 번에 요청)
THEME_NAMES = {"030": "생활지원", "090": "보육", "100": "교육", "120": "보호·돌봄"}
PAGE_SIZE = 100
SEOUL_GU = [
    "종로구", "중구", "용산구", "성동구", "광진구", "동대문구", "중랑구", "성북구", "강북구",
    "도봉구", "노원구", "은평구", "서대문구", "마포구", "양천구", "강서구", "구로구", "금천구",
    "영등포구", "동작구", "관악구", "서초구", "강남구", "송파구", "강동구",
]
# ─────────────────────────────────────────────────────────────────────────────────────────

KEY_VALUE = ""  # 키는 메모리에만 둔다. 어떤 출력에도 쓰지 않는다.


class ApiError(Exception):
    pass


class QuotaExceeded(ApiError):
    pass


def info(msg):
    print(msg)


def warn(msg):
    print("[경고] " + msg)


def mask(text):
    text = str(text)
    if KEY_VALUE:
        text = text.replace(KEY_VALUE, "***").replace(urllib.parse.quote(KEY_VALUE, safe=""), "***")
    return text


def load_key():
    """DATA_GO_KR_KEY 를 환경변수 → edu-bridge-web/.env → 저장소 루트 .env 순서로 찾는다. (값은 출력하지 않는다)"""
    key = os.environ.get("DATA_GO_KR_KEY", "").strip()
    if not key:
        for path in (BASE / ".env", BASE.parent / ".env"):
            if not path.is_file():
                continue
            for line in path.read_text(encoding="utf-8-sig").splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                name, value = line.split("=", 1)
                if name.strip() == "DATA_GO_KR_KEY":
                    key = value.strip().strip('"').strip("'")
                    break
            if key:
                break
    if "%" in key:  # Encoding 키가 들어왔다면 되돌린다. (요청할 때 한 번만 인코딩한다)
        key = urllib.parse.unquote(key)
    return key


def request_xml(url, params):
    """GET 요청 후 XML 루트를 돌려준다. 키는 여기서만 붙이고, 오류 메시지에서는 가린다."""
    query = dict(params)
    query["serviceKey"] = KEY_VALUE
    full = url + "?" + urllib.parse.urlencode(query, quote_via=urllib.parse.quote)
    last = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(full, headers={"User-Agent": "edu-bridge-build"}), timeout=30) as res:
                body = res.read()
            break
        except urllib.error.HTTPError as err:
            last = "HTTP %s" % err.code
            if err.code in (429, 500, 502, 503, 504) and attempt < 2:
                time.sleep(2 * (attempt + 1))
                continue
            raise ApiError("%s (%s)" % (last, url.rsplit("/", 1)[-1]))
        except (urllib.error.URLError, TimeoutError) as err:
            last = mask(err)
            if attempt < 2:
                time.sleep(2 * (attempt + 1))
                continue
            raise ApiError("연결 실패: %s" % last)
    try:
        root = ET.fromstring(body)
    except ET.ParseError:
        raise ApiError("XML 이 아닌 응답입니다. 앞부분: %s" % mask(body[:120].decode("utf-8", "replace")))
    # 포털 공통 오류 형식: <OpenAPI_ServiceResponse><cmmMsgHeader><returnReasonCode>22</returnReasonCode> ...
    code = (root.findtext(".//returnReasonCode") or "").strip()
    if code and code not in ("00", "0"):
        msg = (root.findtext(".//returnAuthMsg") or root.findtext(".//errMsg") or "").strip()
        if code == "22":
            raise QuotaExceeded("일일 호출 한도 초과(22). 내일 다시 실행하면 캐시에서 이어서 합니다.")
        raise ApiError("API 오류 %s %s" % (code, mask(msg)))
    result = (root.findtext(".//resultCode") or "").strip()
    if result and result not in ("0", "00", "0000"):
        raise ApiError("API 결과 코드 %s %s" % (result, mask(root.findtext(".//resultMessage") or "")))
    return root


def text_of(node, tag):
    value = node.findtext(tag)
    if value is None:
        return None
    value = value.strip()
    return value or None


def fields_of(node):
    """XML 한 항목의 하위 태그를 {태그: 텍스트}로 바꾼다. 값이 비면 None."""
    out = {}
    for child in list(node):
        out[child.tag] = (child.text or "").strip() or None
    return out


def list_items(root):
    """목록 응답에서 항목(servList 등)과 전체 건수를 꺼낸다."""
    total = root.findtext(".//totalCount")
    items = root.findall(".//servList")
    if not items:
        body = root.find(".//body")
        items = [n for n in (body.findall("./items/item") if body is not None else [])]
    return items, int(total) if total and total.strip().isdigit() else None


def fetch_list(api_key, spec, theme_list, max_pages, quota):
    """목록조회. 아동 생애주기 + 관심주제로 좁혀 모든 쪽을 읽는다."""
    out = []
    page = 1
    total = None
    while page <= max_pages:
        params = dict(spec["list_fixed"])
        params.update({"pageNo": page, "numOfRows": PAGE_SIZE, "lifeArray": LIFE_ARRAY, "intrsThemaArray": ",".join(theme_list)})
        quota.use()
        root = request_xml(spec["list_url"], params)
        items, count = list_items(root)
        if total is None:
            total = count
            info("  [%s] 목록 전체 건수 %s" % (api_key, total if total is not None else "(응답에 없음)"))
        out.extend(fields_of(n) for n in items)
        if not items or (total is not None and len(out) >= total):
            break
        page += 1
    return out, total


class Quota:
    """중앙부처 API 하루 호출 한도(100회)를 넘지 않게 센다. 한도에 닿으면 멈추고 캐시로 이어 간다."""

    def __init__(self, limit):
        self.limit = limit
        self.used = 0

    def use(self):
        if self.used >= self.limit:
            raise QuotaExceeded("중앙부처 호출 상한 %d회에 도달했습니다. 캐시를 저장하고 멈춥니다. 내일 다시 실행하세요." % self.limit)
        self.used += 1


def load_cache(refresh):
    if refresh or not CACHE_PATH.is_file():
        return {"central": {}, "local": {}}
    try:
        data = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        data.setdefault("central", {})
        data.setdefault("local", {})
        return data
    except (OSError, json.JSONDecodeError):
        warn("캐시 파일을 읽지 못해 새로 시작합니다.")
        return {"central": {}, "local": {}}


def save_cache(cache):
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")


def flatten_detail(root):
    """상세조회 XML 을 {태그: 텍스트}로 편다. 하위 항목이 있는 태그(신청방법 목록 등)는 글자만 ' | ' 로 이어 붙인다. 원문은 바꾸지 않는다."""
    node = root.find(".//wantedDtl")
    if node is None:
        node = root.find(".//body")
    if node is None:
        node = root
    out = {}
    for child in list(node):
        if len(list(child)):
            parts = []
            for leaf in child.iter():
                if leaf is child or len(list(leaf)):
                    continue
                value = (leaf.text or "").strip()
                if value:
                    parts.append(value)
            out[child.tag] = " | ".join(parts) or None
        else:
            out[child.tag] = (child.text or "").strip() or None
    return out


def fetch_detail(api_key, spec, serv_id, quota):
    quota[api_key].use()
    params = dict(spec["detail_fixed"])
    params["servId"] = serv_id
    return flatten_detail(request_xml(spec["detail_url"], params))


def first(d, names):
    for name in names:
        value = d.get(name)
        if value:
            return value
    return None


ALLOWED_THEMES = ("교육", "보육", "보호", "돌봄", "생활지원")
CASH_WORDS = ("바우처", "급여", "수당", "지원금", "이용권", "장학금", "양육비", "교육비", "지원비")


def classify(name, themes_text):
    """분야 규칙 (추정 아님, 아래 순서로만 정한다). 맞는 규칙이 없으면 None → 제외하고 건수를 알린다.
    1) 이름에 '상담' → 상담  2) 이름에 바우처·급여·수당 등 → 바우처·현금  3) 보육·보호·돌봄 → 돌봄  4) 교육 → 학습  5) 생활지원 → 바우처·현금"""
    name = name or ""
    themes_text = themes_text or ""
    if "상담" in name:
        return "상담"
    if any(w in name for w in CASH_WORDS):
        return "바우처·현금"
    if any(w in themes_text for w in ("보육", "보호", "돌봄")):
        return "돌봄"
    if "교육" in themes_text:
        return "학습"
    if "생활지원" in themes_text:
        return "바우처·현금"
    return None


def theme_text(list_item):
    return first(list_item, ["intrsThemaNmArray", "intrsThemaArray"]) or ""


def make_link(url):
    return url if isinstance(url, str) and re.match(r"^https?://", url) else None


def normalize(api_key, spec, list_item, detail, today):
    serv_id = list_item.get("servId")
    name = list_item.get("servNm")
    d = detail or {}
    category = classify(name, theme_text(list_item))
    if category is None:
        return None
    fm = FIELD_MAP[api_key]

    def pick(key):
        return first(d, fm[key]) or first(list_item, fm[key])

    district = None
    level = spec["level"]  # 중앙부처: "중앙" (지역 없음)
    if api_key == "local":
        gu = first(d, ["sggNm"]) or list_item.get("sggNm")
        if gu:
            level, district = "자치구", gu   # district = sggNm
        else:
            level = "서울시"                  # sggNm 이 비면 서울시 전체 제도
    owner = first(list_item, ["jurMnofNm", "ctpvNm"]) or first(d, ["jurMnofNm", "ctpvNm"])
    dept = first(list_item, ["jurOrgNm", "bizChrDeptNm"]) or first(d, ["bizChrDeptNm"])
    source = "복지로(한국사회보장정보원 %s)" % ("중앙부처복지서비스" if api_key == "central" else "지자체복지서비스")
    if owner or dept:
        source += " · " + " ".join(x for x in (owner, dept) if x)
    content = pick("content")
    # 목록용 한 줄 요약: API 의 servDgst 를 그대로 쓰고, 없으면 content 앞 60자. (내용을 지어내지 않는다)
    summary = list_item.get("servDgst") or d.get("servDgst")
    if not summary and content:
        flat = re.sub(r"\s+", " ", content).strip()
        summary = flat[:60] + ("…" if len(flat) > 60 else "")
    return {
        "id": "%s-%s" % ("central" if api_key == "central" else "local", serv_id),
        "name": name,
        "level": level,
        "district": district,
        "category": category,
        "summary": summary or None,
        "target": pick("target"),
        "content": content,
        "howToApply": pick("howToApply"),
        "contact": pick("contact"),
        "url": make_link(pick("url")),
        "source": source,
        "fetchedAt": today,
    }


def print_fields(label, record):
    """첫 실행 확인용: 응답 필드명만 출력한다. 값은 길이가 있는지만 보여 준다 (본문·키는 출력하지 않는다)."""
    info("  %s 필드(%d개): %s" % (label, len(record), ", ".join("%s%s" % (k, "" if v else "(빔)") for k, v in record.items())))


def probe(quota):
    """--probe: API 마다 목록 1쪽(10건)과 상세 1건만 불러 응답 필드명과 건수를 출력한다."""
    for api_key, spec in APIS.items():
        info("== %s ==" % spec["label"])
        params = dict(spec["list_fixed"])
        params.update({"pageNo": 1, "numOfRows": 10, "lifeArray": LIFE_ARRAY, "intrsThemaArray": ",".join(THEMES)})
        quota[api_key].use()
        root = request_xml(spec["list_url"], params)
        items, total = list_items(root)
        info("  목록 전체 건수: %s · 이번 쪽 항목 수: %d" % (total if total is not None else "(응답에 없음)", len(items)))
        if not items:
            info("  항목이 없습니다. SPEC 의 목록 경로·파라미터·코드값을 확인하세요.")
            continue
        first_item = fields_of(items[0])
        print_fields("목록", first_item)
        sid = first_item.get("servId")
        if sid:
            detail = fetch_detail(api_key, spec, sid, quota)
            print_fields("상세", detail)


def main():
    global KEY_VALUE
    ap = argparse.ArgumentParser(description="공공데이터포털 복지서비스 API → data/supports.json")
    ap.add_argument("--probe", action="store_true", help="목록 1쪽과 상세 1건만 불러 응답 필드명·건수 출력")
    ap.add_argument("--refresh", action="store_true", help="캐시를 무시하고 다시 조회")
    ap.add_argument("--central-limit", type=int, default=95, help="중앙부처 하루 호출 상한(기본 95)")
    args = ap.parse_args()

    KEY_VALUE = load_key()
    if not KEY_VALUE:
        print("DATA_GO_KR_KEY 를 찾지 못했습니다. edu-bridge-web/.env 에 DATA_GO_KR_KEY=(Decoding 키) 를 넣거나 환경변수로 지정하세요.")
        return 2

    quota = {"central": Quota(args.central_limit), "local": Quota(10 ** 6)}
    cache = load_cache(args.refresh)
    today = date.today().isoformat()

    try:
        if args.probe:
            probe(quota)
            return 0
        return run(quota, cache, today)
    except QuotaExceeded as err:
        warn(str(err))
        save_cache(cache)
        return 1
    except ApiError as err:
        print("[오류] " + mask(err))
        save_cache(cache)
        return 1


def count_total(api_key, spec, life, quota):
    """목록 1건만 요청해 전체 건수(totalCount)만 얻는다."""
    params = dict(spec["list_fixed"])
    params.update({"pageNo": 1, "numOfRows": 1, "lifeArray": life, "intrsThemaArray": ",".join(THEMES)})
    quota[api_key].use()
    _, total = list_items(request_xml(spec["list_url"], params))
    return total


def compare_life(quota):
    """생애주기 조건별 목록 건수 비교: 아동만 vs 아동+청소년 (서울 지자체 건수가 적어 청소년을 함께 받는다)."""
    info("== 생애주기별 목록 건수 비교 ==")
    for api_key, spec in APIS.items():
        child = count_total(api_key, spec, LIFE_CHILD, quota)
        both = count_total(api_key, spec, LIFE_ARRAY, quota)
        diff = (both - child) if isinstance(both, int) and isinstance(child, int) else "?"
        info("  [%s] 아동만 %s건 → 아동+청소년 %s건 (청소년 추가 %s건)" % (api_key, child, both, diff))
        if isinstance(diff, int) and diff == 0:
            info("    ※ 건수가 같습니다. 청소년 코드(%s)나 쉼표 구분이 맞는지 확인하세요." % LIFE_YOUTH)


def run(quota, cache, today):
    results = []
    excluded = {"category": 0, "region": 0}
    first_report = not CACHE_PATH.is_file()
    compare_life(quota)

    for api_key, spec in APIS.items():
        info("== %s ==" % spec["label"])
        items, total = fetch_list(api_key, spec, THEMES, 50, quota[api_key])
        info("  목록 %d건 (전체 %s건)" % (len(items), total if total is not None else "?"))
        if items and first_report:
            print_fields("목록", items[0])

        used_cache = 0
        for n, item in enumerate(items, 1):
            sid = item.get("servId")
            if not sid:
                continue
            if api_key == "local":
                ctpv = item.get("ctpvNm")
                if ctpv and ctpv != "서울특별시":
                    excluded["region"] += 1
                    continue
            bucket = cache[api_key]
            if sid in bucket:
                detail = bucket[sid]
                used_cache += 1
            else:
                detail = fetch_detail(api_key, spec, sid, quota)
                bucket[sid] = detail
                if n % 10 == 0:
                    save_cache(cache)  # 한도에 닿아도 지금까지 받은 상세는 남도록 자주 저장한다
            record = normalize(api_key, spec, item, detail, today)
            if record is None:
                excluded["category"] += 1
                continue
            results.append(record)
        info("  상세조회 캐시 사용 %d건 · 새로 조회 %d건" % (used_cache, len(items) - used_cache))

    save_cache(cache)

    seen = set()
    unique = []
    for r in results:
        if r["id"] in seen:
            continue
        seen.add(r["id"])
        unique.append(r)

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(unique, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    by_level = {}
    by_cat = {}
    for r in unique:
        by_level[r["level"]] = by_level.get(r["level"], 0) + 1
        by_cat[r["category"]] = by_cat.get(r["category"], 0) + 1
    empty = {}
    for r in unique:
        for k, v in r.items():
            if v is None:
                empty[k] = empty.get(k, 0) + 1
    info("")
    info("결과: %d건 저장 → %s" % (len(unique), OUT_PATH.relative_to(BASE)))
    info("  level 별 : %s" % ", ".join("%s %d" % kv for kv in sorted(by_level.items())))
    info("  분야 별  : %s" % ", ".join("%s %d" % kv for kv in sorted(by_cat.items())))
    info("  제외     : 분야 규칙에 안 맞음 %d건 · 서울 아님 %d건" % (excluded["category"], excluded["region"]))
    info("  비어 있는 값(null) 건수: %s" % (", ".join("%s %d" % kv for kv in sorted(empty.items())) or "없음"))
    info("  중앙부처 오늘 호출 %d회 / 상한 %d회" % (quota["central"].used, quota["central"].limit))
    return 0


if __name__ == "__main__":
    sys.exit(main())
