import contextlib
import io

from django.utils import timezone

from accounts.models import Employee
from cli.utils_tests import EpicEventsTestCase
from contracts.models import Contract
from events.management.commands.event_list_filter import (
  Command as EventListFilter)
from events.models import Event


class EventWithoutSupportTests(EpicEventsTestCase):
    """
    Le cahier des charges demande que la gestion puisse afficher « tous
    les événements qui n'ont pas de support associé ». Cet état était
    impossible à représenter : Event.employee était obligatoire, et la
    suppression d'un collaborateur support effaçait ses événements au
    lieu de les laisser sans support.
    """

    def setUp(self):
        self.sales = self.create_employee(
          role=Employee.SALES, email="commercial@mail.com")
        self.support = self.create_employee(
          role=Employee.SUPPORT, email="support@mail.com")

        client = self.create_client(self.sales)
        self.contract = self.create_contract(
          client, self.sales, state=Contract.SIGNED)

    def create_orphan_event(self):
        return Event.objects.create(
          contract=self.contract, employee=None, date=timezone.now(),
          name="sans support", location="Paris", max_guests=10,
          notes="Notes")

    def test_an_event_can_exist_without_support(self):
        event = self.create_orphan_event()
        event.refresh_from_db()

        self.assertIsNone(event.employee)

    def test_deleting_the_support_keeps_the_event(self):
        event = self.create_event(self.contract, self.support)

        self.support.delete()
        event.refresh_from_db()

        self.assertIsNone(event.employee)
        self.assertTrue(Event.objects.filter(pk=event.pk).exists())

    def test_the_label_announces_the_missing_support(self):
        event = self.create_orphan_event()

        self.assertEqual(event.employee_label, Event.NO_SUPPORT)
        self.assertEqual(event.employee_email, Event.NO_SUPPORT)
        self.assertIn(Event.NO_SUPPORT, str(event))

    def test_the_label_shows_the_support_when_there_is_one(self):
        event = self.create_event(self.contract, self.support)

        self.assertEqual(event.employee_label, "Prenom Nom (SU)")
        self.assertEqual(event.employee_email, "support@mail.com")

    def test_the_list_displays_an_event_without_support(self):
        self.create_orphan_event()

        command = EventListFilter()
        command.get_queryset()

        with contextlib.redirect_stdout(io.StringIO()) as sortie:
            command.get_instance_data()

        self.assertIn(Event.NO_SUPPORT, sortie.getvalue())
