from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.core.exceptions import ValidationError

from accounts.models import Employee
from cli.utils_tests import EpicEventsTestCase, PASSWORD


UserModel = get_user_model()


class UserModelTests(EpicEventsTestCase):
    """Tests du modèle utilisateur personnalisé."""
    def test_user_is_identified_by_email(self):
        self.assertEqual(UserModel.USERNAME_FIELD, "email")
        self.assertEqual(UserModel.REQUIRED_FIELDS, [])

    def test_create_user_hashes_the_password(self):
        user = UserModel.objects.create_user(
          "unique@mail.com", PASSWORD)

        self.assertNotEqual(user.password, PASSWORD)
        self.assertTrue(user.check_password(PASSWORD))

    def test_create_user_refuses_a_weak_password(self):
        with self.assertRaises(ValidationError):
            UserModel.objects.create_user(
              "faible@mail.com", "1234")

    def test_create_user_requires_an_email_and_a_password(self):
        with self.assertRaises(ValueError):
            UserModel.objects.create_user("", PASSWORD)

        with self.assertRaises(ValueError):
            UserModel.objects.create_user("vide@mail.com", "")

    def test_email_must_be_unique(self):
        UserModel.objects.create_user(
          "doublon@mail.com", PASSWORD)

        with self.assertRaises(IntegrityError):
            UserModel.objects.create_user(
              "doublon@mail.com", PASSWORD)


class EmployeeModelTests(EpicEventsTestCase):
    """Tests du modèle Employee."""

    def test_get_full_name(self):
        employee = self.create_employee()

        self.assertEqual(employee.get_full_name, "Prenom Nom")

    def test_get_email_address(self):
        employee = self.create_employee(
          email="commercial@mail.com")

        self.assertEqual(
          employee.get_email_address, "commercial@mail.com")

    def test_str_shows_name_and_role(self):
        employee = self.create_employee(role=Employee.MANAGEMENT)

        self.assertEqual(str(employee), "Prenom Nom MA")

    def test_role_display(self):
        for role, attendu in ((Employee.SALES, "Sales"),
                              (Employee.SUPPORT, "Support"),
                              (Employee.MANAGEMENT, "Management")):
            with self.subTest(role=role):
                employee = self.create_employee(role=role)
                self.assertEqual(employee.get_role_display(), attendu)


class ClientModelTests(EpicEventsTestCase):
    """Tests du modèle Client"""

    def test_get_full_name(self):
        client = self.create_client(self.create_employee())

        self.assertEqual(client.get_full_name, "Clara Dupont")

    def test_dates_are_set_automatically(self):
        client = self.create_client(self.create_employee())

        self.assertIsNotNone(client.created_on)
        self.assertIsNotNone(client.last_update)
