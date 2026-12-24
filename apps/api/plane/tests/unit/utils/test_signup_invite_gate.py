# Copyright (c) 2023-present Plane Software, Inc. and contributors
# SPDX-License-Identifier: AGPL-3.0-only
# See the LICENSE file for details.

"""
Unit tests for the sign-up gate in Adapter.__check_signup.

A pending workspace invite lets a new account past ENABLE_SIGNUP and
ENABLE_EMAIL_SIGNUP only when the sign-up proves the address is the invitee's:
a magic code or OAuth/OIDC sign-up does so by itself, a password sign-up has to
carry the invite link's token in next_path.
"""

from unittest import mock

import pytest

from plane.authentication.adapter import base
from plane.authentication.adapter.base import Adapter
from plane.authentication.adapter.credential import CredentialAdapter
from plane.authentication.adapter.error import AuthenticationException
from plane.authentication.adapter.oauth import OauthAdapter
from plane.db.models import WorkspaceMemberInvite

INVITED = "invited@example.com"
UNINVITED = "nobody@example.com"
TOKEN = "invite-token"

FLAGS_WITH_A_CLOSED_GATE = [("0", "1"), ("1", "0"), ("0", "0")]


@pytest.fixture
def invite(workspace):
    return WorkspaceMemberInvite.objects.create(workspace=workspace, email=INVITED, token=TOKEN, role=15)


def check_signup(adapter_class, email, *, autoset, signup, email_signup, token=None):
    """Run the gate for a new account.

    :param adapter_class: adapter base class of the provider being used
    :param autoset: whether the provider sets the password itself (magic code, OAuth/OIDC)
    :param token: invite token carried by next_path, if any
    :return: True when the account may be created
    :raises AuthenticationException: when sign-up is refused
    """
    adapter = adapter_class.__new__(adapter_class)
    adapter.logger = mock.Mock()
    adapter.user_data = {"email": email, "user": {"is_password_autoset": autoset}}
    next_path = f"/workspace-invitations/?token={token}" if token else ""
    adapter.request = mock.Mock(POST={"next_path": next_path})
    with mock.patch.object(base, "get_configuration_value", return_value=(signup, email_signup)):
        return Adapter._Adapter__check_signup(adapter, email)


@pytest.mark.unit
@pytest.mark.django_db
class TestSignupInviteGate:
    @pytest.mark.parametrize("signup,email_signup", FLAGS_WITH_A_CLOSED_GATE)
    @pytest.mark.parametrize("adapter_class", [OauthAdapter, CredentialAdapter])
    def test_invitee_passes_with_oidc_or_magic_code(self, invite, adapter_class, signup, email_signup):
        assert check_signup(adapter_class, INVITED, autoset=True, signup=signup, email_signup=email_signup) is True

    @pytest.mark.parametrize("signup,email_signup", FLAGS_WITH_A_CLOSED_GATE)
    def test_invitee_passes_with_password_and_invite_token(self, invite, signup, email_signup):
        assert (
            check_signup(
                CredentialAdapter, INVITED, autoset=False, signup=signup, email_signup=email_signup, token=TOKEN
            )
            is True
        )

    @pytest.mark.parametrize("token", [None, "wrong-token"])
    @pytest.mark.parametrize("signup,email_signup", FLAGS_WITH_A_CLOSED_GATE)
    def test_invitee_is_refused_with_password_and_no_valid_token(self, invite, signup, email_signup, token):
        with pytest.raises(AuthenticationException):
            check_signup(
                CredentialAdapter, INVITED, autoset=False, signup=signup, email_signup=email_signup, token=token
            )

    def test_uninvited_oidc_sign_up_ignores_the_email_flag(self):
        assert check_signup(OauthAdapter, UNINVITED, autoset=True, signup="1", email_signup="0") is True

    def test_uninvited_oidc_sign_up_is_refused_when_sign_up_is_off(self):
        with pytest.raises(AuthenticationException):
            check_signup(OauthAdapter, UNINVITED, autoset=True, signup="0", email_signup="1")

    @pytest.mark.parametrize("autoset", [True, False])
    def test_uninvited_email_sign_up_is_refused_when_email_sign_up_is_off(self, autoset):
        with pytest.raises(AuthenticationException):
            check_signup(CredentialAdapter, UNINVITED, autoset=autoset, signup="1", email_signup="0")

    def test_uninvited_password_sign_up_passes_when_both_flags_are_on(self):
        assert check_signup(CredentialAdapter, UNINVITED, autoset=False, signup="1", email_signup="1") is True
