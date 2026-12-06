from fastapi import Depends, HTTPException, Request, Response

from backend.app.security.auth import verify_api_key


ENDPOINT_LIMITS = {
    "/chat": 10,
    "/agent": 5,
    "/complete": 60,
    "/search": 30,
    "/index": 2,
    "/index/async": 5,
    "/jobs/{job_id}": 120,
}


def enforce_rate_limit(
    request: Request,
    response: Response,
    _: None = Depends(verify_api_key)
) -> None:

    # Use the route template instead of the actual URL
    endpoint = request.scope["route"].path

    limit = ENDPOINT_LIMITS.get(endpoint)

    if limit is None:
        return

    limiter = request.app.state.rate_limiter

    try:

        # Apply a shared limit for our single API key
        result = limiter.check(
            identifier="authenticated",
            endpoint=endpoint,
            limit=limit
        )

    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail="Rate limiter unavailable."
        ) from exc

    headers = {
        "X-RateLimit-Limit": str(result.limit),
        "X-RateLimit-Remaining": str(result.remaining),
        "X-RateLimit-Reset-After": str(result.retry_after),
    }

    # Reject requests exceeding the limit
    if not result.allowed:
        headers["Retry-After"] = str(result.retry_after)

        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded.",
            headers=headers
        )

    # Include rate limit information in successful responses
    response.headers.update(headers)