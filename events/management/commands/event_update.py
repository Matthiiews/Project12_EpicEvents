from django.core.management import call_command
from django.db import transaction

from accounts.models import Employee
from cli.utils_custom_command import EpicEventsCommand
from cli.utils_tables import create_queryset_table, create_pretty_table
from cli.utils_messages import (
    create_invalid_error_message, create_success_message)

from events.models import Event


class Command(EpicEventsCommand):
    """
    Cette classe `Command` est une sous-classe de `EpicEventsCommand` conçue
    pour mettre à jour les détails des événements dans un système. Elle est
    spécifiquement conçue pour les utilisateurs ayant les permissions "SA" et
    "MA", ce qui indique qu'elle est destinée aux ventes et à la gestion.

    - `help` : Une chaîne décrivant l'objectif de la commande, qui est de
    demander les détails nécessaires pour mettre à jour un événement.
    - `action` : Une chaîne indiquant l'action associée à cette commande,
    définie sur "UPDATE".
    - `permissions` : Une liste de rôles autorisés à exécuter cette commande,
    dans ce cas, seuls les "SA" (ventes) et "MA" (gestion) ont la permission.

    Les méthodes clés de cette classe incluent :
    - `get_queryset` : Initialise le queryset pour les objets `Event`,
    sélectionnant les objets `Client` associés pour chaque événement.
    - `get_create_model_table` : Génère un tableau de tous les événements pour
    aider l'utilisateur à sélectionner un événement à mettre à jour.
    - `get_requested_model` : Invite l'utilisateur à saisir l'adresse e-mail
    du client de l'événement qu'ils souhaitent mettre à jour et affiche les
    détails de l'événement pour confirmation.
    - `get_fields_to_update` : Invite l'utilisateur à sélectionner les champs
    qu'il souhaite mettre à jour.
    - `get_available_fields` : Associe les champs sélectionnés à leurs
    méthodes de saisie correspondantes pour la collecte de données.
    - `get_data` : Collecte les nouvelles données pour les champs sélectionnés
    par l'utilisateur.
    - `make_changes` : Met à jour l'événement avec les nouvelles données.
    - `collect_changes` : Confirme la mise à jour de l'événement et affiche un
    message de succès.
    - `go_back` : Fournit une option pour revenir à la commande précédente,
    vraisemblablement à l'interface principale de gestion des événements.

    Cette classe encapsule la fonctionnalité de mise à jour des détails de
    l'événement, garantissant que seuls les utilisateurs ayant les permissions
    appropriées peuvent effectuer cette action. Elle utilise la classe
    `EpicEventsCommand` pour les fonctionnalités communes de commande, telles
    que l'affichage des invitations à saisir et la gestion de la saisie
    utilisateur.
    """

    help = "Invite à fournir des détails pour mettre à jour un événement."
    action = "UPDATE"
    permissions = ["SU", "MA"]

    def get_queryset(self):
        if self.user.employee_users.role == "SU":
            queryset = (Event.objects.select_related("contract")
                        .only("contract__client__email")
                        .filter(employee__user=self.user).all())
        else:
            queryset = (
                Event.objects.select_related("contract", "employee")
                .only("contract__client__email", "employee__first_name",
                      "employee__last_name", "employee__role").all())
        self.queryset = queryset

    def get_instance_data(self):
        super().get_instance_data()
        table_data = dict()
        is_manager = self.user.employee_users.role == "MA"

        for event in self.queryset:
            event_data = {
                "client": event.contract.client.email,
                "start_date": event.start_date_label,
                "end_date": event.end_date_label,
                "name": event.name,
                "location": event.location,
                "max_guests": event.max_guests,
            }

            if is_manager:
                event_data["employee"] = event.employee_label

            table_data[f"Event {event.id}"] = event_data

        headers = (self.headers["event"] if is_manager
                   else self.headers["event"][0:7]
                   )
        create_queryset_table(
                table_data, "my Events", headers=headers
                )

    def get_requested_model(self):
        while True:
            self.display_input_title("Enter details:")

            email = self.email_input("Email address of client")
            self.object = self.queryset.filter(
                contract__client__email=email).first()
            if self.object:
                break
            else:
                create_invalid_error_message("email")

        self.stdout.write()
        is_manager = self.user.employee_users.role == "MA"
        event_table = [
            ["Client: ", self.object.contract.client.email],
            ["[E]mployee: " if is_manager else "Employee: ",
             self.  object.employee_email],
            ["[S]tart date: ", self.object.start_date_label],
            ["[F]inish date: ", self.object.end_date_label],
            ["[N]ame: ", self.object.name],
            ["[L]ocation: ", self.object.location],
            ["number of [G]uests: ", self.object.max_guests],
            ["N[O]tes: ", self.object.notes],
        ]
        create_pretty_table(event_table, "Details of the Event: ")

    def get_fields_to_update(self):
        """
        Limite les champs proposés au rôle de l'utilisateur.

        Le cahier des charges réserve à la gestion l'association d'un
        collaborateur support à un événement. get_instance_data masquait
        déjà la colonne à l'équipe support ; le menu de mise à jour la
        proposait encore.
        """
        self.display_input_title("Enter choice:")

        if self.user.employee_users.role == "MA":
            options = ("E", "S", "F", "N", "L", "G", "O")
        else:
            options = ("S", "F", "N", "L", "G", "O")

        self.fields_to_update = self.multiple_choice_str_input(
            options, f"Your choice ? [{', '.join(options)}]")

    def get_available_fields(self):
        self.available_fields = {
            "E": {
                "method": self.employee_email_input,
                "params": {"label": "Employee Email",
                           "role": Employee.SUPPORT},
                "label": "employee_email",
            },
            "S": {
                "method": self.date_input,
                "params": {"label": "Date of the event"},
                "label": "start_date",
            },
            "F": {
                "method": self.date_input,
                "params": {"label": "End date of the event"},
                "label": "end_date",
            },
            "N": {
                "method": self.text_input,
                "params": {"label": "name of event"},
                "label": "name",
            },
            "L": {
                "method": self.text_input,
                "params": {"label": "Location of the event"},
                "label": "location",
            },
            "G": {
                "method": self.text_input,
                "params": {"label": "Number of guest"},
                "label": "max_guests",
            },
            "O": {
                "method": self.text_input,
                "params": {"label": "Notes of the event"},
                "label": "notes",
            },
        }
        return self.available_fields

    def get_data(self):
        data = dict()
        for letter in self.fields_to_update:
            if self.available_fields[letter]:
                field_data = self.available_fields.get(letter)
                method = field_data["method"]
                params = field_data["params"]
                label = field_data["label"]

                data[label] = method(**params)
                self.fields.append(label)

        return data

    @transaction.atomic
    def make_changes(self, data):
        employee_email = data.pop("employee_email", None)

        if employee_email:
            employee = Employee.objects.filter(
              user__email=employee_email, role=Employee.SUPPORT).first()

            if employee:
                self.object.employee = employee
                self.object.save()

        self.queryset.filter(pk=self.object.pk).update(**data)

        # Actualise l'objet depuis la base de données.
        self.object.refresh_from_db()

        return self.object

    def collect_changes(self):
        self.fields = ["name", "location", "max_guests", "notes"]

        create_success_message("Event", "updated")

        self.update_table.append(
            ["Client: ", self.object.contract.client.email])
        self.update_table.append(
            ["Employee: ", self.object.employee_email])
        self.update_table.append(
            ["Start date: ", self.object.start_date_label])
        self.update_table.append(
            ["End date: ", self.object.start_date_label])
        super().collect_changes()

    def go_back(self):
        call_command("event")
