import asyncio
from core.database import admins_collection
from helper_function.Creating_and_Verifing_Password import hash_password

async def update_admin():
    result = await admins_collection.update_one(
        {"email": "admin@skillobal.com,"},
        {"$set": {"password": hash_password("admin@1234")}, "$inc": {"token_version": 1}}
    )
    print("Matched:", result.matched_count, "Modified:", result.modified_count)

asyncio.run(update_admin())
