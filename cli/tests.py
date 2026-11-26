import datetime
import contextlib
import io

import jwt

from django.conf import settings
from django.contrib.auth import get_user_model

from cli.utils_tests import (FakeCommand, JWTTokenTestCase,
                             PASSWORD, LoginAttemptsCommand)
from cli.utils_token_mixin import TOKEN_SECRET_KEY, JWTTokenMixin


UserModel = get_user_model()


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

    def login(self, email, password):
        """
        Tente une connexion et rend la commande avec ce qui a été affiché.

        make_login_changes affiche par print() : seul redirect_stdout le
        capture, pas le paramètre stdout d'une commande Django. Le texte
        affiché est ici le seul fait qui distingue un e-mail inconnu d'un
        utilisateur sans profil Employee.
        """
        command = FakeCommand()

        with contextlib.redirect_stdout(io.StringIO()) as sortie:
            command.make_login_changes({"email": email, "password": password})

        return command, sortie.getvalue()

    def test_correct_credentials_produce_a_token(self):
        command, _ = self.login(self.user.email, PASSWORD)

        payload = jwt.decode(
          command.token, TOKEN_SECRET_KEY, algorithms=["HS256"])
        self.assertEqual(payload["user_id"], self.user.pk)

    def test_a_wrong_password_produces_no_token(self):
        command, _ = self.login(self.user.email, "MauvaisPassw0rd!")

        self.assertIsNone(command.token)
        self.assertEqual(command.login_calls, 0)

    def test_an_unknown_email_produces_no_token(self):
        command, sortie = self.login("Inconnu@mail", PASSWORD)

        self.assertIsNone(command.token)
        self.assertEqual(command.login_calls, 0)
        self.assertIn("Email does not exist", sortie)

    def test_a_user_without_employee_profile_cannot_log_in(self):
        """
        Non-régression du bug n°4 du chantier 1 : un User sans Employee
        faisait planter la connexion.

        L'adresse doit être exactement celle du User créé. Avec une
        adresse différente, le test passait par la branche « e-mail
        inconnu » et ne prouvait plus rien.
        """
        UserModel.objects.create_user("sans.profil@mail.com", PASSWORD)
        command, sortie = self.login("sans.profil@mail.com", PASSWORD)

        self.assertIsNone(command.token)
        self.assertIn("Employee does not exist", sortie)


class LoginAttemptsTests(JWTTokenTestCase):
    """Tests de la limite de tentatives de connexion."""

    def attempt(self, password):
        """
        Lance le vrai login() avec un mot de passe fixe.

        login() affiche par print() : redirect_stdout est le seul moyen
        de lire ses messages, et d'empêcher qu'ils polluent la sortie de
        la suite.
        """
        command = LoginAttemptsCommand(
            {"email": self.user.email, "password": password})

        with contextlib.redirect_stdout(io.StringIO()) as sortie:
            reussi = command.login()

        return command, reussi, sortie.getvalue()

    def test_a_wrong_password_is_refused_after_three_attempts(self):
        command, reussi, sortie = self.attempt("MauvaisPassw0rd!")

        self.assertFalse(reussi)
        self.assertIsNone(command.token)
        self.assertEqual(command.prompts, JWTTokenMixin.MAX_LOGIN_ATTEMPTS)
        self.assertIn("Too many failed attempts", sortie)

    def test_the_remaining_attempts_are_announced(self):
        """
        Le décompte ne doit pas annoncer « 0 tentative restante » : après
        la dernière, c'est le message de verrouillage qui s'affiche.
        """
        _, _, sortie = self.attempt("MauvaisPassw0rd!")

        self.assertIn("2 attempt(s) left", sortie)
        self.assertIn("1 attempt(s) left", sortie)
        self.assertNotIn("0 attempt(s) left", sortie)

    def test_a_correct_password_stops_the_loop_at_once(self):
        command, reussi, sortie = self.attempt(PASSWORD)

        self.assertTrue(reussi)
        self.assertIsNotNone(command.token)
        self.assertEqual(command.prompts, 1)
        self.assertNotIn("Too many failed attempts", sortie)
