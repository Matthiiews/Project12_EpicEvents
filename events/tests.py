import contextlib
import io
from unittest import mock
from datetime import datetime, timedelta

from django.utils import timezone

from accounts.models import Employee
from cli.utils_tests import EpicEventsTestCase
from cli.utils_custom_command import EpicEventsCommand
from events.management.commands.event_update import (
  Command as EventUpdate)
from contracts.models import Contract
from events.management.commands.event_list_filter import (
  Command as EventListFilter)
from events.models import Event

MODULE = "events.management.commands.event_list_filter"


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
          contract=self.contract, employee=None, start_date=timezone.now(),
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

    def test_an_event_carries_a_start_and_an_end_date(self):
        """
        Le cahier des charges demande une date de début et une date de fin.
        """
        start = timezone.now()
        event = Event.objects.create(
          contract=self.contract, employee=self.support, start_date=start,
          end_date=start + timedelta(days=2), name="deux jours",
          location="Paris", max_guests=10, notes="Notes")
        event.refresh_from_db()

        self.assertEqual(event.end_date - event.start_date, timedelta(days=2))

    def test_an_event_without_an_end_date_says_so(self):
        """
        end_date est nullable : les événements antérieurs au champ n'en ont
        pas, et l'affichage doit le dire au lieu de planter.
        """
        event = Event.objects.create(
          contract=self.contract, employee=self.support,
          start_date=timezone.now(), name="sans fin", location="Paris",
          max_guests=10, notes="Notes")

        self.assertIsNone(event.end_date)
        self.assertEqual(event.end_date_label, Event.NO_END_DATE)

    def test_both_labels_use_the_project_date_format(self):
        """
        Contrôle positif : DATE_FORMAT remplace huit strftime recopiés.
        """
        start = timezone.make_aware(datetime(2025, 12, 15))
        event = Event.objects.create(
          contract=self.contract, employee=self.support, start_date=start,
          end_date=start + timedelta(days=1), name="format",
          location="Paris", max_guests=10, notes="Notes")

        self.assertEqual(event.start_date_label, "15/12/2025")
        self.assertEqual(event.end_date_label, "16/12/2025")


class EventFilterTests(EpicEventsTestCase):
    """
    Le cahier des charges demande deux vues distinctes : l'équipe support
    affiche « uniquement les événements qui leur sont attribués », la
    gestion affiche « tous les événements qui n'ont pas de support
    associé ». La gestion n'avait pas accès au filtrage, et le périmètre
    était le même pour tous les rôles.
    """

    def setUp(self):
        self.sales = self.create_employee(
            role=Employee.SALES, email="commercial@mail.com")
        self.support = self.create_employee(
            role=Employee.SUPPORT, email="support@mail.com")
        self.other_support = self.create_employee(
            role=Employee.SUPPORT, email="autre.support@mail.com")
        self.management = self.create_employee(
            role=Employee.MANAGEMENT, email="gestion@mail.com")

        client = self.create_client(self.sales)
        contract = self.create_contract(
            client, self.sales, state=Contract.SIGNED)

        self.mine = self.create_event(contract, self.support, name="Le mien")
        self.others = self.create_event(
            contract, self.other_support, name="Celui d'un autre")
        self.orphan = Event.objects.create(
            contract=contract, employee=None, start_date=timezone.now(),
            name="sans support", location="Paris", max_guests=10,
            notes="Notes")

    def filtered(self, employee):
        command = EventListFilter()
        command.user = employee.user
        command.get_queryset()

        return set(command.get_user_queryset())

    def allowed_to_filter(self, employee):
        command = EventListFilter(stdout=io.StringIO())
        command.user = employee.user

        with (
            mock.patch(f"{MODULE}.call_command"),
            mock.patch(f"{MODULE}.create_permission_denied_message") as denied,
        ):
            with contextlib.suppress(SystemExit):
                command.user_choice({"filter": "Y"})

        return not denied.called

    def test_support_sees_only_the_events_assigned_to_it(self):
        self.assertEqual(self.filtered(self.support), {self.mine})

    def test_management_sees_only_the_events_without_support(self):
        self.assertEqual(self.filtered(self.management), {self.orphan})

    def test_support_is_allowed_to_filter(self):
        self.assertTrue(self.allowed_to_filter(self.support))

    def test_management_is_allowed_to_filter(self):
        self.assertTrue(self.allowed_to_filter(self.management))

    def test_sales_is_not_allowed_to_filter(self):
        self.assertFalse(self.allowed_to_filter(self.sales))

    def displayed_for(self, employee):
        """
        Traverse display_result, que rien n'exécutait.

        Un attribut mal orthographié y a survécu à une suite verte : le
        titre du tableau est le seul fait observable de cette méthode.
        """
        command = EventListFilter(stdout=io.StringIO())
        command.user = employee.user
        command.get_queryset()

        with contextlib.redirect_stdout(io.StringIO()) as sortie:
            command.display_result(command.get_user_queryset(), ["name"])

        return sortie.getvalue()

    def test_the_result_table_is_titled_for_management(self):
        self.assertIn(
            "Events without support", self.displayed_for(self.management))

    def test_the_result_table_is_titled_for_the_support(self):
        self.assertIn("my Events", self.displayed_for(self.support))

    def test_the_filter_can_sort_on_both_dates(self):
        """
        Le tableau des lettres proposées et la table de correspondance sont
        deux listes séparées : ce test les confronte.
        """
        command = EventListFilter()
        filtered, order_by = command.filter_selected_fields(
            ["S", "E"], "A", Event.objects.all())

        self.assertEqual(order_by, ["start_date", "end_date"])


class EventSupportAssignmentTests(EpicEventsTestCase):
    """
    Le cahier des charges confie à la gestion le soin d'« associer un
    collaborateur support à un événement ». Deux contrôles manquaient :
    n'importe quel employé pouvait être affecté, commercial ou gestion
    comprise, et l'équipe support se voyait proposer le champ alors que
    l'affectation ne lui revient pas.
    """

    def setUp(self):
        self.sales = self.create_employee(
            role=Employee.SALES, email="commercial@mail.com")
        self.support = self.create_employee(
            role=Employee.SUPPORT, email="support@mail.com")
        self.other_support = self.create_employee(
            role=Employee.SUPPORT, email="autre.support@mail.com")
        self.management = self.create_employee(
            role=Employee.MANAGEMENT, email="gestion@mail.com")

        client = self.create_client(self.sales)
        self.contract = self.create_contract(
            client, self.sales, state=Contract.SIGNED)
        self.event = self.create_event(self.contract, self.support)

    def prompt_arguments(self, employee):
        """
        Renvoie les arguments passés au menu de mise à jour.

        display_input_title imprime par print() et non par self.stdout :
        passer stdout= au constructeur ne capture rien, seul
        redirect_stdout empêche le titre de polluer la sortie des tests.
        """
        command = EventUpdate()
        command.user = employee.user

        with mock.patch.object(
                EventUpdate, "multiple_choice_str_input",
                return_value=[]) as prompt:
            with contextlib.redirect_stdout(io.StringIO()):
                command.get_fields_to_update()

        return prompt.call_args.args

    def options_offered(self, employee):
        """
        Raccourci : seules les lettres proposées.
        """
        return self.prompt_arguments(employee)[0]

    def updated_with(self, email):
        """
        Rejoue make_changes au nom de la gestion et renvoie l'événement.
        """
        command = EventUpdate()
        command.user = self.management.user
        command.get_queryset()
        command.object = self.event

        command.make_changes({"employee_email": email})
        self.event.refresh_from_db()

        return self.event

    def asked_for(self, role, *emails):
        """
        Compte les saisies nécessaires avant qu'une adresse soit acceptée.
        """
        with (
            mock.patch(
                "cli.utils_custom_command."
                "create_does_not_exists_message") as message,
            mock.patch.object(
                EpicEventsCommand, "email_input",
                side_effect=list(emails)) as email_input,
        ):
            result = EpicEventsCommand.employee_email_input(
                "Email", role=role)

        return result, email_input.call_count, message.call_count

    def test_a_support_email_is_accepted_straight_away(self):
        result, calls, refusals = self.asked_for(
            Employee.SUPPORT, "support@mail.com")

        self.assertEqual(result, "support@mail.com")
        self.assertEqual(calls, 1)
        self.assertEqual(refusals, 0)

    def test_an_employee_who_is_not_support_is_asked_again(self):
        """
        L'adresse existe bien en base : seul le rôle la disqualifie.
        """
        result, calls, refusals = self.asked_for(
            Employee.SUPPORT, "commercial@mail.com", "support@mail.com")

        self.assertEqual(result, "support@mail.com")
        self.assertEqual(calls, 2)
        self.assertEqual(refusals, 1)

    def test_the_helper_still_accepts_any_role_by_default(self):
        """
        Les autres appels de la méthode ne doivent pas changer de sens.
        """
        result, calls, refusals = self.asked_for(None, "commercial@mail.com")

        self.assertEqual(result, "commercial@mail.com")
        self.assertEqual(calls, 1)
        self.assertEqual(refusals, 0)

    def test_a_support_employee_can_be_assigned(self):
        event = self.updated_with("autre.support@mail.com")

        self.assertEqual(event.employee, self.other_support)

    def test_an_employee_who_is_not_support_is_never_assigned(self):
        """
        make_changes ne doit pas écrire None sur une affectation valide.

        Event.employee accepte NULL depuis l'ouverture des événements sans
        support : une recherche infructueuse réussirait désormais en base
        et retirerait le support au lieu de lever une erreur.
        """
        event = self.updated_with("gestion@mail.com")

        self.assertEqual(event.employee, self.support)

    def test_support_is_not_offered_the_employee_field(self):
        self.assertNotIn("E", self.options_offered(self.support))

    def test_management_is_offered_the_employee_field(self):
        self.assertIn("E", self.options_offered(self.management))

    def test_the_other_fields_stay_available_to_support(self):
        """
        Contrôle positif : seule la lettre E disparaît.
        """
        self.assertEqual(
            self.options_offered(self.support), ("S", "F", "N", "L", "G", "O"))

    def test_the_prompt_lists_exactly_the_offered_letters(self):
        """
        Le libellé est dérivé des options : rien ne le vérifiait.
        """
        self.assertEqual(
            self.prompt_arguments(self.support)[1],
            "Your choice ? [S, F, N, L, G, O]")

    def test_the_update_menu_offers_both_dates(self):
        options = self.options_offered(self.management)

        self.assertIn("S", options)
        self.assertIn("F", options)
        self.assertNotIn("D", options)

    def test_both_dates_are_updatable_fields(self):
        """
        Les lettres du menu doivent correspondre à des champs réels.
        """
        fields = EventUpdate().get_available_fields()

        self.assertEqual(fields["S"]["label"], "start_date")
        self.assertEqual(fields["F"]["label"], "end_date")
