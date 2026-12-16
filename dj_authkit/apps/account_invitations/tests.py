from datetime import timedelta

from django.contrib.auth.models import Group
from django.test import TestCase, override_settings
from django.utils import timezone

from dj_authkit.apps.account_invitations.models import AccountInvitation
from dj_authkit.apps.account_invitations.services import AccountInvitationService


class CleanupExpiredInvitationsTests(TestCase):
    def _create(self, n, status, expires_at):
        return AccountInvitation.objects.create(
            email=f"user{n}@example.com",
            token=f"tok-{n}",
            status=status,
            expires_at=expires_at,
        )

    def test_pending_past_expires_becomes_expired_and_returns_1(self):
        inv = self._create(
            1,
            AccountInvitation.Status.PENDING,
            timezone.now() - timedelta(hours=1),
        )

        result = AccountInvitationService.cleanup_expired_invitations()

        self.assertEqual(result, 1)
        inv.refresh_from_db()
        self.assertEqual(inv.status, AccountInvitation.Status.EXPIRED)

    def test_pending_future_expires_stays_pending(self):
        inv = self._create(
            2,
            AccountInvitation.Status.PENDING,
            timezone.now() + timedelta(hours=1),
        )

        result = AccountInvitationService.cleanup_expired_invitations()

        self.assertEqual(result, 0)
        inv.refresh_from_db()
        self.assertEqual(inv.status, AccountInvitation.Status.PENDING)

    def test_accepted_with_past_expires_unchanged(self):
        inv = self._create(
            3,
            AccountInvitation.Status.ACCEPTED,
            timezone.now() - timedelta(hours=1),
        )

        result = AccountInvitationService.cleanup_expired_invitations()

        self.assertEqual(result, 0)
        inv.refresh_from_db()
        self.assertEqual(inv.status, AccountInvitation.Status.ACCEPTED)

    def test_cancelled_with_past_expires_unchanged(self):
        inv = self._create(
            4,
            AccountInvitation.Status.CANCELLED,
            timezone.now() - timedelta(hours=1),
        )

        result = AccountInvitationService.cleanup_expired_invitations()

        self.assertEqual(result, 0)
        inv.refresh_from_db()
        self.assertEqual(inv.status, AccountInvitation.Status.CANCELLED)

    def test_nothing_to_do_returns_0(self):
        result = AccountInvitationService.cleanup_expired_invitations()

        self.assertEqual(result, 0)


class CleanupInvitationsTests(TestCase):
    def _create(self, n, status, expires_at):
        return AccountInvitation.objects.create(
            email=f"user{n}@example.com",
            token=f"tok-{n}",
            status=status,
            expires_at=expires_at,
        )

    def test_expired_rows_deleted_and_returns_deleted_count(self):
        inv1 = self._create(
            1,
            AccountInvitation.Status.EXPIRED,
            timezone.now() - timedelta(hours=1),
        )
        inv2 = self._create(
            2,
            AccountInvitation.Status.EXPIRED,
            timezone.now() - timedelta(hours=1),
        )

        result = AccountInvitationService.cleanup_invitations()

        self.assertEqual(result, 2)
        self.assertFalse(AccountInvitation.objects.filter(pk=inv1.pk).exists())
        self.assertFalse(AccountInvitation.objects.filter(pk=inv2.pk).exists())

    def test_pending_past_expires_not_deleted(self):
        inv = self._create(
            3,
            AccountInvitation.Status.PENDING,
            timezone.now() - timedelta(hours=1),
        )

        result = AccountInvitationService.cleanup_invitations()

        self.assertEqual(result, 0)
        self.assertTrue(AccountInvitation.objects.filter(pk=inv.pk).exists())
        inv.refresh_from_db()
        self.assertEqual(inv.status, AccountInvitation.Status.PENDING)

    def test_second_consecutive_call_returns_0(self):
        self._create(
            4,
            AccountInvitation.Status.EXPIRED,
            timezone.now() - timedelta(hours=1),
        )

        first = AccountInvitationService.cleanup_invitations()
        second = AccountInvitationService.cleanup_invitations()

        self.assertEqual(first, 1)
        self.assertEqual(second, 0)


class InvitationExpiryTests(TestCase):
    def setUp(self):
        self.role = Group.objects.create(name="test-role")

    def _assert_delta_hours(self, invitation, hours):
        delta = invitation.expires_at - invitation.created_at
        self.assertGreaterEqual(delta, timedelta(hours=hours, minutes=-1))
        self.assertLessEqual(delta, timedelta(hours=hours, minutes=1))

    @override_settings(DJ_AUTHKIT_ACCOUNT_INVITATION_EXPIRY_HOURS=48)
    def test_service_honours_setting(self):
        invitation = AccountInvitationService.create_invitation(
            email="service-setting@example.com", role=self.role
        )
        self._assert_delta_hours(invitation, 48)

    @override_settings(DJ_AUTHKIT_ACCOUNT_INVITATION_EXPIRY_HOURS=48)
    def test_model_honours_setting(self):
        invitation = AccountInvitation.create_invitation(
            email="model-setting@example.com", role=self.role
        )
        self._assert_delta_hours(invitation, 48)

    @override_settings(DJ_AUTHKIT_ACCOUNT_INVITATION_EXPIRY_HOURS=48)
    def test_service_explicit_expiry_wins_over_setting(self):
        invitation = AccountInvitationService.create_invitation(
            email="service-explicit@example.com", role=self.role, expiry_hours=1
        )
        self._assert_delta_hours(invitation, 1)

    @override_settings(DJ_AUTHKIT_ACCOUNT_INVITATION_EXPIRY_HOURS=48)
    def test_model_explicit_expiry_wins_over_setting(self):
        invitation = AccountInvitation.create_invitation(
            email="model-explicit@example.com", role=self.role, expiry_hours=1
        )
        self._assert_delta_hours(invitation, 1)

    def test_default_expiry_is_24_hours(self):
        invitation = AccountInvitationService.create_invitation(
            email="default-expiry@example.com", role=self.role
        )
        self._assert_delta_hours(invitation, 24)

    @override_settings(DJ_AUTHKIT_ACCOUNT_INVITATION_EXPIRY_HOURS="48")
    def test_string_setting_tolerated(self):
        invitation = AccountInvitationService.create_invitation(
            email="string-setting@example.com", role=self.role
        )
        self._assert_delta_hours(invitation, 48)
