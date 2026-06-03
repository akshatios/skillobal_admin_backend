# =========================
# Imports
# =========================
from datetime import datetime
from fastapi import Request, Body, HTTPException
from fastapi.responses import JSONResponse

from core.database import admins_collection
from helper_function.tokenCreator import tokenCreator
from helper_function.Creating_and_Verifing_Password import verify_password


# =========================
# Admin Login API
# =========================
async def login(
    request: Request,
    body: dict = Body(
        example={
            "email": "admin@gmail.com",
            "password": "Admin12345"
        }
    )
):
    """
    Admin login:
    - Validate credentials
    - Update last login
    - Generate JWT token
    """

    try:
        # =========================
        # 1. Extract Request Data
        # =========================
        email = body.get("email")
        password = body.get("password")

        if not email or not password:
            return JSONResponse(
                {"message": "Email and password are required"},
                status_code=400
            )
        

        # =========================
        # 2. Check Admin Exists
        # =========================
        user = await admins_collection.find_one({"email": email})

        if not user:
            raise HTTPException(
                status_code=401,
                detail="Invalid credentials"
            )

        if not verify_password(password, user.get("password")):
            raise HTTPException(
                status_code=401,
                detail="Incorrect password"
            )
        
        
        # =========================
        # 3. Update Last Login Time
        # =========================
        now = datetime.now()
        
        await admins_collection.update_one(
            {"_id": user["_id"]},
            {"$set": {"last_login_at": now}}
        )


        # =========================
        # 4. Generate Access Token
        # =========================
        token_version = user.get("token_version", 0)
        token = await tokenCreator({
            "id": str(user["_id"]),
            "token_version": token_version
        })


        # =========================
        # 5. Success Response
        # =========================
        return {
            "access_token": token,
            "token_type": "bearer"
        }
    

    # =========================
    # 6. Exception Handling
    # =========================
    except HTTPException as http_err:
        raise http_err

    except Exception as err:
        return JSONResponse(
            {
                "message": "Something went wrong",
                "error": str(err)
            },
            status_code=500
        )