import contextlib
import io
from unittest import mock

from django.test import SimpleTestCase

from accounts.management.commands.client_list_filter import (
  Command as ClientListFilter)
from accounts.management.commands.client_update import (
  Command as ClientUpdate)
from accounts.models import Client, Employee
from cli.utils_custom_command import EpicEventsCommand
from cli.utils_tests import EpicEventsTestCase
from contracts.models import Contract
from events.management.commands.event_create import (
  Command as EventCreate)
from events.management.commands.event_list_filter import (
  Command as EventListFilter)
from events.models import Event


class LeastPrivilegeRegressionTests(EpicEventsTestCase):
    """
    get_requested_model() interrogeait le manager global
    (Client.objects) au lieu de self.queryset. Un commercial pouvait
    donc atteindre, puis modifier, le client d'un autre commercial en
    saisissant son adresse e-mail. La correction consiste à ne jamais
    sortir du périmètre que get_queryset() a délimité.
    """
    def setUp(self):
        self.employee = self.create_employee(
            role=Employee.SALES, email="mien@mail.com")
        self.other = self.create_employee(
            role=Employee.SALES, email="autre@mail.com")

        self.my_client = self.create_client(
            self.employee, email="mon.client@mail.com")
        self.their_client = self.create_client(
            self.other, email="leur.client@mail.com")

    def build_command(self):
        command = ClientUpdate()
        command.user = self.employee.user
        command.get_queryset()
        return command

    def test_a_sales_employee_only_sees_their_own_clients(self):
        command = self.build_command()

        self.assertIn(self.my_client, command.queryset)
        self.assertNotIn(self.their_client, command.queryset)

    def test_another_employees_client_cannot_be_reached_by_email(self):
        """Reproduit la recherche de get_requested_model(), ligne 80."""
        command = self.build_command()

        self.assertIsNone(
            command.queryset.filter(email=self.their_client.email).first())
        self.assertEqual(
            command.queryset.filter(email=self.my_client.email).first(),
            self.my_client)


class DateRegressionTests(EpicEventsTestCase):
    """
    Non-régression du chantier 1 : strptime / strftime.

    date_input doit *analyser* la saisie « JJ/MM/AAAA » pour en faire un
    datetime — c'est strptime. L'affichage fait l'inverse : il *formate*
    un datetime en texte — c'est strftime. Les deux avaient été
    échangées, ce qui cassait la création d'événement.
    """

    def date_input(self, *answers):
        with mock.patch.object(
                EpicEventsCommand, "text_input",
                side_effect=answers) as text_input:
            value = EpicEventsCommand.date_input("Date")

        return value, text_input.call_count

    def test_date_input_parses_the_day_month_year_format(self):
        value, calls = self.date_input("15/12/2025")

        self.assertEqual((value.day, value.month, value.year),
                         (15, 12, 2025))
        self.assertEqual(calls, 1)

    def test_date_input_returns_an_aware_datetime(self):
        value, _ = self.date_input("15/12/2025")

        self.assertIsNotNone(value.tzinfo)

    def test_an_impossible_date_is_asked_again(self):
        value, calls = self.date_input("32/13/2025", "15/12/2025")

        self.assertEqual(calls, 2)
        self.assertEqual(value.day, 15)

    def test_the_stored_date_is_displayed_in_the_format_entered(self):
        """Aller-retour : la saisie doit être réaffichée à l'identique."""
        value, _ = self.date_input("15/12/2025")

        employee = self.create_employee()
        client = self.create_client(employee)
        contract = self.create_contract(client, employee)
        event = self.create_event(contract, employee)
        Event.objects.filter(pk=event.pk).update(start_date=value)
        event.refresh_from_db()

        self.assertEqual(event.start_date_label, "15/12/2025")


class SortOrderRegressionTests(EpicEventsTestCase):
    """
    Non-régression du chantier 1 : préfixe du tri descendant.

    Le code construisait '_last_name' au lieu de '-last_name'. Django
    cherchait alors un champ littéral nommé « _last_name » : le tri
    décroissant levait une erreur au lieu d'inverser l'ordre.
    """

    def setUp(self):
        self.employee = self.create_employee()

        for index, last_name in enumerate(("Dupont", "Zola", "Arnaud")):
            self.create_client(
                self.employee, email=f"client{index}@mail.com",
                last_name=last_name)

    def sorted_names(self, order):
        command = ClientListFilter()
        queryset, fields = command.filter_selected_fields(
            ("L",), order, Client.objects.all())

        return [client.last_name for client in queryset], fields

    def test_ascending_order_uses_no_prefix(self):
        names, fields = self.sorted_names("A")

        self.assertEqual(fields, ["last_name"])
        self.assertEqual(names, ["Arnaud", "Dupont", "Zola"])

    def test_descending_order_uses_a_hyphen(self):
        names, fields = self.sorted_names("D")

        self.assertEqual(fields, ["-last_name"])
        self.assertEqual(names, ["Zola", "Dupont", "Arnaud"])


class EmployeeLookupRegressionTests(EpicEventsTestCase):
    """
    Non-régression du chantier 1 : traversée de relation.

    La recherche s'écrivait Employee.objects.filter(user_email=email) —
    un seul tiret bas. Django cherchait alors un champ littéral nommé
    « user_email » et levait FieldError. Traverser une relation demande
    un double tiret bas : user__email.
    """

    def setUp(self):
        self.employee = self.create_employee(email="commercial@mail.com")

    def test_an_existing_employee_is_accepted(self):
        with mock.patch.object(
                EpicEventsCommand, "email_input",
                return_value="commercial@mail.com") as email_input:
            result = EpicEventsCommand.employee_email_input("Email")

        self.assertEqual(result, "commercial@mail.com")
        self.assertEqual(email_input.call_count, 1)

    def test_an_unknown_employee_is_asked_again(self):
        with (
            mock.patch(
                "cli.utils_custom_command."
                "create_does_not_exists_message") as message,
            mock.patch.object(
                EpicEventsCommand, "email_input",
                side_effect=["inconnu@mail.com",
                             "commercial@mail.com"]) as email_input,
        ):
            result = EpicEventsCommand.employee_email_input("Email")

        self.assertEqual(result, "commercial@mail.com")
        self.assertEqual(email_input.call_count, 2)
        message.assert_called_once_with("Employee")


class EventCreationScopeRegressionTests(EpicEventsTestCase):
    """
    Non-régression : création d'événement hors périmètre.

    event_create interrogeait Client.objects et Employee.objects, les
    managers globaux. Un commercial pouvait donc créer un événement sur
    le client d'un autre commercial dès lors que ce client avait un
    contrat signé, et désigner comme « support » n'importe quel employé.
    Le cahier des charges limite cette action à « un de leurs clients
    qui a signé un contrat », le support étant un membre du département
    support.
    """

    def setUp(self):
        self.employee = self.create_employee(
            role=Employee.SALES, email="mien@mail.com")
        self.other = self.create_employee(
            role=Employee.SALES, email="autre@mail.com")
        self.support = self.create_employee(
            role=Employee.SUPPORT, email="support@mail.com")

        self.my_client = self.create_client(
            self.employee, email="mon.client@mail.com")
        self.their_client = self.create_client(
            self.other, email="leur.client@mail.com")

        self.create_contract(
            self.my_client, self.employee, state=Contract.SIGNED)
        self.create_contract(
            self.their_client, self.other, state=Contract.SIGNED)

    def build_command(self):
        command = EventCreate()
        command.user = self.employee.user
        command.get_queryset()
        return command

    def test_only_my_own_clients_are_offered(self):
        command = self.build_command()

        self.assertIn(self.my_client, command.client)
        self.assertNotIn(self.their_client, command.client)

    def test_another_employees_client_cannot_be_reached_by_email(self):
        command = self.build_command()

        self.assertIsNone(
            command.client.filter(email=self.their_client.email).first())

    def test_a_client_without_a_signed_contract_is_not_offered(self):
        draft_client = self.create_client(
            self.employee, email="brouillon@mail.com")
        self.create_contract(
            draft_client, self.employee, state=Contract.DRAFT)

        command = self.build_command()

        self.assertNotIn(draft_client, command.client)

    def test_only_support_employees_can_be_assigned(self):
        command = self.build_command()

        self.assertIn(self.support, command.employee)
        self.assertNotIn(self.other, command.employee)


class EndDateFilterRegressionTests(SimpleTestCase):
    """
    Non-régression du chantier 6f : l'option de tri par date de fin.

    L'ajout de end_date a déclaré « E » dans field_mapping et l'a
    annoncée dans le tableau comme dans l'invite, mais l'a oubliée dans
    le tuple d'options de multiple_choice_str_input. La saisie « E »
    était donc jetée en silence : le tri annoncé était impossible. Le
    filtre muet de l'invite est ce qui avait caché le défaut.

    Ces deux méthodes ne lisent que des littéraux, d'où SimpleTestCase.
    """

    def offered_options(self):
        commande = EventListFilter()

        with (
            mock.patch.object(
                EventListFilter, "multiple_choice_str_input",
                return_value=["S"]) as invite,
            mock.patch.object(
                EventListFilter, "choice_str_input", return_value="A"),
            mock.patch.object(EventListFilter, "display_input_title"),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            commande.request_field_selection()

        return invite.call_args.args[0]

    def displayed_fields(self):
        commande = EventListFilter()

        with contextlib.redirect_stdout(io.StringIO()):
            commande.choose_attributes()

        return commande.fields

    def test_the_end_date_field_is_not_misspelled(self):
        champs = self.displayed_fields()

        self.assertIn("end_date", champs)
        self.assertNotIn("ens_date", champs)

    def test_every_letter_shown_in_the_table_is_accepted(self):
        """
        L'invariant qui manquait : le tableau construit une lettre par
        champ avec field[0].upper(). Chacune doit être acceptée par
        l'invite, sinon on propose un tri qu'on refuse ensuite.
        """
        affichees = {champ[0].upper() for champ in self.displayed_fields()}

        self.assertEqual(affichees, set(self.offered_options()))
