import argparse,json
from pathlib import Path
from .session_reader import read

def main():
    p=argparse.ArgumentParser(); p.add_argument('input'); p.add_argument('--output',default='session_result.json'); a=p.parse_args()
    try: result=read(a.input)
    except (ValueError,OSError) as e: p.exit(2,f'입력 오류: {e}\n')
    Path(a.output).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print('입력 형식:',result['format'],'유효 세션:',result.get('valid_sessions','해당 없음'),'결과:',a.output)
if __name__=='__main__': main()
