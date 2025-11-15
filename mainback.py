from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Optional
import sqlite3
from contextlib import contextmanager
import os

app = FastAPI()
# FastAPI  test

# Database setup
DB_NAME = "todos.db"

@contextmanager
def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()

def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS todos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                completed BOOLEAN NOT NULL DEFAULT 0
            )
        """)
        conn.commit()

init_db()

# Pydantic models
class TodoCreate(BaseModel):
    title: str

class TodoUpdate(BaseModel):
    title: Optional[str] = None
    completed: Optional[bool] = None

class Todo(BaseModel):
    id: int
    title: str
    completed: bool

# API Routes
@app.get("/api/todos")
def get_todos():
    with get_db() as conn:
        cursor = conn.execute("SELECT id, title, completed FROM todos")
        todos = [dict(row) for row in cursor.fetchall()]
    return todos

@app.post("/api/todos")
def create_todo(todo: TodoCreate):
    with get_db() as conn:
        cursor = conn.execute(
            "INSERT INTO todos (title, completed) VALUES (?, ?)",
            (todo.title, False)
        )
        conn.commit()
        todo_id = cursor.lastrowid
    return {"id": todo_id, "title": todo.title, "completed": False}

@app.put("/api/todos/{todo_id}")
def update_todo(todo_id: int, todo: TodoUpdate):
    with get_db() as conn:
        cursor = conn.execute("SELECT * FROM todos WHERE id = ?", (todo_id,))
        existing = cursor.fetchone()
        
        if not existing:
            raise HTTPException(status_code=404, detail="Todo not found")
        
        title = todo.title if todo.title is not None else existing["title"]
        completed = todo.completed if todo.completed is not None else existing["completed"]
        
        conn.execute(
            "UPDATE todos SET title = ?, completed = ? WHERE id = ?",
            (title, completed, todo_id)
        )
        conn.commit()
    
    return {"id": todo_id, "title": title, "completed": completed}

@app.delete("/api/todos/{todo_id}")
def delete_todo(todo_id: int):
    with get_db() as conn:
        cursor = conn.execute("DELETE FROM todos WHERE id = ?", (todo_id,))
        conn.commit()
        
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Todo not found")
    
    return {"message": "Todo deleted"}

# Serve frontend
build_path = os.path.join(os.path.dirname(__file__), "build")

if os.path.exists(build_path):
    app.mount("/static", StaticFiles(directory=os.path.join(build_path, "static")), name="static")
    
    @app.get("/{full_path:path}")
    def serve_frontend(full_path: str):
        file_path = os.path.join(build_path, full_path)
        if os.path.exists(file_path) and os.path.isfile(file_path):
            return FileResponse(file_path)
        return FileResponse(os.path.join(build_path, "index.html"))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)