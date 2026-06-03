from fastapi import HTTPException, Depends, Form, File, UploadFile, BackgroundTasks
from typing import Optional
from bson import ObjectId
from core.database import courses_collection, courses_videos_collection
from helper_function.video_upload import upload_to_tencent_vod, delete_from_tencent_vod, get_video_duration
from helper_function.apis_requests import get_current_user
from ai_features.views.QuestionAnswerGenerationModel import generate_summaries_for_course
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

async def update_course_video_by_fileid(
    background_tasks: BackgroundTasks,
    course_id: str,
    file_id: str,
    token: str = Depends(get_current_user),
    video_title: Optional[str] = Form(None),
    video_description: Optional[str] = Form(None),
    video_order: Optional[int] = Form(None),
    video_file: Optional[UploadFile] = File(None)
):
    """Update specific course video by fileId - can update title, description, order, or replace video file"""
    try:
        logger.info(f"Update request - course_id: {course_id}, file_id: {file_id}, video_order: {video_order}")
        
        # Validate course_id
        if not ObjectId.is_valid(course_id):
            logger.error(f"Invalid course ID format: {course_id}")
            raise HTTPException(status_code=400, detail="Invalid course ID")
        
        # Check course exists
        existing_course = await courses_collection.find_one({"_id": ObjectId(course_id)})
        if not existing_course:
            logger.error(f"Course not found: {course_id}")
            raise HTTPException(status_code=404, detail="Course not found")
        
        logger.info(f"Course found, checking videos...")
        
        # Check if course has videos
        if "videos" not in existing_course or not existing_course["videos"]:
            logger.error(f"Course has no videos: {course_id}")
            raise HTTPException(status_code=404, detail="Course has no videos")
        
        # Handle both old and new video formats
        video_ids = existing_course["videos"]
        if not isinstance(video_ids, list):
            video_ids = [video_ids] if video_ids else []
        
        logger.info(f"Video IDs in course: {video_ids}")
        
        # Find video document by fileId
        target_video = await courses_videos_collection.find_one({
            "_id": {"$in": video_ids},
            "fileId": file_id
        })
        
        if not target_video:
            logger.error(f"Video with fileId {file_id} not found in video_ids: {video_ids}")
            raise HTTPException(status_code=404, detail=f"Video with fileId {file_id} not found")
        
        logger.info(f"Target video found: {target_video.get('_id')}")
        
        current_time = datetime.now()
        old_file_to_delete = None
        
        logger.info(f"Starting update process...")
        
        # Prepare update data
        update_data = {"updated_at": current_time}
        
        # Update metadata fields if provided
        if video_title is not None:
            update_data["video_title"] = video_title
            logger.info(f"Updating video_title: {video_title}")
        if video_description is not None:
            update_data["video_description"] = video_description
            logger.info(f"Updating video_description: {video_description}")
        if video_order is not None:
            update_data["order"] = video_order
            logger.info(f"Updating video_order: {video_order}")
        
        logger.info(f"Update data prepared: {update_data}")
        
        # Handle video file replacement
        if video_file and video_file.filename:
            logger.info(f"Processing video file: {video_file.filename}")
            # Store old fileId for deletion
            old_file_to_delete = target_video.get("fileId")
            
            # Upload new video to Tencent
            video_content = await video_file.read()
            logger.info(f"Video content read, size: {len(video_content)} bytes")
            video_result = await upload_to_tencent_vod(video_content, video_file.filename)

            total_duration = await get_video_duration(video_result["file_id"])

            # Update video with new file data
            update_data["fileId"] = video_result["file_id"]
            update_data["videoUrl"] = video_result["video_url"]
            update_data["total_duration"] = total_duration
            
            logger.info(f"New video uploaded: {video_result['file_id']}")
        
        logger.info(f"About to update database with: {update_data}")
        
        # Update video document in database
        update_result = await courses_videos_collection.update_one(
            {"_id": target_video["_id"]},
            {
                "$set": update_data,
                "$unset": {
                    "ai_generated_content.concise_summary": "",
                    "ai_generated_content.cumulative_summary_up_to_here": "",
                    "ai_generated_content.detailed_summary": ""
                }
            }
        )
        
        logger.info(f"Database update result: matched={update_result.matched_count}, modified={update_result.modified_count}")
        
        # Get updated video for response
        updated_video = await courses_videos_collection.find_one({"_id": target_video["_id"]})
        updated_video["_id"] = str(updated_video["_id"])
        
        # Remove ai_generated_content from response
        updated_video.pop("ai_generated_content", None)
        
        # Background cleanup: Delete old video file from Tencent
        if old_file_to_delete:
            try:
                success = await delete_from_tencent_vod(old_file_to_delete)
                if success:
                    logger.info(f"Successfully deleted old video from Tencent: {old_file_to_delete}")
                else:
                    logger.warning(f"Failed to delete old video from Tencent: {old_file_to_delete}")
            except Exception as e:
                logger.error(f"Error deleting old video {old_file_to_delete}: {str(e)}")

        async def _run_summary(cid: str):
            await generate_summaries_for_course(cid)
        background_tasks.add_task(_run_summary, course_id)
        
        return {
            "success": True,
            "message": "Course video updated successfully",
            # "data": {
            #     "course_id": course_id,
            #     "updated_video": updated_video,
            #     "old_file_deleted": old_file_to_delete if old_file_to_delete else None
            # }
        }
        
    except HTTPException as he:
        logger.error(f"HTTP Exception in update_course_video_by_fileid: {he.detail}")
        raise
    except Exception as e:
        logger.error(f"Error updating course video {file_id}: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to update video: {str(e)}")

