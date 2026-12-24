from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlmodel import Session, select

from app.background import log_task_created
from app.database import get_session
from app.dependencies import get_current_user
from app.models import Task, User
from app.schemas import TaskCreate, TaskPublic, TaskUpdate

router = APIRouter(prefix="/tasks", tags=["tasks"])


def get_owned_task(task_id: int, session: Session, owner_id: int) -> Task:
    task = session.get(Task, task_id)
    if task is None or task.owner_id != owner_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found.")
    return task


@router.post("/", response_model=TaskPublic, status_code=status.HTTP_201_CREATED)
def create_task(
    payload: TaskCreate,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> Task:
    task = Task(
        title=payload.title,
        description=payload.description,
        owner_id=current_user.id,
    )
    session.add(task)
    session.commit()
    session.refresh(task)
    if task.id is None:
        raise RuntimeError("The database did not assign an ID to the new task.")
    background_tasks.add_task(log_task_created, task.id)
    return task


@router.get("/", response_model=list[TaskPublic])
def list_tasks(
    completed: bool | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> list[Task]:
    statement = select(Task).where(Task.owner_id == current_user.id)
    if completed is not None:
        statement = statement.where(Task.completed == completed)
    return list(session.exec(statement.order_by(Task.id).limit(limit)).all())


@router.get("/{task_id}", response_model=TaskPublic)
def read_task(
    task_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> Task:
    return get_owned_task(task_id, session, current_user.id)


@router.patch("/{task_id}", response_model=TaskPublic)
def update_task(
    task_id: int,
    payload: TaskUpdate,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> Task:
    task = get_owned_task(task_id, session, current_user.id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(task, field, value)
    session.add(task)
    session.commit()
    session.refresh(task)
    return task


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: int,
    session: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
) -> None:
    task = get_owned_task(task_id, session, current_user.id)
    session.delete(task)
    session.commit()
