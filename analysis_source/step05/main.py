import argparse,json
from pathlib import Path
from .data_loader import load
from .preprocessor import preprocess
from .statistics_analyzer import analyze
from .feature_extractor import extract

def main():
    p=argparse.ArgumentParser(); p.add_argument('input',nargs='?',default=str(Path(__file__).parent/'sample.json')); p.add_argument('--output',default='result.json'); a=p.parse_args()
    report=analyze(preprocess(load(a.input))); report['feature_candidates']=extract(report)
    Path(a.output).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8'); print('분석 완료:',a.output)
if __name__=='__main__': main()
