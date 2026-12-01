"""Utility functions for notification creation."""

from fastapi import HTTPException, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

import core.logger as core_logger
import notifications.constants as notifications_constants
import notifications.crud as notifications_crud
import notifications.schema as notifications_schema
import users.users.crud as users_crud
import users.users.schema as users_schema
import users.users.utils as users_utils
import websocket.manager as websocket_manager
import websocket.utils as websocket_utils
from core.database import SessionLocal


def _create_notification(
    notification_data: notifications_schema.NotificationCreate,
    db: Session | None = None,
) -> notifications_schema.NotificationRead:
    """
    Persist a notification using the blocking database session.

    Isolates all synchronous SQLAlchemy work so it can be dispatched to a
    worker thread and never run on the event loop. When ``db`` is None a
    dedicated session is opened and closed here, keeping the full database
    lifecycle off the event loop as well.

    Args:
        notification_data: The notification to create.
        db: An existing session to reuse, or None to open a dedicated one.

    Returns:
        The created NotificationRead schema.
    """
    if db is not None:
        return notifications_crud.create_notification(notification_data, db)
    with SessionLocal() as owned_db:
        return notifications_crud.create_notification(notification_data, owned_db)


async def _create_and_notify(
    notification_data: notifications_schema.NotificationCreate,
    ws_message: str,
    notify_user_id: int,
    ws_manager: websocket_manager.WebSocketManager,
    db: Session | None = None,
) -> notifications_schema.NotificationRead | None:
    """
    Create a notification and send a WebSocket message.

    The blocking database write is offloaded to a worker thread via
    ``run_in_threadpool`` so the event loop is never blocked; only the
    awaitable WebSocket push runs on the loop.

    Args:
        notification_data: The notification to create.
        ws_message: WebSocket message type string.
        notify_user_id: User to notify via WebSocket.
        ws_manager: WebSocket manager instance.
        db: Existing session to reuse, or None to open a dedicated one.

    Returns:
        The created NotificationRead schema, or None if disabled by user settings.
    """
    category = notifications_constants.notification_category(int(notification_data.type or 0))
    if category is not None:
        try:
            import users.users_notification_settings.crud as notification_settings_crud

            def _is_enabled() -> bool:
                if db is not None:
                    return notification_settings_crud.is_category_enabled(notify_user_id, category, db)
                with SessionLocal() as owned_db:
                    return notification_settings_crud.is_category_enabled(notify_user_id, category, owned_db)

            enabled = await run_in_threadpool(_is_enabled)
            if not enabled:
                return None
        except Exception as err:
            core_logger.print_to_log(f"Notification preference check skipped: {err}", "error")

    notification = await run_in_threadpool(_create_notification, notification_data, db)
    json_data = {
        "message": ws_message,
        "notification_id": notification.id,
    }
    await websocket_utils.notify_frontend(notify_user_id, ws_manager, json_data)

    # Best-effort FCM push (no-op when no credentials/tokens configured).
    try:
        import push.utils as push_utils

        push_utils.send_push_notification(
            notify_user_id,
            int(notification_data.type or 0),
            dict(notification_data.options or {}),
            notification.id,
            db,
        )
    except Exception as err:
        core_logger.print_to_log(f"Push hook skipped: {err}", "error")

    return notification


async def create_new_activity_notification(
    user_id: int,
    activity_id: int,
    websocket_manager: websocket_manager.WebSocketManager,
) -> notifications_schema.NotificationRead | None:
    """
    Create a new activity notification.

    Args:
        user_id: The user ID to notify.
        activity_id: The new activity ID.
        websocket_manager: WebSocket manager instance.

    Returns:
        The created NotificationRead schema.

    Raises:
        HTTPException: If creation or notify fails.
    """
    try:
        return await _create_and_notify(
            notifications_schema.NotificationCreate(
                user_id=user_id,
                type=(notifications_constants.NotificationType.NEW_ACTIVITY),
                options={
                    "activity_id": activity_id,
                },
            ),
            "NEW_ACTIVITY_NOTIFICATION",
            user_id,
            websocket_manager,
        )
    except HTTPException as http_err:
        raise http_err
    except Exception as err:
        core_logger.print_to_log(
            f"Error in create_new_activity_notification: {err}",
            "error",
            exc=err,
        )
        raise HTTPException(
            status_code=(status.HTTP_500_INTERNAL_SERVER_ERROR),
            detail="Internal Server Error",
        ) from err


async def create_new_duplicate_start_time_activity_notification(
    user_id: int,
    activity_id: int,
    websocket_manager: websocket_manager.WebSocketManager,
) -> notifications_schema.NotificationRead | None:
    """
    Create a duplicate start time notification.

    Args:
        user_id: The user ID to notify.
        activity_id: The duplicate activity ID.
        websocket_manager: WebSocket manager instance.

    Returns:
        The created NotificationRead schema.

    Raises:
        HTTPException: If creation or notify fails.
    """
    try:
        return await _create_and_notify(
            notifications_schema.NotificationCreate(
                user_id=user_id,
                type=(notifications_constants.NotificationType.DUPLICATE_ACTIVITY),
                options={
                    "activity_id": activity_id,
                },
            ),
            "NEW_DUPLICATE_ACTIVITY_START_TIME_NOTIFICATION",
            user_id,
            websocket_manager,
        )
    except HTTPException as http_err:
        raise http_err
    except Exception as err:
        core_logger.print_to_log(
            f"Error in create_new_duplicate_start_time_activity_notification: {err}",
            "error",
            exc=err,
        )
        raise HTTPException(
            status_code=(status.HTTP_500_INTERNAL_SERVER_ERROR),
            detail="Internal Server Error",
        ) from err


async def create_new_follower_request_notification(
    user_id: int,
    target_user_id: int,
    websocket_manager: websocket_manager.WebSocketManager,
    db: Session,
) -> notifications_schema.NotificationRead | None:
    """
    Create a new follower request notification.

    Args:
        user_id: The requesting user ID.
        target_user_id: The user to notify.
        websocket_manager: WebSocket manager instance.
        db: Database session.

    Returns:
        The created NotificationRead schema.

    Raises:
        HTTPException: If user not found or error.
    """
    try:
        user = await run_in_threadpool(users_crud.get_user_by_id, user_id, db)
        if not user:
            raise HTTPException(
                status_code=(status.HTTP_404_NOT_FOUND),
                detail="User not found",
            )
        return await _create_and_notify(
            notifications_schema.NotificationCreate(
                user_id=target_user_id,
                type=(notifications_constants.NotificationType.NEW_FOLLOWER_REQUEST),
                options={
                    "user_id": user_id,
                    "user_name": user.name,
                    "user_username": user.username,
                },
            ),
            "NEW_FOLLOWER_REQUEST_NOTIFICATION",
            target_user_id,
            websocket_manager,
            db,
        )
    except HTTPException as http_err:
        raise http_err
    except Exception as err:
        core_logger.print_to_log(
            f"Error in create_new_follower_request_notification: {err}",
            "error",
            exc=err,
        )
        raise HTTPException(
            status_code=(status.HTTP_500_INTERNAL_SERVER_ERROR),
            detail="Internal Server Error",
        ) from err


async def create_accepted_follower_request_notification(
    user_id: int,
    target_user_id: int,
    websocket_manager: websocket_manager.WebSocketManager,
    db: Session,
) -> notifications_schema.NotificationRead | None:
    """
    Create an accepted follower request notification.

    Args:
        user_id: The accepting user ID.
        target_user_id: The user to notify.
        websocket_manager: WebSocket manager instance.
        db: Database session.

    Returns:
        The created NotificationRead schema.

    Raises:
        HTTPException: If user not found or error.
    """
    try:
        user = await run_in_threadpool(users_crud.get_user_by_id, user_id, db)
        if not user:
            raise HTTPException(
                status_code=(status.HTTP_404_NOT_FOUND),
                detail="User not found",
            )
        return await _create_and_notify(
            notifications_schema.NotificationCreate(
                user_id=target_user_id,
                type=(notifications_constants.NotificationType.NEW_FOLLOWER_REQUEST_ACCEPTED),
                options={
                    "user_id": user_id,
                    "user_name": user.name,
                    "user_username": user.username,
                },
            ),
            "NEW_FOLLOWER_REQUEST_ACCEPTED_NOTIFICATION",
            user_id,
            websocket_manager,
            db,
        )
    except HTTPException as http_err:
        raise http_err
    except Exception as err:
        core_logger.print_to_log(
            f"Error in create_accepted_follower_request_notification: {err}",
            "error",
            exc=err,
        )
        raise HTTPException(
            status_code=(status.HTTP_500_INTERNAL_SERVER_ERROR),
            detail="Internal Server Error",
        ) from err


async def create_admin_new_sign_up_approval_request_notification(
    user: users_schema.UsersRead,
    websocket_manager: websocket_manager.WebSocketManager,
    db: Session,
) -> None:
    """
    Notify all admins of a new sign-up request.

    Args:
        user: The user requesting sign-up.
        websocket_manager: WebSocket manager instance.
        db: Database session.

    Returns:
        None.

    Raises:
        HTTPException: If creation or notify fails.
    """
    try:
        admins = await run_in_threadpool(users_utils.get_admin_users_or_404, db)
        for admin in admins:
            await _create_and_notify(
                notifications_schema.NotificationCreate(
                    user_id=admin.id,
                    type=(notifications_constants.NotificationType.ADMIN_NEW_SIGN_UP_APPROVAL_REQUEST),
                    options={
                        "user_id": user.id,
                        "user_name": user.name,
                        "user_username": (user.username),
                    },
                ),
                "ADMIN_NEW_SIGN_UP_APPROVAL_REQUEST_NOTIFICATION",
                admin.id,
                websocket_manager,
                db,
            )
    except HTTPException as http_err:
        raise http_err
    except Exception as err:
        core_logger.print_to_log(
            f"Error in create_admin_new_sign_up_approval_request_notification: {err}",
            "error",
            exc=err,
        )
        raise HTTPException(
            status_code=(status.HTTP_500_INTERNAL_SERVER_ERROR),
            detail="Internal Server Error",
        ) from err


async def create_garmin_token_expired_notification(
    user_id: int,
    websocket_manager: websocket_manager.WebSocketManager,
) -> None:
    """
    Notify user that their Garmin Connect tokens expired and their account was unlinked.

    Args:
        user_id: The user ID to notify.
        websocket_manager: WebSocket manager instance.

    Returns:
        None.
    """
    try:
        await _create_and_notify(
            notifications_schema.NotificationCreate(
                user_id=user_id,
                type=(notifications_constants.NotificationType.GARMIN_TOKEN_EXPIRED),
                options={},
            ),
            "GARMIN_TOKEN_EXPIRED_NOTIFICATION",
            user_id,
            websocket_manager,
        )
    except HTTPException as http_err:
        raise http_err
    except Exception as err:
        core_logger.print_to_log(
            f"Error in create_garmin_token_expired_notification: {err}",
            "error",
            exc=err,
        )
        raise HTTPException(
            status_code=(status.HTTP_500_INTERNAL_SERVER_ERROR),
            detail="Internal Server Error",
        ) from err


async def create_new_comment_notification(
    activity_owner_id: int,
    commenter_id: int,
    activity_id: int,
    comment_id: int,
    ws_manager: websocket_manager.WebSocketManager,
) -> notifications_schema.NotificationRead | None:
    """Notify the activity owner about a new comment.

    No notification when the owner comments on their own activity
    (avoids self-spam). Best-effort: failures are logged, never raised,
    so comment creation never fails because of notifications.

    Args:
        activity_owner_id: Owner of the commented activity.
        commenter_id: Author of the comment.
        activity_id: Commented activity.
        comment_id: New comment id.
        ws_manager: WebSocket manager instance.

    Returns:
        The created notification, or None when skipped/failed.
    """
    if activity_owner_id == commenter_id:
        return None
    try:
        return await _create_and_notify(
            notifications_schema.NotificationCreate(
                user_id=activity_owner_id,
                type=(notifications_constants.NotificationType.NEW_COMMENT),
                options={
                    "activity_id": activity_id,
                    "comment_id": comment_id,
                    "commenter_id": commenter_id,
                },
            ),
            "NEW_COMMENT_NOTIFICATION",
            activity_owner_id,
            ws_manager,
        )
    except Exception as err:
        core_logger.print_to_log(
            f"Error in create_new_comment_notification: {err}",
            "error",
            exc=err,
        )
        return None


async def create_new_login_session_notification(
    user_id: int,
    websocket_manager: websocket_manager.WebSocketManager,
    session_info: dict | None = None,
    db: Session | None = None,
) -> notifications_schema.NotificationRead | None:
    """Notify user about a new login/session."""
    try:
        return await _create_and_notify(
            notifications_schema.NotificationCreate(
                user_id=user_id,
                type=notifications_constants.NotificationType.NEW_LOGIN_SESSION,
                options=session_info or {},
            ),
            "NEW_LOGIN_SESSION_NOTIFICATION",
            user_id,
            websocket_manager,
            db,
        )
    except Exception as err:
        core_logger.print_to_log(
            f"Error in create_new_login_session_notification: {err}",
            "error",
            exc=err,
        )
        return None


async def create_security_change_notification(
    user_id: int,
    websocket_manager: websocket_manager.WebSocketManager,
    change_type: str,
    db: Session | None = None,
) -> notifications_schema.NotificationRead | None:
    """Notify user about an important security change."""
    try:
        return await _create_and_notify(
            notifications_schema.NotificationCreate(
                user_id=user_id,
                type=notifications_constants.NotificationType.SECURITY_CHANGE,
                options={"change_type": change_type},
            ),
            "SECURITY_CHANGE_NOTIFICATION",
            user_id,
            websocket_manager,
            db,
        )
    except Exception as err:
        core_logger.print_to_log(
            f"Error in create_security_change_notification: {err}",
            "error",
            exc=err,
        )
        return None


async def create_gear_component_worn_notification(
    user_id: int,
    gear_id: int,
    gear_name: str,
    component_id: int,
    component_name: str,
    component_type: str,
    percent_used: float,
    websocket_manager: websocket_manager.WebSocketManager,
    db: Session | None = None,
) -> notifications_schema.NotificationRead | None:
    """Notify user that a gear component is almost worn out."""
    try:
        return await _create_and_notify(
            notifications_schema.NotificationCreate(
                user_id=user_id,
                type=notifications_constants.NotificationType.GEAR_COMPONENT_WORN,
                options={
                    "gear_id": gear_id,
                    "gear_name": gear_name,
                    "gear_component_id": component_id,
                    "component_name": component_name,
                    "component_type": component_type,
                    "percent_used": round(percent_used, 1),
                },
            ),
            "GEAR_COMPONENT_WORN_NOTIFICATION",
            user_id,
            websocket_manager,
            db,
        )
    except Exception as err:
        core_logger.print_to_log(
            f"Error in create_gear_component_worn_notification: {err}",
            "error",
            exc=err,
        )
        return None


async def create_comment_mention_notifications(
    activity_owner_id: int,
    commenter_id: int,
    activity_id: int,
    comment_id: int,
    content: str,
    ws_manager: websocket_manager.WebSocketManager,
    db: Session,
) -> None:
    """Notify users mentioned as @username in a comment."""
    import re

    usernames = {m.lower() for m in re.findall(r"@([A-Za-z0-9_.-]{1,50})", content or "")}
    if not usernames:
        return
    for username in usernames:
        try:
            mentioned = await run_in_threadpool(users_crud.get_user_by_username, username, db)
            if mentioned is None:
                continue
            mentioned_id = int(mentioned.id)
            if mentioned_id in {commenter_id, activity_owner_id}:
                continue
            await _create_and_notify(
                notifications_schema.NotificationCreate(
                    user_id=mentioned_id,
                    type=notifications_constants.NotificationType.NEW_COMMENT_MENTION,
                    options={
                        "activity_id": activity_id,
                        "comment_id": comment_id,
                        "commenter_id": commenter_id,
                        "user_name": getattr(mentioned, "name", None),
                    },
                ),
                "NEW_COMMENT_MENTION_NOTIFICATION",
                mentioned_id,
                ws_manager,
                db,
            )
        except Exception as err:
            core_logger.print_to_log(f"Comment mention notification skipped: {err}", "warning")


def send_follower_activity_digests() -> None:
    """Daily digest: notify users about completed activities from followed users."""
    from datetime import datetime, timedelta, timezone

    from sqlalchemy import func, select

    import followers.models as followers_models
    import activities.activity.models as activity_models

    db = SessionLocal()
    try:
        since = datetime.now(timezone.utc) - timedelta(hours=24)
        rows = db.execute(
            select(followers_models.Follower.follower_id, func.count(activity_models.Activity.id))
            .join(
                activity_models.Activity,
                activity_models.Activity.user_id == followers_models.Follower.following_id,
            )
            .where(
                followers_models.Follower.is_accepted.is_(True),
                activity_models.Activity.created_at >= since,
            )
            .group_by(followers_models.Follower.follower_id)
        ).all()
        ws_manager = websocket_manager.get_websocket_manager()
        import asyncio

        for follower_id, count in rows:
            if not count:
                continue
            try:
                coro = _create_and_notify(
                    notifications_schema.NotificationCreate(
                        user_id=int(follower_id),
                        type=notifications_constants.NotificationType.FOLLOWER_ACTIVITY_DIGEST,
                        options={"count": int(count), "hours": 24},
                    ),
                    "FOLLOWER_ACTIVITY_DIGEST_NOTIFICATION",
                    int(follower_id),
                    ws_manager,
                    db,
                )
                try:
                    asyncio.get_running_loop()
                except RuntimeError:
                    asyncio.run(coro)
                else:
                    # Should not happen in scheduler thread normally, but be safe.
                    asyncio.run_coroutine_threadsafe(coro, asyncio.get_running_loop())
            except Exception as err:
                core_logger.print_to_log(f"Follower digest skipped: {err}", "warning")
    except Exception as err:
        core_logger.print_to_log(f"Follower digest job failed: {err}", "error", exc=err)
    finally:
        db.close()


def send_backup_needed_notifications() -> None:
    """Notify users whose mobile backup is missing or stale."""
    from datetime import datetime, timedelta, timezone

    from sqlalchemy import select

    import users.users.models as users_models
    import mobile_backup.models as mobile_backup_models
    import notifications.models as notifications_models

    db = SessionLocal()
    try:
        cutoff = datetime.now(timezone.utc) - timedelta(days=7)
        users = db.execute(select(users_models.Users.id).where(users_models.Users.active.is_(True))).scalars().all()
        ws_manager = websocket_manager.get_websocket_manager()
        import asyncio

        for user_id in users:
            try:
                backup = db.execute(
                    select(mobile_backup_models.UserMobileBackup).where(
                        mobile_backup_models.UserMobileBackup.user_id == user_id
                    )
                ).scalar_one_or_none()
            except Exception:
                backup = None
            needs = backup is None or (backup.updated_at and backup.updated_at < cutoff)
            if not needs:
                continue
            existing = db.execute(
                select(notifications_models.Notification).where(
                    notifications_models.Notification.user_id == user_id,
                    notifications_models.Notification.type == notifications_constants.NotificationType.BACKUP_NEEDED,
                ).order_by(notifications_models.Notification.created_at.desc())
            ).scalars().first()
            if existing and existing.created_at and existing.created_at >= cutoff:
                continue
            try:
                coro = _create_and_notify(
                    notifications_schema.NotificationCreate(
                        user_id=int(user_id),
                        type=notifications_constants.NotificationType.BACKUP_NEEDED,
                        options={"days": 7},
                    ),
                    "BACKUP_NEEDED_NOTIFICATION",
                    int(user_id),
                    ws_manager,
                    db,
                )
                try:
                    asyncio.get_running_loop()
                except RuntimeError:
                    asyncio.run(coro)
                else:
                    asyncio.run_coroutine_threadsafe(coro, asyncio.get_running_loop())
            except Exception as err:
                core_logger.print_to_log(f"Backup needed notification skipped: {err}", "warning")
    except Exception as err:
        core_logger.print_to_log(f"Backup needed job failed: {err}", "error", exc=err)
    finally:
        db.close()
