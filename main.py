import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Routers
from core.routes import api_router

# Middleware
from middleware.allowedHostsMiddleware import AllowedHostsMiddleware
from middleware.checkUserExistsMiddleware import CheckUserExistsMiddleware
from middleware.tokenAuthentication import AccessTokenAuthenticatorMiddleware
from middleware.assignmentStatusMiddleware import AssignmentStatusMiddleware

# -------------------------------------------------------------------
# Logging Configuration
# -------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

# -------------------------------------------------------------------
# Application Lifespan (Startup & Shutdown)
# -------------------------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Handles application startup and shutdown events.
    - Verifies database connectivity on startup
    - Closes database connection on shutdown
    """
    try:
        from core.database import client
        await client.admin.command("ping")
        print("Database connection successful")
        yield
    except Exception as e:
        print(f"Database connection failed: {e}")
        exit(1)
    finally:
        from core.database import client
        client.close()
        print("Database connection closed")

# -------------------------------------------------------------------
# FastAPI Application Initialization
# -------------------------------------------------------------------
app = FastAPI(
    title="Skillobal Admin Panel",
    lifespan=lifespan
)

# -------------------------------------------------------------------
# CORS Configuration
# -------------------------------------------------------------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://admin.skillobal.com", "*"],  # Restrict to known origin
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# -------------------------------------------------------------------
# Custom Middlewares
# -------------------------------------------------------------------
allowed_hosts = ["*"]

app.add_middleware(AllowedHostsMiddleware, allowed_hosts=allowed_hosts)
app.add_middleware(AccessTokenAuthenticatorMiddleware)
app.add_middleware(CheckUserExistsMiddleware)
app.add_middleware(AssignmentStatusMiddleware)


# -------------------------------------------------------------------
# API Routes
# -------------------------------------------------------------------
app.include_router(api_router)


# -------------------------------------------------------------------
# Application Entry Point
# # -------------------------------------------------------------------
__if_main__ = "__main__"
if __name__ == __if_main__:
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8003)