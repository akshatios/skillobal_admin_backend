from datetime import datetime
from bson import ObjectId
import logging

from core.database import notifications_collection, courses_collection

logger = logging.getLogger(__name__)


# 🔹 Utility Functions
def validate_object_id(course_id: str) -> ObjectId:
    """Validate and convert course_id to ObjectId."""
    if not ObjectId.is_valid(course_id):
        raise ValueError("Invalid course ID")
    return ObjectId(course_id)


async def validate_course_exists(course_oid: ObjectId) -> dict | None:
    """Check if course exists in the database."""
    return await courses_collection.find_one({"_id": course_oid})


def has_valid_status_fields(course: dict) -> bool:
    """Check if course has valid status and status_message."""
    return bool(course.get("status") and course.get("status_message"))


async def insert_notification(course_oid: ObjectId) -> None:
    """Insert notification document."""
    await notifications_collection.insert_one({
        "course_id": course_oid,
        "is_read": False,
        "created_at": datetime.utcnow(),
    })


# 🔹 Main Function
async def create_course_notification(course_id: str) -> bool:
    """
    Create a notification when a course has both
    `status` and `status_message` populated.
    Returns:
        True  → Notification created
        False → No notification created
    """
    try:
        # 1️⃣ Validate Course ID
        course_oid = validate_object_id(course_id)

        # 2️⃣ Fetch Course
        course = await validate_course_exists(course_oid)
        if not course:
            return False

        # 3️⃣ Validate Status Fields
        if not has_valid_status_fields(course):
            return False

        # 4️⃣ Create Notification
        await insert_notification(course_oid)

        return True

    except ValueError:
        logger.warning(f"Invalid course ID provided: {course_id}")
        return False

    except Exception:
        logger.error(f"Error creating notification for course {course_id}", exc_info=True)
        return False