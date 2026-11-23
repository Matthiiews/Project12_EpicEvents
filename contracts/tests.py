from accounts.models import Employee
from cli.utils_tests import EpicEventsTestCase
from contracts.management.commands.contract_list_filter import (
  Command as ContractListFilter)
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
