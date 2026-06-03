import jwt
import logging
from typing import Callable
from bson import ObjectId
from fastapi import Request
from starlette.responses import JSONResponse, Response
from starlette.middleware.base import BaseHTTPMiddleware

from core.config import jwt_settings
from core.database import admins_collection, users_collection


logger = logging.getLogger(__name__)


# 🔹 Constants
EXCLUDED_PATHS = frozenset({
    "/admin/login",
    "/docs",
    "/redoc",
    "/openapi.json",
})

ALGORITHM = "HS256"


# 🔹 Helper Functions
def build_error_response(message: str, status_code: int = 401) -> JSONResponse:
    """Standardized error response."""
    return JSONResponse(
        content={"msg": message},
        status_code=status_code
    )

def validate_object_id(user_id: str) -> ObjectId | None:
    """Validate ObjectId safely."""
    if ObjectId.is_valid(user_id):
        return ObjectId(user_id)
    return None

def decode_token(token: str) -> dict:
    """Decode JWT token safely."""
    return jwt.decode(
        token,
        jwt_settings.SUGAR_VALUE,
        algorithms=[ALGORITHM]
    )


# 🔹 Middleware
class CheckUserExistsMiddleware(BaseHTTPMiddleware):
    """
    Middleware to:
    - Validate JWT token
    - Verify admin user exists in database
    """

    async def dispatch(
        self,
        request: Request,
        call_next: Callable
    ) -> Response:

        try:
            # 1️⃣ Allow CORS Preflight
            if request.method == "OPTIONS":
                return await call_next(request)

            # 2️⃣ Skip Excluded Paths
            if request.url.path in EXCLUDED_PATHS:
                return await call_next(request)

            # 3️⃣ Extract Token
            token = request.headers.get("token")
            if not token:
                return build_error_response("token not present", 401)

            # 4️⃣ Decode Token
            try:
                decoded_token = decode_token(token)
            except jwt.ExpiredSignatureError:
                return build_error_response("Token has expired", 401)
            except jwt.InvalidTokenError:
                return build_error_response("Invalid token", 401)

            user_id = decoded_token.get("id")
            if not user_id:
                return build_error_response("Invalid token payload", 401)

            # 5️⃣ Validate ObjectId
            user_oid = validate_object_id(user_id)
            if not user_oid:
                return build_error_response("Invalid user ID format", 400)

            # 6️⃣ Check User Existence
            user = await admins_collection.find_one({"_id": user_oid}, {"_id": 1})
            if not user:
                user = await users_collection.find_one({"_id": user_oid}, {"_id": 1})

            if not user:
                return build_error_response("User not found", 404)

            # Optional: attach to request.state
            request.state.admin_id = str(user_oid)

            # 7️⃣ Continue Request Chain
            return await call_next(request)

        except Exception as e:
            logger.error(
                f"Unexpected middleware error: {str(e)}",
                exc_info=True
            )
            return build_error_response("Something went wrong", 500)