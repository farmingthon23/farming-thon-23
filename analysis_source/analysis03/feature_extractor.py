def extract(report):
    # 식별자와 비교 집단은 메타데이터이며 모델 입력이 아니다.
    return [{'group':r['group'],'features':{**{k:r[k]['fraction'] for k in ('first_wrong_rate','hint_rate','retry_rate')},**{k:r[k] for k in ('median_ms','population_sd_ms','repeated_error_types')}}} for r in report['groups']]
