from fastapi import FastAPI


# Initialize the FastAPI application
app = FastAPI(
    title="CodePilot API",
    description="Local-first AI coding assistant",
    version="0.1.0"
)


# Basic application liveness check
@app.get("/health")
def health():
    return {"status": "healthy"}