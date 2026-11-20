from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone


from accounts.models import Client, Employee
from contracts.models import Contract
from events.models import Event


UserModel = get_user_model()

PASSWORD = "TestPassw0rd!"


class EpicEventsTestCase(TestCase):
    """
    Classe de base pour les tests du projet.

    Fournit des fabriques d'objets valides,
    dont les valeurs par défaut peuvent être surchargées.
    Django encadre chaque test dans une transaction annulée à la fin :
    les objets créés ici ne subsistent pas d'un test à l'autre.
    """

    @staticmethod
    def create_employee(role=Employee.SALES, email=None):
        email = email or f"{role.lower()}.test@mail.com"
        user = UserModel.objects.create_user(email, PASSWORD)
        return Employee.objects.create(
          user=user, first_name="Prenom", last_name="Nom", role=role
        )

    @staticmethod
    def create_client(employee, email="client.test@mail.com"):
        return Client.objects.create(
          employee=employee, email=email,
          first_name="Clara", last_name="Dupont",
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
    def create_event(contract, employee, name="Evenemlent test"):
        return Event.objects.create(
          contract=contract, employee=employee,
          date=timezone.now(), name=name, location="Paris", max_quests=50, note="Notes"
        )
