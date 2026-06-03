from fastapi import Request, Body
from fastapi.responses import JSONResponse
from bson import ObjectId
from core.database import admins_collection
from helper_function.Creating_and_Verifing_Password import hash_password, verify_password


async def change_password(
    request: Request,
    body: dict = Body(example={"old_password": "current", "new_password": "newpass"})
):
    try:
        user_id = request.state.userId
        old_password = body.get("old_password")
        new_password = body.get("new_password")

        if not old_password or not new_password:
            return JSONResponse({"message": "old_password and new_password are required"}, status_code=400)

        admin = await admins_collection.find_one({"_id": ObjectId(user_id)})
        if not admin:
            return JSONResponse({"message": "Admin not found"}, status_code=404)

        if not verify_password(old_password, admin.get("password")):
            return JSONResponse({"message": "Old password is incorrect"}, status_code=401)

        await admins_collection.update_one(
            {"_id": ObjectId(user_id)},
            {"$set": {"password": hash_password(new_password)}, "$inc": {"token_version": 1}}
        )

        return JSONResponse({"message": "Password changed successfully. Please login again."})

    except Exception as err:
        return JSONResponse({"message": "Something went wrong", "error": str(err)}, status_code=500)
