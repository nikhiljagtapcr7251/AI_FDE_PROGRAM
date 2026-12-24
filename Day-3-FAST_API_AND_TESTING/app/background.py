import asyncio
import logging

logger = logging.getLogger(__name__)


async def log_task_created(task_id: int) -> None:
    await asyncio.to_thread(logger.info, "Background follow-up for task id=%s", task_id)
