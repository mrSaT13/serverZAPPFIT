"""FCM push delivery helpers.

Firebase Admin SDK is imported lazily so the server still starts when no
credentials have been configured yet.
"""

import json
import os
from typing import Any

import core.cryptography as core_cryptography
import core.database as core_database
import core.logger as core_logger
import notifications.constants as notifications_constants
import push.crud as push_crud
from sqlalchemy.orm import Session

_firebase_app: Any = None

_TITLES: dict[int, tuple[str, str]] = {
    notifications_constants.NotificationType.NEW_ACTIVITY: (
        "Новая активность",
        "Новая тренировка добавлена в ленту",
    ),
    notifications_constants.NotificationType.DUPLICATE_ACTIVITY: (
        "Дубликат активности",
        "Обнаружен дубликат тренировки",
    ),
    notifications_constants.NotificationType.NEW_COMMENT: (
        "Новый комментарий",
        "Кто-то прокомментировал вашу активность",
    ),
    notifications_constants.NotificationType.NEW_COMMENT_MENTION: (
        "Упоминание в комментарии",
        "Вас упомянули в комментарии",
    ),
    notifications_constants.NotificationType.NEW_FOLLOWER_REQUEST: (
        "Запрос на подписку",
        "Пользователь хочет подписаться на вас",
    ),
    notifications_constants.NotificationType.NEW_FOLLOWER_REQUEST_ACCEPTED: (
        "Подписка принята",
        "Пользователь принял вашу подписку",
    ),
    notifications_constants.NotificationType.FOLLOWER_ACTIVITY_DIGEST: (
        "Активность подписок",
        "Есть новые тренировки у подписок",
    ),
    notifications_constants.NotificationType.GARMIN_TOKEN_EXPIRED: (
        "Garmin",
        "Переподключите Garmin Connect в настройках",
    ),
    notifications_constants.NotificationType.PERSONAL_RECORD: (
        "Личный рекорд",
        "Вы установили новый личный рекорд",
    ),
    notifications_constants.NotificationType.GOAL_ACHIEVED: (
        "Цель достигнута",
        "Вы достигли цели",
    ),
    notifications_constants.NotificationType.PLANNED_WORKOUT_REMINDER: (
        "Напоминание о тренировке",
        "Скоро запланированная тренировка",
    ),
    notifications_constants.NotificationType.MISSED_WORKOUT: (
        "Пропущенная тренировка",
        "Запланированная тренировка не выполнена",
    ),
    notifications_constants.NotificationType.COMPETITION_PREP_REMINDER: (
        "Подготовка к соревнованию",
        "Напоминание о подготовке к соревнованию",
    ),
    notifications_constants.NotificationType.GEAR_MAINTENANCE_DUE: (
        "Обслуживание снаряжения",
        "Снаряжение требует обслуживания",
    ),
    notifications_constants.NotificationType.GEAR_COMPONENT_WORN: (
        "Деталь изношена",
        "Пора заменить деталь снаряжения",
    ),
    notifications_constants.NotificationType.BACKUP_NEEDED: (
        "Резервная копия",
        "Давно не создавалась резервная копия данных",
    ),
    notifications_constants.NotificationType.NEW_LOGIN_SESSION: (
        "Новый вход в аккаунт",
        "Выполнен вход с нового устройства",
    ),
    notifications_constants.NotificationType.SECURITY_CHANGE: (
        "Безопасность аккаунта",
        "Важное изменение безопасности",
    ),
    notifications_constants.NotificationType.ADMIN_NEW_SIGN_UP_APPROVAL_REQUEST: (
        "Новая заявка",
        "Заявка на регистрацию ожидает подтверждения",
    ),
}


def _credentials_dict(db: Session) -> dict[str, Any] | None:
    env_json = os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON")
    if env_json:
        try:
            return json.loads(env_json)
        except json.JSONDecodeError:
            core_logger.print_to_log("Invalid FIREBASE_SERVICE_ACCOUNT_JSON", "error")
            return None

    row = push_crud.get_credential(db)
    if row is None:
        return None
    plaintext = core_cryptography.decrypt_token_fernet(row.ciphertext)
    if not plaintext:
        return None
    try:
        return json.loads(plaintext)
    except json.JSONDecodeError:
        return None


def _get_messaging(db: Session) -> Any:
    global _firebase_app
    if _firebase_app is not None:
        import firebase_admin.messaging as firebase_messaging

        return firebase_messaging

    credentials_data = _credentials_dict(db)
    if credentials_data is None:
        return None

    try:
        import firebase_admin
        import firebase_admin.credentials as firebase_credentials
        import firebase_admin.messaging as firebase_messaging
    except ImportError:
        core_logger.print_to_log("firebase-admin is not installed", "error")
        return None

    try:
        cred = firebase_credentials.Certificate(credentials_data)
        _firebase_app = firebase_admin.initialize_app(cred)
    except Exception as err:
        core_logger.print_to_log(f"Firebase init failed: {err}", "error")
        return None
    return firebase_messaging


def send_push_notification(
    user_id: int,
    notification_type: int,
    options: dict[str, Any] | None,
    notification_id: int,
    db: Session | None = None,
) -> dict[str, Any]:
    """Best-effort FCM delivery. Never raises into the notification flow."""
    own_db = db is None
    session = db if db is not None else core_database.SessionLocal()
    result: dict[str, Any] = {
        "configured": False,
        "tokens": 0,
        "sent": 0,
        "failed": 0,
        "error": None,
    }
    try:
        messaging = _get_messaging(session)
        if messaging is None:
            result["configured"] = _credentials_dict(session) is not None
            result["error"] = (
                "Firebase credentials missing or invalid"
                if not result["configured"]
                else "Firebase init failed"
            )
            return result
        result["configured"] = True

        tokens = push_crud.get_user_tokens(user_id, session)
        result["tokens"] = len(tokens)
        if not tokens:
            result["error"] = "No registered device tokens for user"
            return result

        opts = options or {}
        title, body = _TITLES.get(notification_type, ("ZAPFIT", "Новое уведомление"))
        user_name = opts.get("user_name")
        if notification_type == notifications_constants.NotificationType.GEAR_COMPONENT_WORN:
            comp = opts.get("component_name") or opts.get("component_type") or "деталь"
            gear = opts.get("gear_name") or "снаряжение"
            body = f"{comp} ({gear}) — пора заменить"
        elif notification_type == notifications_constants.NotificationType.GEAR_MAINTENANCE_DUE:
            gear = opts.get("gear_name") or "Снаряжение"
            body = f"{gear}: требуется обслуживание"
        elif notification_type == notifications_constants.NotificationType.PERSONAL_RECORD:
            body = str(opts.get("message") or body)
        elif notification_type == notifications_constants.NotificationType.GOAL_ACHIEVED:
            body = str(opts.get("message") or body)
        elif notification_type == notifications_constants.NotificationType.BACKUP_NEEDED:
            body = str(opts.get("message") or body)
        elif notification_type == notifications_constants.NotificationType.SECURITY_CHANGE:
            changes = {
                "password_changed": "Пароль аккаунта был изменён",
                "mfa_enabled": "MFA включена",
                "mfa_disabled": "MFA отключена",
                "api_key_created": "Создан новый API-ключ",
                "api_key_revoked": "API-ключ отозван",
                "api_key_deleted": "API-ключ удалён",
            }
            body = changes.get(str(opts.get("change_type")), body)
        elif notification_type == notifications_constants.NotificationType.NEW_LOGIN_SESSION:
            device = " ".join(
                str(opts.get(k))
                for k in ("device_type", "operating_system", "browser")
                if opts.get(k)
            ).strip()
            body = f"Вход: {device}" if device else body
        elif notification_type == notifications_constants.NotificationType.NEW_COMMENT_MENTION:
            if isinstance(user_name, str) and user_name:
                body = f"{user_name} упомянул(а) вас в комментарии"
        elif notification_type == notifications_constants.NotificationType.FOLLOWER_ACTIVITY_DIGEST:
            count = opts.get("count")
            if isinstance(count, int) and count > 0:
                body = f"{count} новых завершённых тренировок у подписок"
        elif isinstance(user_name, str) and user_name:
            body = f"{user_name}: {body}"

        for token in tokens:
            try:
                messaging.send(
                    messaging.Message(
                        notification=messaging.Notification(title=title, body=body),
                        data={
                            "notificationId": str(notification_id),
                            "type": str(notification_type),
                        },
                        token=token,
                    )
                )
                result["sent"] += 1
            except Exception as err:
                name = type(err).__name__
                if name in {"UnregisteredError", "NotFoundError"}:
                    push_crud.delete_invalid_token(token, session)
                else:
                    core_logger.print_to_log(f"FCM send failed: {err}", "error")
                    result["failed"] += 1
                    result["error"] = str(err)
    except Exception as err:
        core_logger.print_to_log(f"FCM push skipped: {err}", "error")
        result["error"] = str(err)
    finally:
        if own_db:
            session.close()
    return result
