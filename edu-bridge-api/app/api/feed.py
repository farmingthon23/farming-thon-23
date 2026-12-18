"""숏폼 큐 설정만 반환한다."""
from fastapi import APIRouter, Depends, Response
from ..adapters.guardian_repo import Context, authorized_context
from ..adapters import risk_model
from ..strategies.feed_policy import options

router = APIRouter()

@router.get('/api/v1/feed/shortform')
def shortform(response: Response, ctx: Context = Depends(authorized_context)):
    response.headers['Cache-Control'] = 'private, no-store'
    result = {}
    if ctx.consent is True and ctx.support_filter is True and ctx.sample is not None:
        try:
            result = risk_model.predict(ctx.sample)
        except Exception:
            result = {}
    return options(ctx, result)
