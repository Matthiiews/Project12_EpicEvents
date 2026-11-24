from accounts.models import Employee
from cli.utils_tests import EpicEventsTestCase
from contracts.management.commands.contract_list_filter import (
  Command as ContractListFilter)
from contracts.management.commands.contract_update import (
  Command as ContractUpdate)
from contracts.models import Contract


class ContractFilterTests(EpicEventsTestCase):
    """
    Le cahier des charges demande que l'équipe commerciale puisse
    afficher « tous les contrats qui ne sont pas encore signés, ou pas
    encore entièrement payés ». Seul le tri était implémenté : la liste
    renvoyait tous les contrats du commercial, soldés compris.
    """

    def setUp(self):
        self.sales = self.create_employee(
            role=Employee.SALES, email="commercial@mail.com")
        self.other_sales = self.create_employee(
            role=Employee.SALES, email="autre@mail.com")
        self.management = self.create_employee(
            role=Employee.MANAGEMENT, email="gestion@mail.com")

        my_client = self.create_client(self.sales, email="mien@mail.com")
        other_client = self.create_client(
            self.other_sales, email="autre.client@mail.com")

        self.unsigned = self.create_contract(
            my_client, self.sales, state=Contract.DRAFT,
            total="1000.00", paid="1000.00")
        self.unpaid = self.create_contract(
            my_client, self.sales, state=Contract.SIGNED,
            total="1000.00", paid="250.00")
        self.settled = self.create_contract(
            my_client, self.sales, state=Contract.SIGNED,
            total="1000.00", paid="1000.00")
        self.out_of_scope = self.create_contract(
            other_client, self.other_sales, state=Contract.DRAFT,
            total="500.00", paid="0.00")

    def filtered(self, employee):
        command = ContractListFilter()
        command.user = employee.user
        command.get_queryset()

        return set(command.get_user_queryset())

    def test_sales_sees_unsigned_and_partially_paid_contracts(self):
        self.assertEqual(
            self.filtered(self.sales), {self.unsigned, self.unpaid})

    def test_sales_does_not_see_a_settled_contract(self):
        self.assertNotIn(self.settled, self.filtered(self.sales))

    def test_sales_does_not_see_another_employees_contract(self):
        self.assertNotIn(self.out_of_scope, self.filtered(self.sales))

    def test_management_sees_every_contract_needing_action(self):
        self.assertEqual(
            self.filtered(self.management),
            {self.unsigned, self.unpaid, self.out_of_scope})


class ContractUpdateScopeTests(EpicEventsTestCase):
    """
    Le cahier des charges autorise l'équipe commerciale à « modifier et
    mettre à jour les contrats des clients dont ils sont responsables ».
    La commande était réservée à la gestion.

    get_requested_model() interrogeait Contract.objects, le manager
    global : ouvrir la commande sans corriger cette ligne aurait permis à
    un commercial d'atteindre n'importe quel contrat en saisissant
    l'adresse de son client.
    """

    def setUp(self):
        self.sales = self.create_employee(
            role=Employee.SALES, email="mien@mail.com")
        self.other_sales = self.create_employee(
            role=Employee.SALES, email="autre@mail.com")
        self.management = self.create_employee(
            role=Employee.MANAGEMENT, email="gestion@mail.com")

        my_client = self.create_client(
            self.sales, email="mon.client@mail.com")
        their_client = self.create_client(
            self.other_sales, email="leur.client@mail.com")

        self.mine = self.create_contract(my_client, self.sales)
        self.theirs = self.create_contract(their_client, self.other_sales)

    def build_command(self, employee):
        command = ContractUpdate()
        command.user = employee.user
        command.get_queryset()

        return command

    def test_a_sales_employee_is_allowed_to_update(self):
        self.assertIn("SA", ContractUpdate.permissions)

    def test_a_sales_employee_only_sees_their_own_clients_contracts(self):
        command = self.build_command(self.sales)

        self.assertIn(self.mine, command.queryset)
        self.assertNotIn(self.theirs, command.queryset)

    def test_management_sees_every_contract(self):
        command = self.build_command(self.management)

        self.assertIn(self.mine, command.queryset)
        self.assertIn(self.theirs, command.queryset)

    def test_another_clients_contract_cannot_be_reached_by_email(self):
        """Reproduit la recherche de get_requested_model()."""
        command = self.build_command(self.sales)

        self.assertIsNone(
            command.queryset.filter(
                client__email=self.theirs.client.email).first())
        self.assertEqual(
            command.queryset.filter(
                client__email=self.mine.client.email).first(),
            self.mine)

    def test_the_employee_field_asks_for_a_sales_employee(self):
        """
        Contract.employee désigne le commercial responsable : c'est lui que
        contract_create reprend du client.
        """
        fields = ContractUpdate().get_available_fields()

        self.assertEqual(fields["E"]["params"].get("role"), Employee.SALES)
