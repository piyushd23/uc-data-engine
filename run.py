import os, uvicorn
if __name__ == "__main__":
    uvicorn.run("ui.server:app", host="0.0.0.0", port=int(os.getenv("PORT", 8000)))
