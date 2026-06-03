from fastapi import APIRouter
from manual_content.views.create_manual_assignment import create_assignment
from manual_content.views.get_manual_assignment import get_manual_content
from manual_content.views.update_manual_assignment import update_manual_assignment
from manual_content.views.delete_manual_assignment import delete_manual_assignment

manualContentRoutes = APIRouter(prefix="/manualAssignment", tags=["Manual Content"])

# Main endpoints
manualContentRoutes.add_api_route("/create/{video_id}", create_assignment, methods=["POST"], description="Save assignment questions")
manualContentRoutes.add_api_route("/get/{assignment_id}", get_manual_content, methods=["GET"], description="Get manual content")
manualContentRoutes.add_api_route("/update/{assignment_id}", update_manual_assignment, methods=["PUT"], description="Update manual content")
manualContentRoutes.add_api_route("/delete", delete_manual_assignment, methods=["DELETE"], description="Delete assignment and all related data")