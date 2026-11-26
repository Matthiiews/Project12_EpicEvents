from datetime import timedelta

import os
import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone


from accounts.models import Client, Employee
from contracts.models import Contract
from events.models import Event
from cli.utils_token_mixin import JWTTokenMixin


UserModel = get_user_model()

PASSWORD = "TestPassw0rd!"


@override_settings(
  PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class EpicEventsTestCase(TestCase):
    """
    Classe de base pour les tests du projet.

    Fournit des fabriques d'objets valides,
    dont les valeurs par défaut peuvent être surchargées.
    Django encadre chaque test dans une transaction annulée à la fin :
    les objets créés ici ne subsistent pas d'un test à l'autre.
    Le hachage des mots de passe est remplacé par MD5 pendant les tests seulement.
    Le réglage de production n'est pas touché : chaque create_user coûtait sinon
    plusieurs centaines de milliers
    d'itérations PBKDF2, ce qui dominait le temps d'exécution.
    """

    @staticmethod
    def create_employee(role=Employee.SALES, email=None):
        email = email or f"{role.lower()}.test@mail.com"
        user = UserModel.objects.create_user(email, PASSWORD)
        return Employee.objects.create(
          user=user, first_name="Prenom", last_name="Nom", role=role
        )

    @staticmethod
    def create_client(employee, email="client.test@mail.com",
                      last_name="Dupont"):
        return Client.objects.create(
          employee=employee, email=email,
          first_name="Clara", last_name=last_name,
          phone="0601020304", company_name="Entreprise Test"
        )

    @staticmethod
    def create_contract(client, employee, total="1000.00",
                        paid="250.00", state=Contract.DRAFT):
        return Contract.objects.create(
          client=client, employee=employee,
          total_costs=total, amount_paid=paid, state=state
        )

    @staticmethod
    def create_event(contract, employee, name="Evenement test"):
        start = timezone.now()

        return Event.objects.create(
          contract=contract, employee=employee,
          start_date=start, end_date=start + timedelta(days=1),
          name=name, location="Paris", max_guests=50, notes="Notes"
        )


class FakeCommand(JWTTokenMixin):
    """
    Double de test du mixin de jeton.

    Le mixin est conçu pour être greffé sur une BaseCommand Django : il écrit sur
    self.stdout et, dès qu'un jeton est invalide, il relance un dialogue de connexion
    au clavier. Ce double remplace login() par une version silencieuse qui compte ses
    appels.

    relogin_user simule une reconnexion réussie.
    C'est indispensable sur le chemin du jeton invalide : verify_token() y rappelle
    get_user(), qui rappelle verify_token()... La récursion ne s'arrête que lorsqu'un
    jeton valide devient enfin disponible.
    """

    def __init__(self, relogin_user=None):
        self.login_calls = 0
        self.relogin_user = relogin_user

    def login(self):
        self.login_calls += 1

        if self.relogin_user is not None:
            self.token = self.generate_token(
              self.relogin_user.pk, self.relogin_user.email)
            return True

        return False


class LoginAttemptsCommand(JWTTokenMixin):
    """
    Double qui conserve le vrai login(), pour éprouver sa boucle.

    FakeCommand remplace login() par un compteur : il ne permet donc pas
    de vérifier la limite de tentatives. Ici seule la saisie clavier est
    remplacée, par des identifiants fixes, et les demandes sont comptées.
    """

    def __init__(self, credentials):
        self.credentials = credentials
        self.prompts = 0

    def get_login_data(self):
        self.prompts += 1
        return self.credentials


class JWTTokenTestCase(EpicEventsTestCase):
    """
    Socle commun des tests qui manipulent un jeton.

    Redirige settings.JWT_PATH vers un fichier temporaire, détruit à la fin de chaque
    test, afin que la suite ne touche jamais au vrai
    cli/token.txt. addCleanup garantit ce nettoyage même si le test
    échoue.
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
