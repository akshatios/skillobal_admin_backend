from fastapi import HTTPException, Form, File, UploadFile, Depends, BackgroundTasks
from typing import List, Optional
from bson import ObjectId
from core.database import courses_collection, courses_videos_collection
from helper_function.video_upload import upload_to_tencent_vod, get_video_duration
from helper_function.apis_requests import get_current_user
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

async def add_videos_to_course(
    course_id: str,
    background_tasks: BackgroundTasks,
    token: str = Depends(get_current_user),
    video_title: Optional[str] = Form(None),
    video_description: Optional[str] = Form(None),
    order: Optional[str] = Form(None),
    video_file: List[UploadFile] = File([]),
):
    """Add videos and assignments to existing course"""
    try:
        course = await courses_collection.find_one({"_id": ObjectId(course_id)})
        if not course:
            raise HTTPException(status_code=404, detail="Course not found")
        
        current_time = datetime.now()
        video_ids = []
        
        # Upload videos
        if video_file and len(video_file) > 0 and video_file[0].filename:
            titles = video_title.split(',') if video_title else []
            descriptions = video_description.split(',') if video_description else []
            orders = order.split(',') if order else []
            
            for i, vid_file in enumerate(video_file):
                if vid_file.filename:
                    video_content = await vid_file.read()
                    video_result = await upload_to_tencent_vod(video_content, vid_file.filename)
                    
                    base_order = int(orders[i].strip()) if i < len(orders) and orders[i].strip().isdigit() else (i + 1) * 2
                    
                    total_duration = await get_video_duration(video_result["file_id"])

                    video_obj = {
                        "order": base_order,
                        "video_title": titles[i].strip() if i < len(titles) else f"Video {i+1}",
                        "video_description": descriptions[i].strip() if i < len(descriptions) else "",
                        "fileId": video_result["file_id"],
                        "videoUrl": video_result["video_url"],
                        "total_duration": total_duration,
                        "type": "video",
                        "course_id": course_id,
                        "created_at": current_time,
                        "is_manual": False
                    }
                    
                    video_doc_result = await courses_videos_collection.insert_one(video_obj)
                    video_ids.append(video_doc_result.inserted_id)
        
        # Get current videos array
        current_videos = course.get("videos", [])
        
        # Check if ai_generated_content exists for this course
        ai_content_exists = await courses_videos_collection.find_one({
            "course_id": course_id,
            "ai_generated_content": {"$exists": True, "$ne": None, "$ne": ""}
        })
        
        # Add new video IDs to current videos array first
        current_videos.extend(video_ids)
        
        # Update course with new videos array
        await courses_collection.update_one(
            {"_id": ObjectId(course_id)},
            {"$set": {"videos": current_videos}}
        )
        
        # Auto-update is_assignment for all videos in this course
        from helper_function.assignment_status_updater import update_assignment_status_for_course
        await update_assignment_status_for_course(course_id)
        
        # Trigger summary generation in background
        if video_ids:
            async def _run_summary(cid: str):
                from ai_features.views.QuestionAnswerGenerationModel import generate_summaries_for_course
                await generate_summaries_for_course(cid)
            background_tasks.add_task(_run_summary, course_id)
            logger.info(f"Summary generation queued for course: {course_id}")
        
        return {
            "success": True,
            "message": f"Added {len(video_ids)} videos to course"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))