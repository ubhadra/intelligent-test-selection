from fastapi import FastAPI

app = FastAPI(title="Payments Demo App")

@app.get("/api/health")
def health():
    return {"status": "ok", "message": "Demo Payments API is running ✅"}
