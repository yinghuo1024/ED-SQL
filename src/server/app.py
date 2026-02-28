import asyncio
import logging
import os

from dotenv import load_dotenv

# 最先加载 .env，否则 auth 等模块读取 AUTH_SECRET 时会得到空值
load_dotenv()

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.core.loader import get_str_env
from src.middleware.auth_middleware import GlobalAuthMiddleware
from src.server.chat import router as chat_router
from src.server.chat_session import router as chat_session_router
from src.server.chat_message import router as chat_message_router
from src.server.datasource import router as datasource_router
from src.server.table import router as table_router
from src.server.column import router as column_router
from src.server.samples import router as samples_router
from src.server.schema import router as schema_router
from src.server.memory import router as memory_router
from src.server.user import router as user_router

from src.server.car_experiment import router as car_experiment_router


logger = logging.getLogger(__name__)

# Configure Windows event loop policy for PostgreSQL compatibility
# On Windows, psycopg requires a selector-based event loop, not the default ProactorEventLoop
if os.name == "nt":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

INTERNAL_SERVER_ERROR_DETAIL = "Internal Server Error"


def _handle_unhandled_exception(request: Request, exc: Exception) -> JSONResponse:
    """全局未处理异常：记录日志并返回统一 500，避免向客户端泄露堆栈。"""
    logger.exception("Unhandled exception: %s", exc)
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "message": INTERNAL_SERVER_ERROR_DETAIL,
            "data": None,
        },
    )


app = FastAPI(
    title="ED-SQL API",
    description="API for ED-SQL",
    version="0.1.0",
)


def _custom_openapi():
    """在 OpenAPI 中声明 Bearer JWT，使 Swagger UI 显示「Authorize」并支持填入 token。"""
    if app.openapi_schema is not None:
        return app.openapi_schema
    from fastapi.openapi.utils import get_openapi
    openapi_schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )
    openapi_schema["components"]["securitySchemes"] = {
        "BearerAuth": {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT",
            "description": "登录接口返回的 token，填入后请求将自动携带 Authorization: Bearer <token>",
        }
    }
    openapi_schema["security"] = [{"BearerAuth": []}]
    app.openapi_schema = openapi_schema
    return app.openapi_schema


app.openapi = _custom_openapi
app.add_exception_handler(Exception, _handle_unhandled_exception)


@app.get("/health")
def health_check():
    """健康检查端点，供 Docker / 负载均衡使用"""
    return {"status": "ok"}

# Add CORS middleware
# It's recommended to load the allowed origins from an environment variable
# for better security and flexibility across different environments.
allowed_origins_str = get_str_env("ALLOWED_ORIGINS", "http://localhost:3000,http://localhost:3001")
allowed_origins = [origin.strip() for origin in allowed_origins_str.split(",")]

logger.info(f"Allowed origins: {allowed_origins}")

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,  # Restrict to specific origins
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],  # Use the configured list of methods
    allow_headers=["*"],  # Now allow all headers, but can be restricted further
)
app.add_middleware(GlobalAuthMiddleware)

# 注册路由
app.include_router(chat_router)
app.include_router(chat_session_router)
app.include_router(chat_message_router)
app.include_router(datasource_router)
app.include_router(table_router)
app.include_router(column_router)
app.include_router(samples_router)
app.include_router(schema_router)
app.include_router(memory_router)
app.include_router(user_router)

app.include_router(car_experiment_router)