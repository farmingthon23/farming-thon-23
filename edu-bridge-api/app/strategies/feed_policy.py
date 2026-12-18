"""STEP 07에는 추천 기준이 없다. 비율은 합성 화면 시험에서만 명시적으로 선택한다."""
def options(context, result):
    ratio = None
    if (context.consent is True and context.support_filter is True
            and result.get('valid') is True and result.get('model_version') == 'step06-demo-v1'
            and context.demo_ratio in (0.25, 0.30)):
        ratio = context.demo_ratio
    return dict(guideRatio=ratio, weights={}, minGuideGap=2)
