"""Constants for notification-related modules."""

from enum import IntEnum


class NotificationType(IntEnum):
    """
    Enumeration of notification types.

    Attributes:
        NEW_ACTIVITY: New activity notification.
        DUPLICATE_ACTIVITY: Duplicate activity notification.
        NEW_COMMENT: New comment notification.
        NEW_COMMENT_MENTION: Reply/mention in activity comment.
        NEW_FOLLOWER_REQUEST: New follower request notification.
        NEW_FOLLOWER_REQUEST_ACCEPTED: Follower request accepted notification.
        FOLLOWER_ACTIVITY_DIGEST: Digest of followed users' activities.
        GARMIN_TOKEN_EXPIRED: Garmin token expired notification.
        PERSONAL_RECORD: Personal record achieved.
        GOAL_ACHIEVED: User goal achieved.
        PLANNED_WORKOUT_REMINDER: Upcoming planned workout reminder.
        MISSED_WORKOUT: Missed planned workout reminder.
        COMPETITION_PREP_REMINDER: Competition preparation reminder.
        GEAR_MAINTENANCE_DUE: Gear maintenance threshold reached.
        GEAR_COMPONENT_WORN: Gear component almost worn out.
        BACKUP_NEEDED: Backup reminder.
        NEW_LOGIN_SESSION: New login/session from a device.
        SECURITY_CHANGE: Important security change.
        ADMIN_NEW_SIGN_UP_APPROVAL_REQUEST: Admin sign-up approval request
            notification.
    """

    NEW_ACTIVITY = 1
    DUPLICATE_ACTIVITY = 2
    NEW_COMMENT = 3
    NEW_COMMENT_MENTION = 4
    NEW_FOLLOWER_REQUEST = 11
    NEW_FOLLOWER_REQUEST_ACCEPTED = 12
    FOLLOWER_ACTIVITY_DIGEST = 13
    GARMIN_TOKEN_EXPIRED = 21
    PERSONAL_RECORD = 31
    GOAL_ACHIEVED = 32
    PLANNED_WORKOUT_REMINDER = 41
    MISSED_WORKOUT = 42
    COMPETITION_PREP_REMINDER = 43
    GEAR_MAINTENANCE_DUE = 51
    GEAR_COMPONENT_WORN = 52
    BACKUP_NEEDED = 61
    NEW_LOGIN_SESSION = 71
    SECURITY_CHANGE = 72
    ADMIN_NEW_SIGN_UP_APPROVAL_REQUEST = 101


NOTIFICATION_CATEGORIES: dict[int, str] = {
    NotificationType.NEW_ACTIVITY: "social",
    NotificationType.DUPLICATE_ACTIVITY: "service",
    NotificationType.NEW_COMMENT: "social",
    NotificationType.NEW_COMMENT_MENTION: "social",
    NotificationType.NEW_FOLLOWER_REQUEST: "social",
    NotificationType.NEW_FOLLOWER_REQUEST_ACCEPTED: "social",
    NotificationType.FOLLOWER_ACTIVITY_DIGEST: "social",
    NotificationType.GARMIN_TOKEN_EXPIRED: "service",
    NotificationType.PERSONAL_RECORD: "training",
    NotificationType.GOAL_ACHIEVED: "training",
    NotificationType.PLANNED_WORKOUT_REMINDER: "training",
    NotificationType.MISSED_WORKOUT: "training",
    NotificationType.COMPETITION_PREP_REMINDER: "training",
    NotificationType.GEAR_MAINTENANCE_DUE: "gear",
    NotificationType.GEAR_COMPONENT_WORN: "gear",
    NotificationType.BACKUP_NEEDED: "service",
    NotificationType.NEW_LOGIN_SESSION: "security",
    NotificationType.SECURITY_CHANGE: "security",
    NotificationType.ADMIN_NEW_SIGN_UP_APPROVAL_REQUEST: "service",
}


def notification_category(notification_type: int) -> str | None:
    """Return preference category for a notification type."""
    try:
        return NOTIFICATION_CATEGORIES.get(NotificationType(notification_type))
    except Exception:
        return NOTIFICATION_CATEGORIES.get(notification_type)
