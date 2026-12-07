from fastapi import FastAPI

from upload import router


app = FastAPI(
    title="PDF RAG API",
    description="Upload PDF documents and ask questions grounded in their contents.",
    version="1.0.0",
)
app.include_router(router)
