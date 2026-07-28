# External dependencies
from fastapi import FastAPI

# Internal dependencies
from app.threads.controller import router as threads_router
from app.tickets.controller import router as tickets_router

app = FastAPI(
    title="Orbit Helper API",
    version="0.1.0",
    description="Internal helper API for reactive ticket metrics and case threads.",
)

app.include_router(tickets_router)
app.include_router(threads_router)
