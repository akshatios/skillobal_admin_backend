import jwt
import logging
from typing import Callable
from fastapi import Request
from starlette.responses import JSONResponse, Response
from starlette.middleware.base import BaseHTTPMiddleware

from core.config import jwt_settings
from core.database import admins_collection
from bson import ObjectId


logger = logging.getLogger(__name__)


# 🔹 Constants
EXCLUDED_PATHS = frozenset({
    "/admin/login",
    "/docs",
    "/redoc",
    "/openapi.json",
    # "/health/",
    # "/health/db",
})

ALGORITHM = "HS256"


# 🔹 Helper Functions
def build_error_response(message: str, status_code: int = 401) -> JSONResponse:
    """Standardized error response builder."""
    return JSONResponse(
        content={"msg": message},
        status_code=status_code
    )


def decode_access_token(token: str) -> dict:
    """Decode JWT token safely."""
    return jwt.decode(
        token,
        jwt_settings.SUGAR_VALUE,
        algorithms=[ALGORITHM]
    )


# 🔹 Middleware
class AccessTokenAuthenticatorMiddleware(BaseHTTPMiddleware):
    """
    Middleware to authenticate incoming requests using JWT token.
    Attaches userId and otpId to request.state.
    """

    async def dispatch(
        self,
        request: Request,
        call_next: Callable
    ) -> Response:

        # 1️⃣ Allow Preflight (CORS)
        if request.method == "OPTIONS":
            return await call_next(request)

        # 2️⃣ Excluded Paths Check (O(1))
        if request.url.path in EXCLUDED_PATHS:
            return await call_next(request)

        # 3️⃣ Extract Token
        token = request.headers.get("token")

        if not token:
            return build_error_response("token not present")

        # 4️⃣ Decode & Validate Token
        try:
            decoded_token = decode_access_token(token)

            # Validate token_version against DB
            user_id = decoded_token.get("id")
            token_version = decoded_token.get("token_version", 0)
            admin = await admins_collection.find_one({"_id": ObjectId(user_id)})
            if not admin or admin.get("token_version", 0) != token_version:
                return build_error_response("Token has been invalidated. Please login again.")

            # Attach to request state
            request.state.userId = user_id
            request.state.otpId = decoded_token.get("otpId")

        except jwt.ExpiredSignatureError:
            return build_error_response("Token has expired")

        except jwt.InvalidTokenError:
            return build_error_response("Invalid token")

        except Exception as e:
            logger.error(
                f"Unexpected token validation error: {str(e)}",
                exc_info=True
            )
            return build_error_response(
                "Something went wrong",
                status_code=500
            )

        # 5️⃣ Continue Request Chain
        return await call_next(request)