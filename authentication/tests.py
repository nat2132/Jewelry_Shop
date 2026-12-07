from django.test import TestCase
from django.urls import reverse

from authentication.models import CustomUser


class SignupTests(TestCase):
    def test_signup_creates_active_account_and_signs_in(self):
        response = self.client.post(
            reverse('user_signup'),
            {
                'username': 'newuser',
                'fname': 'New User',
                'email': 'newuser@example.com',
                'password': 'secret123',
                'confirm_password': 'secret123',
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        user = CustomUser.objects.get(username='newuser')
        self.assertTrue(user.is_active)
        self.assertFalse(user.is_admin)
        self.assertEqual(user.first_name, 'New User')
        self.assertTrue(user.check_password('secret123'))

        # The customer is signed in immediately, no email step.
        self.assertEqual(
            self.client.session.get('_auth_user_id'), str(user.pk)
        )
        self.assertContains(response, 'successfully logged in')

    def test_signup_rejects_duplicate_username(self):
        CustomUser.objects.create_user('taken', 'taken@example.com', 'secret123')
        response = self.client.post(
            reverse('user_signup'),
            {
                'username': 'taken',
                'fname': 'Other',
                'email': 'other@example.com',
                'password': 'secret123',
                'confirm_password': 'secret123',
            },
            follow=True,
        )
        self.assertContains(response, 'Username already exists!')
        self.assertFalse(CustomUser.objects.filter(email='other@example.com').exists())

    def test_signup_rejects_password_mismatch(self):
        response = self.client.post(
            reverse('user_signup'),
            {
                'username': 'mismatch',
                'fname': 'Mismatch',
                'email': 'mismatch@example.com',
                'password': 'secret123',
                'confirm_password': 'different1',
            },
            follow=True,
        )
        self.assertContains(response, 'Passwords didn&#x27;t match!')
        self.assertFalse(CustomUser.objects.filter(username='mismatch').exists())


class PasswordResetTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            'resetuser', 'reset@example.com', 'oldpass123'
        )
        self.user.is_active = True
        self.user.save()

    def test_password_reset_without_email(self):
        response = self.client.post(
            reverse('password_reset'),
            {
                'username': 'resetuser',
                'email': 'reset@example.com',
                'password': 'brandnew123',
                'confirm_password': 'brandnew123',
            },
            follow=True,
        )
        self.assertContains(response, 'Your password has been reset')
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('brandnew123'))

        # The new password signs in.
        login_response = self.client.post(
            reverse('user_signin'),
            {'username': 'resetuser', 'password': 'brandnew123'},
            follow=True,
        )
        self.assertEqual(login_response.status_code, 200)
        self.assertEqual(
            self.client.session.get('_auth_user_id'), str(self.user.pk)
        )

    def test_password_reset_rejects_wrong_email(self):
        response = self.client.post(
            reverse('password_reset'),
            {
                'username': 'resetuser',
                'email': 'wrong@example.com',
                'password': 'brandnew123',
                'confirm_password': 'brandnew123',
            },
            follow=True,
        )
        self.assertContains(response, 'No customer account matches')
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('oldpass123'))


class AdminSignupTests(TestCase):
    def test_admin_signup_is_active_and_signed_in(self):
        response = self.client.post(
            reverse('admin_signup'),
            {
                'username': 'admin1',
                'fname': 'Store Admin',
                'email': 'admin1@example.com',
                'password': 'secret123',
                'confirm_password': 'secret123',
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        admin = CustomUser.objects.get(username='admin1')
        self.assertTrue(admin.is_active)
        self.assertTrue(admin.is_admin)
        self.assertEqual(self.client.session.get('_auth_user_id'), str(admin.pk))
