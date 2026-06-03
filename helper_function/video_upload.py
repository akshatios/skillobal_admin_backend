# Tencent Cloud VOD Integration - Working Implementation
import os
import json
import asyncio
import logging
import io
from bson import ObjectId
from typing import Optional
from pydantic import BaseModel
from core.config import settings
from tencentcloud.common import credential
from core.database import courses_collection
from qcloud_cos import CosConfig, CosS3Client
from fastapi import HTTPException, UploadFile, File, Form
from tencentcloud.vod.v20180717 import vod_client, models
from tencentcloud.common.profile.http_profile import HttpProfile
from tencentcloud.common.profile.client_profile import ClientProfile
from tencentcloud.common.exception.tencent_cloud_sdk_exception import TencentCloudSDKException


logger = logging.getLogger(__name__)

# =========================
# Tencent Client Init
# =========================
try:
    cred = credential.Credential(
        settings.TENCENT_SECRET_ID,
        settings.TENCENT_SECRET_KEY
    )

    client_profile = ClientProfile(
        httpProfile=HttpProfile(endpoint="vod.tencentcloudapi.com")
    )

    vod_client_instance = vod_client.VodClient(
        cred,
        settings.TENCENT_REGION,
        client_profile
    )

except Exception as e:
    logger.error(f"Tencent client initialization failed: {e}")
    vod_client_instance = None


# =========================
# Upload Progress
# =========================
def upload_progress(consumed_bytes, total_bytes):
    """Progress callback for monitoring upload"""
    if total_bytes:
        rate = int(100 * consumed_bytes / total_bytes)

        if rate % 10 == 0:
            logger.info(
                f"Upload progress: {rate}% "
                f"({consumed_bytes}/{total_bytes} bytes)"
            )

# =========================
# Core Upload Function
# =========================
def uploadVideo(videoFile):
    """Upload video with multipart upload for large files"""

    if not vod_client_instance:
        raise Exception("Tencent client not initialized")

    for attempt in range(3):
        try:
            # Step 1: Apply for upload
            params = models.ApplyUploadRequest()
            params.MediaType = "MP4"
            params.SubAppId = int(settings.TENCENT_SUB_APP_ID)

            response = vod_client_instance.ApplyUpload(params)

            logger.info(
                f"Upload approved. Region: {response.StorageRegion}"
            )

            # Step 2: COS client config
            cos_config = CosConfig(
                Region=response.StorageRegion,
                SecretId=response.TempCertificate.SecretId,
                SecretKey=response.TempCertificate.SecretKey,
                Token=response.TempCertificate.Token,
                Timeout=1800,
                Scheme="https"
            )

            cos = CosS3Client(cos_config)

            # Retry strategy
            from requests.adapters import HTTPAdapter
            from urllib3.util.retry import Retry

            retry_strategy = Retry(
                total=5,
                backoff_factor=2,
                status_forcelist=[429, 500, 502, 503, 504],
                allowed_methods=[
                    "HEAD", "GET", "PUT", "DELETE",
                    "OPTIONS", "TRACE", "POST"
                ]
            )

            adapter = HTTPAdapter(max_retries=retry_strategy)

            cos._session.mount("https://", adapter)
            cos._session.mount("http://", adapter)

            # Step 3: File size handling
            if isinstance(videoFile, bytes):
                file_size = len(videoFile)
                videoFile = io.BytesIO(videoFile)

                logger.info("Converted bytes to BytesIO")

            elif isinstance(videoFile, io.BytesIO):
                videoFile.seek(0, 2)
                file_size = videoFile.tell()
                videoFile.seek(0)

            elif hasattr(videoFile, "size"):
                file_size = videoFile.size

                if hasattr(videoFile, "seek"):
                    videoFile.seek(0)

            elif hasattr(videoFile, "tell") and hasattr(videoFile, "seek"):
                current_pos = videoFile.tell()
                videoFile.seek(0, 2)

                file_size = videoFile.tell()

                videoFile.seek(current_pos)

            else:
                raise ValueError(
                    "Unable to determine file size from provided video object"
                )

            # Step 4: Upload
            if file_size > 5 * 1024 * 1024:
                logger.info("Using multipart upload for large file")

                part_size_mb = min(
                    max(1, file_size // (100 * 1024 * 1024)),
                    100
                )

                response_upload = cos.upload_file_from_buffer(
                    Bucket=response.StorageBucket,
                    Key=response.MediaStoragePath,
                    Body=videoFile,
                    PartSize=part_size_mb,
                    MAXThread=10
                )

            else:
                response_upload = cos.put_object(
                    Bucket=response.StorageBucket,
                    Key=response.MediaStoragePath,
                    Body=videoFile
                )

            # Step 5: Commit upload
            commitParams = models.CommitUploadRequest()
            commitParams.VodSessionKey = response.VodSessionKey
            commitParams.SubAppId = int(settings.TENCENT_SUB_APP_ID)

            commitResponse = vod_client_instance.CommitUpload(commitParams)

            logger.info(
                f"Video uploaded successfully: {commitResponse.FileId}"
            )

            return {
                "MediaUrl": commitResponse.MediaUrl,
                "FileId": commitResponse.FileId
            }

        except TencentCloudSDKException:
            if attempt == 2:
                raise

            import time
            time.sleep(2 ** attempt)

        except Exception as err:
            logger.error(
                f"Upload error (attempt {attempt + 1}): {err}",
                exc_info=True
            )

            if attempt == 2:
                raise

            import time
            time.sleep(2 ** attempt)

# =========================
# Async Upload Wrapper
# =========================
async def uploadVideoToTencent(video):
    """Main async function for video upload"""

    try:
        if not vod_client_instance:
            return None

        if hasattr(video, "seek"):
            video.seek(0)

        loop = asyncio.get_running_loop()

        videoData = await asyncio.wait_for(
            loop.run_in_executor(None, uploadVideo, video),
            timeout=3600
        )

        if not videoData:
            logger.error("UploadVideo returned None")
            return None

        fileId = videoData["FileId"]
        mediaUrl = videoData["MediaUrl"]

        logger.info("Upload completed successfully")

        return {
            "file_id": fileId,
            "video_url": mediaUrl
        }
 
    except asyncio.TimeoutError:
        logger.error("Upload timed out after 1 hour")
        return None

    except Exception as err:
        logger.error(
            f"Video upload failed: {str(err)}",
            exc_info=True
        )
        return None


# =========================
# Get Video Duration
# =========================
async def get_video_duration(file_id: str) -> int:
    """Fetch video totalDuration in seconds from Tencent VOD"""
    try:
        if not vod_client_instance or not file_id:
            return 0

        params = models.DescribeMediaInfosRequest()
        params.FileIds = [file_id]
        params.SubAppId = int(settings.TENCENT_SUB_APP_ID)

        loop = asyncio.get_running_loop()
        response = await loop.run_in_executor(
            None, vod_client_instance.DescribeMediaInfos, params
        )

        if response.MediaInfoSet:
            duration = response.MediaInfoSet[0].MetaData.Duration
            return int(duration) if duration else 0

        return 0

    except Exception as e:
        logger.error(f"Failed to get duration for file {file_id}: {str(e)}")
        return 0


# =========================
# Delete Video
# =========================
async def delete_from_tencent_vod(file_id: str):
    """Delete file from Tencent VOD"""

    try:
        if not vod_client_instance or not file_id:
            return False

        params = models.DeleteMediaRequest()
        params.FileId = file_id
        params.SubAppId = int(settings.TENCENT_SUB_APP_ID)

        vod_client_instance.DeleteMedia(params)

        logger.info(f"File deleted from Tencent: {file_id}")
        return True

    except Exception as e:
        logger.error(
            f"Failed to delete file {file_id}: {str(e)}"
        )
        return False


# =========================
# Extract File ID
# =========================
def extract_file_id_from_url(url: str) -> str:
    """Extract FileId from Tencent VOD URL"""

    try:
        if not url:
            return None

        import re

        match = re.search(r'/vodsgp\d+/([a-zA-Z0-9]+)/', url)
        if match:
            return match.group(1)

        match = re.search(r'/([a-zA-Z0-9]{12,})/', url)
        if match:
            return match.group(1)

        match = re.search(
            r'/([a-zA-Z0-9]+)\.[a-zA-Z0-9]+$',
            url
        )
        if match:
            return match.group(1)

        logger.warning(
            f"Could not extract fileId from URL: {url}"
        )
        return None

    except Exception as e:
        logger.error(
            f"Error extracting fileId from URL {url}: {e}"
        )
        return None


# =========================
# Public Upload Wrapper
# =========================
async def upload_to_tencent_vod(file_content: bytes, filename: str):
    """Async upload function"""

    try:
        result = await uploadVideoToTencent(file_content)

        if result:
            return result

        raise Exception("Upload returned None")

    except Exception as e:
        raise Exception(f"Video upload failed: {str(e)}")