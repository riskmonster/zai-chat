import hashlib

from fastapi import FastAPI, Query

app = FastAPI(title="Local WeChat jscode2session mock")


@app.get("/sns/jscode2session")
def exchange_code(
    js_code: str = Query(min_length=1),
    appid: str = Query(min_length=1),
    secret: str = Query(min_length=1),
    grant_type: str = Query(default="authorization_code"),
) -> dict[str, str | int]:
    if grant_type != "authorization_code":
        return {"errcode": 40029, "errmsg": "invalid grant_type"}
    openid = f"local-{hashlib.sha256(f'{appid}:{js_code}:{secret}'.encode()).hexdigest()[:24]}"
    return {
        "openid": openid,
        "session_key": "not-persisted",
    }
