# 전체 시험 (Windows PowerShell). 프로젝트 폴더(edu-bridge-merged)에서 실행합니다.
#   Python 시험(서버·가입·step03·암호화) + Node 시험(web03 수집기) 순서로 돌립니다.
#   Supabase(Postgres) DB 시험은 TEST_DATABASE_URL 이 있을 때만 실행되고, 없으면 건너뜁니다(미검증).
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
python -m pytest
if (Get-Command node -ErrorAction SilentlyContinue) { node --test web03/test.mjs } else { Write-Host "node 없음: web03 시험 건너뜀" }
