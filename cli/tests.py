import datetime
import os
import shutil
import tempfile

import jwt


from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import override_settings

from cli.utils_tests import EpicEventsTestCase, PASSWORD
from cli.utils_token_mixin import JWTTokenMixin, TOKEN_SECRET_KEY


UserModel = get_user_model()


class FakeCommand(JWTTokenMixin):
    """
    Double de test du mixin de jeton.

    Le mixin est conçu pour être greffé sur une BaseCommand Django : il
    écrit sur self.stdout et, dès qu'un jeton est invalide, il relance un
    dialogue de connexion au clavier. Ce double remplace login() par une
    version silencieuse qui compte ses appels.

    relogin_user simule une reconnexion réussie. C'est indispensable sur
    le chemin du jeton invalide : verify_token() y rappelle get_user(),
    qui rappelle verify_token()... La récursion ne s'arrête que lorsqu'un
    jeton valide devient enfin disponible.
    """

    def __init__(self, relogin_user=None):
        self.login_calls = 0
        self.relogin_user = relogin_user

    def login(self):
        self.login_calls += 1

        if self.relogin_user is not None:
            self.token = self.generate_token(
              self.relogin_user.pk, self.relogin_user.email
            )


class JWTTokenTestCase(EpicEventsTestCase):
    """
    Socle commun des tests de jeton.

    Redirige settings.JWT_PATH vers un fichier temporaire, détruit à la
    fin de chaque test, afin que la suite ne touche jamais au vrai
    cli/token.txt. addCleanup garantit ce nettoyage même si le test échoue.
    """

    def setUp(self):
        token_dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, token_dir, True)

        override = override_settings(
          JWT_PATH=os.path.join(token_dir, "token.txt"))
        override.enable()
        self.addCleanup(override.disable)

        self.employee = self.create_employee()
        self.user = self.employee.user


class GenerateTokenTests(JWTTokenTestCase):
    """Tests de la génération du jeton"""

    def test_token_carries_the_user_identity(self):
        command = FakeCommand()

        token = command.generate_token(
          self.user.pk, self.user.email)
        payload = jwt.decode(
          token, TOKEN_SECRET_KEY, algorithms=["HS256"])

        self.assertEqual(payload["user_id"], self.user.pk)
        self.assertEqual(payload["email"], self.user.email)

    def test_token_expires_after_one_hour(self):
        command = FakeCommand()

        token = command.generate_token(
          self.user.pk, self.user.email)
        payload = jwt.decode(
          token, TOKEN_SECRET_KEY, algorithms=["HS256"])

        self.assertEqual(payload["exp"] - payload["iat"], 3600)

    def test_token_is_written_to_configured_file(self):
        command = FakeCommand()

        token = command.generate_token(
          self.user.pk, self.user.email)

        with open(settings.JWT_PATH) as file:
            self.assertEqual(file.read(), token)

    def test_invalid_arguments_are_refused(self):
        command = FakeCommand()

        for user_id, email in ((str(self.user.pk), self.user.email),
                               (self.user.pk, ""),
                               (self.user.pk, None)):
            with self.subTest(user_id=user_id, email=email):
                with self.assertRaises(ValueError):
                    command.generate_token(user_id, email)


class VerifyTokenTests(JWTTokenTestCase):
    """Tests de la validation du jeton."""

    def test_a_valid_token_fills_the_payload(self):
        command = FakeCommand()
        command.token = command.generate_token(
          self.user.pk, self.user.email)

        self.assertTrue(command.verify_token())
        self.assertEqual(
          command.payload["user_id"], self.user.pk)
        self.assertEqual(command.login_calls, 0)

    def test_an_expired_token_triggers_a_new_login(self):
        command = FakeCommand(relogin_user=self.user)
        command.token = command.generate_token(
          self.user.pk, self.user.email, expires_data=datetime.timedelta(seconds=-10))

        command.verify_token()

        self.assertEqual(command.login_calls, 1)
        self.assertEqual(command.user, self.user)

    def test_a_token_signed_with_another_key_is_refused(self):
        command = FakeCommand(relogin_user=self.user)
        command.token = jwt.encode(
          {"user_id": self.user.pk, "email": self.user.email},
          "une-autre-cle-secrete", algorithm="HS256")

        command.verify_token()

        self.assertEqual(command.login_calls, 1)

    def test_an_empty_token_triggers_a_login(self):
        command = FakeCommand(relogin_user=self.user)
        command.token = ""

        command.verify_token()

        self.assertEqual(command.login_calls, 1)


class GetUserTests(JWTTokenTestCase):
    """
    Tests de la résolution de l'utilisateur porté par le jeton.
    """

    def test_a_valid_token_resolves_its_user(self):
        command = FakeCommand()
        command.token = command.generate_token(
          self.user.pk, self.user.email)

        self.assertEqual(command.get_user(), self.user)

    def test_a_token_of_a_deleted_user_resolves_to_nothing(self):
        command = FakeCommand()
        command.token = command.generate_token(
          self.user.pk, self.user.email)
        self.user.delete()

        self.assertIsNone(command.get_user())
        self.assertIsNone(command.user)


class LogoutTests(JWTTokenTestCase):
    """Testsde la déconnexion."""

    def test_logout_clears_the_token_and_the_file(self):
        command = FakeCommand()
        command.token = command.generate_token(
          self.user.pk, self.user.email)
        command.verify_token()

        command.logout()

        self.assertIsNone(command.token)
        self.assertIsNone(command.payload)
        with open(settings.JWT_PATH) as file:
            self.assertEqual(file.read(), "")


class LoginTests(JWTTokenTestCase):
    """Tests de l'authentification."""

    def test_correct_credentials_produce_a_token(self):
        command = FakeCommand()

        command.make_login_changes(
          {"email": self.user.email, "password": PASSWORD})

        payload = jwt.decode(
          command.token, TOKEN_SECRET_KEY, algorithms=["HS256"])
        self.assertEqual(payload["user_id"], self.user.pk)

    def test_a_wrong_password_produces_no_token(self):
        command = FakeCommand()

        command.make_login_changes(
          {"email": self.user.email, "password": "MauvaisPassw0rd!"})

        self.assertIsNone(command.token)
        self.assertEqual(command.login_calls, 1)

    def test_an_unknown_email_produces_no_token(self):
        command = FakeCommand()

        command.make_login_changes(
          {"email": "Inconnu@mail", "password": PASSWORD})

        self.assertIsNone(command.token)
        self.assertEqual(command.login_calls, 0)

    def test_a_user_without_employee_profile_cannot_log_in(self):
        UserModel.objects.create_user(
          "sans.profil@mail.com", PASSWORD)
        command = FakeCommand()

        command.make_login_changes(
          {"email": "sans.profile@mail.com", "password": PASSWORD})

        self.assertIsNone(command.token)
