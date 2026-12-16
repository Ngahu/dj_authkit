from __future__ import absolute_import, unicode_literals

import structlog
from celery import shared_task

from dj_authkit.apps.account_invitations.models import AccountInvitation
from dj_authkit.apps.account_invitations.services import AccountInvitationService

logger = structlog.get_logger()


@shared_task(
    name="dj_authkit.apps.account_invitations.tasks.cleanup_expired_invitations",
    bind=True,
)
def cleanup_expired_invitations(self):
    try:
        AccountInvitationService.cleanup_expired_invitations()

    except Exception as er:
        logger.exception("cleanup_expired_invitations.error", error=er)
        raise


@shared_task(
    name="dj_authkit.apps.account_invitations.tasks.send_invitation_notification",
    bind=True,
)
def send_invitation_notification(self, invitation_id: str, invitation_link: str):
    try:
        invite = AccountInvitation.objects.get(invitation_id=invitation_id)

        if invite.email:
            AccountInvitationService().send_invitation_email(
                invitation=invite, invitation_link=invitation_link
            )
            logger.info(
                "send_invitation_notification.email", invitation_id=invitation_id
            )

    except Exception as er:
        logger.exception("send_invitation_notification.error", error=er)
        raise


@shared_task(
    name="dj_authkit.apps.account_invitations.tasks.cleanup_invitations",
    bind=True,
)
def cleanup_invitations(self):
    try:
        logger.info("cleanup_invitations.started")
        AccountInvitationService.cleanup_invitations()

    except Exception as er:
        logger.exception("cleanup_invitations.error", error=er)
        raise
