# 16번 시험 실행 (Windows PowerShell). 이 폴더(16_supabase)에서 실행한다.
#   1) 암호화 단위 시험 — DB·서비스 키 없이 항상 실행 (일회용 시험 키 사용)
#   2) DB 시험 — 환경변수 TEST_DATABASE_URL 이 있을 때만 실행, 없으면 '미검증'으로 건너뜀
# 안전장치: TEST_DATABASE_URL 은 localhost 의 eb_test* DB 만 허용된다 (운영 DB 보호).
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

python -m pip install --quiet "psycopg[binary]" cryptography pytest
Write-Host "== 1) 암호화 단위 시험 (DB 불필요) =="
python -m pytest tests/supabase16/test_score_crypto.py

if ($env:TEST_DATABASE_URL) {
    Write-Host "== 2) DB 시험 (로컬 개발 DB) =="
    python -m pytest tests/supabase16
} else {
    Write-Host "== 2) DB 시험 건너뜀: TEST_DATABASE_URL 없음 → 미검증 =="
    Write-Host '   예) $env:TEST_DATABASE_URL = "postgresql://postgres:postgres@127.0.0.1:54322/eb_test16"'
    Write-Host '       (Supabase 로컬이면 먼저: eb_test16 DB 를 만든 뒤, 일반 Postgres 면 $env:TEST_ALLOW_STUB = "1")'
}
