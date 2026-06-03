from fastapi import APIRouter, Query, Header
from user.views.list_users import list_users
from user.views.adminLogin import login
from user.views.change_password import change_password
from user.views.user_specific_details import get_specific_user_details

from documentation.userRoutesAPIDocumentation import *

user_router = APIRouter(prefix="/admin", tags=["Users"])

user_router.add_api_route("/users", list_users, methods=["GET"], description=registerAndSignInDocumentation)
user_router.add_api_route("/users/details", get_specific_user_details, methods=["GET"])
user_router.add_api_route("/login", login, methods=["POST"], description=registerAndSignInDocumentation)
user_router.add_api_route("/change-password", change_password, methods=["POST"])