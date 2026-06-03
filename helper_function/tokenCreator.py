import jwt
from datetime import datetime, timezone, timedelta
from core.config import jwt_settings

async def tokenCreator(data):
    try:
        payload = {
            **data,
            "exp": datetime.now(timezone.utc) + timedelta(hours=24)
        }
        token = jwt.encode(payload, jwt_settings.SUGAR_VALUE, algorithm="HS256")
        return token
    except Exception as e:
        raise ValueError("error in token generation")