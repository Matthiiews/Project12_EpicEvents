from unittest import mock

from django.core.management import (call_command, get_commands,
                                    load_command_class)

from accounts.models import Employee
from cli.utils_tests import FakeCommand, JWTTokenTestCase


# Matrice attendue, transcrite depuis le cahier des charges et non
# relevée dans le code : c'est elle qui fait autorité. Si une permission
# est élargie par erreur dans une commande, c'est ce tableau qui le dit.
EXPECTED_PERMISSIONS = {
    "client_create": ["SA"],
    "client_update": ["SA"],
    "client_delete": ["MA"],
    "client_list_filter": ["SA", "SU", "MA"],
    "employee_create": ["MA"],
    "employee_update": ["MA"],
    "employee_delete": ["MA"],
    "employee_list": ["MA"],
    "contract_create": ["MA"],
    "contract_update": ["SA", "MA"],
    "contract_delete": ["MA"],
    "contract_list_filter": ["SA", "SU", "MA"],
    "event_create": ["SA"],
    "event_update": ["SU", "MA"],
    "event_delete": ["MA"],
    "event_list_filter": ["SA", "SU", "MA"],
}

# Les menus n'ont pas d'action : ils n'affichent qu'un sous-menu. Leur
# permission reste un contrôle d'accès à part entière.
EXPECTED_MENU_PERMISSIONS = {
    "start": ["SA", "SU", "MA"],
    "client": ["SA", "SU", "MA"],
    "employee": ["MA"],
    "contract": ["SA", "SU", "MA"],
    "event": ["SA", "SU", "MA"],
}

ACTIONS_METHODS = {
    "LIST": "list",
    "LIST_FILTER": "list_filter",
    "CREATE": "create",
    "UPDATE": "update",
    "DELETE": "delete",
}

ROLES = (Employee.SALES, Employee.SUPPORT, Employee.MANAGEMENT)


def command_class(name):
    """
    Renvoie la classe de la commande enregistrée sous ce nom.

    load_command_class rend une instance ; on remonte à la classe parce
    que c'est sur elle que les doubles seront posés : call_command
    fabriquera ensuite sa propre instance.
    """
    return type(load_command_class(get_commands()[name], name))


class PermissionMatrixTests(JWTTokenTestCase):
    """
    Vérifie les permissions déclarées par chaque commande.

    Ce test ne remplace pas ceux de comportement qui suivent. Il garde la
    matrice conforme à la spécification : un élargissement accidentel de
    permission est une faille silencieuse — rien ne plante, un rôle
    obtient simplement un accès qu'il ne devrait pas avoir.
    """

    def test_commands_declare_the_expected_permissions(self):
        for name, expected in EXPECTED_PERMISSIONS.items():
            with self.subTest(command=name):
                self.assertEqual(
                  command_class(name).permissions, expected)

    def test_menus_declare_the_expected_permissions(self):
        for name, expected in EXPECTED_MENU_PERMISSIONS.items():
            with self.subTest(command=name):
                self.assertEqual(
                  command_class(name).permissions, expected)

    def test_commands_declare_a_known_action(self):
        for name in EXPECTED_PERMISSIONS:
            with self.subTest(command=name):
                self.assertIn(
                  command_class(name).action, ACTIONS_METHODS)


class PermissionGuardTests(JWTTokenTestCase):
    """
    Vérifie le comportement réel du garde-fou de
    EpicEventsCommand.handle().

    Trois doubles sont nécessaires :
    - call_command, parce que le garde-fou renvoie au menu, ce qui
      ouvrirait un dialogue interactif ;
    - create_permission_denied_message, pour observer le refus au lieu
      de le lire dans la sortie du terminal ;
    - la méthode d'action de la commande, parce qu'une action autorisée
      réclamerait des saisies clavier.

    On n'observe que trois faits : l'action a-t-elle tourné, le refus a-t-il
    été affiché, a-t-on été renvoyé au menu ?
    """

    def setUp(self):
        super().setUp()

        self.employees = {
            Employee.SALES: self.employee,
            Employee.SUPPORT: self.create_employee(
              role=Employee.SUPPORT, email="garde.su@mail.com"),
            Employee.MANAGEMENT: self.create_employee(
              role=Employee.MANAGEMENT, email="garde.ma@mail.com")
        }

    def run_command(self, name, role):
        """
        Exécute la commande au nom d'un employé de ce rôle.

        Renvoie les trois doubles, dont l'attribut .called porte le
        résultat de l'observation.
        """
        employee = self.employees[role]
        FakeCommand().generate_token(employee.user.pk, employee.user.email)

        klass = command_class(name)

        with (
            mock.patch("cli.utils_custom_command.call_command") as menu, mock.patch(
                "cli.utils_custom_command."
                "create_permission_denied_message") as denied, mock.
            patch.object(
                klass, ACTIONS_METHODS[klass.action]) as action,
        ):
            try:
                call_command(name)
            except SystemExit:
                pass

        return action, menu, denied

    def test_only_the_declared_roles_reach_the_action(self):
        for name, allowed in EXPECTED_PERMISSIONS.items():
            for role in ROLES:
                with self.subTest(command=name, role=role):
                    action, menu, denied = self.run_command(name, role)

                    self.assertEqual(action.called, role in allowed)
                    self.assertEqual(menu.called, role not in allowed)
                    self.assertEqual(denied.called, role not in allowed)

    def test_a_command_stops_when_no_user_can_be_resolved(self):
        """
        Jeton irrécupérable : la commande doit s'arrêter sans rien faire.

        On remplace get_user par un double qui ne résout personne plutôt
        que de laisser un jeton vide : le mixin tenterait alors de
        relancer la connexion au clavier.
        """
        klass = command_class("client_create")

        with (
            mock.patch("cli.utils_custom_command.call_command") as menu,
            mock.patch.object(klass, "get_user", return_value=None),
            mock.patch.object(klass, "create") as action,
        ):
            with self.assertRaises(SystemExit):
                call_command("client_create")

        action.assert_not_called()
        menu.assert_called_once_with("start")
